import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from automation.generate_daily import Codex
from automation.token_metrics import Monitor, read_usage


def completed(inputs=100, outputs=20):
    return json.dumps({"type": "turn.completed", "usage": {
        "input_tokens": inputs, "cached_input_tokens": 80, "output_tokens": outputs,
        "reasoning_output_tokens": 5, "cache_write_input_tokens": 10}})


class TokenMetricsTests(unittest.TestCase):
    def test_multiple_turns_and_web_events(self):
        stream = '\n'.join(['{"type":"turn.started"}',
                            '{"type":"item.started","item":{"type":"web_search"}}',
                            '{"type":"item.completed","item":{"type":"web_search"}}',
                            completed(), completed(200, 40)])
        usage = read_usage(stream)
        self.assertTrue(usage["complete"])
        self.assertEqual(usage["total_tokens"], 360)
        self.assertEqual(usage["cached_input_tokens"], 160)
        self.assertEqual(usage["reasoning_output_tokens"], 10)
        self.assertEqual(usage["web_searches"], 1)

    def test_unreported_usage_is_not_zero(self):
        for stream in (None, "broken", '{"type":"turn.failed"}',
                       '{"type":"turn.completed","usage":{"input_tokens":1}}'):
            usage = read_usage(stream)
            self.assertFalse(usage["complete"])
            self.assertIsNone(usage["total_tokens"])

    def test_day_includes_failed_attempt_and_only_new_calls_on_resume(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            day = "2026-12-20"
            first = Monitor(root / "run.first" / ".ai-daily", day, root / "metrics")
            first.record(dict(stage="research", **read_usage(completed())))
            first.start("draft")
            pending = json.loads(first.daily.read_text())
            self.assertFalse(pending["totals"]["complete"])
            first.record(dict(stage="draft", status="failed", **read_usage(None)))
            first.finish("failed")
            second = Monitor(root / "run.next" / ".ai-daily", day, root / "metrics")
            second.record(dict(stage="draft", **read_usage(completed(200, 30))))
            second.finish("completed")
            report = json.loads(second.daily.read_text())
            self.assertEqual(report["runs"]["run.first"]["generation_status"], "failed")
            self.assertEqual(report["runs"]["run.next"]["totals"]["total_tokens"], 230)
            self.assertEqual(report["totals"]["total_tokens"], 350)
            self.assertFalse(report["totals"]["complete"])

    @patch("automation.generate_daily.subprocess.run")
    def test_bad_answer_and_timeout_still_record_usage_without_raw_events(self, run):
        def fake_cli(args, **kwargs):
            if args[1] == "login":
                return subprocess.CompletedProcess(args, 0, "", "Logged in using ChatGPT")
            self.assertIn("--json", args)
            self.assertEqual(kwargs["stdout"], subprocess.PIPE)
            stream = '{"type":"item.completed","item":{"text":"SECRET"}}\n' + completed()
            if run.call_count == 3:
                raise subprocess.TimeoutExpired(args, 1, output=stream.encode())
            Path(args[args.index("--output-last-message") + 1]).write_text("bad answer")
            return subprocess.CompletedProcess(args, 0, stream)
        run.side_effect = fake_cli
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            monitor = Monitor(output, "2026-12-20", output / "metrics")
            client = Codex(output, monitor)
            for error in (ValueError, TimeoutError):
                with self.assertRaises(error):
                    client.call("draft", "SECRET", {"evidence": [{"text": "SECRET"}, {"status": "error"}]}, seconds=1)
            report = json.loads(monitor.local.read_text())
            self.assertEqual(report["totals"]["total_tokens"], 240)
            self.assertTrue(report["stages"][0]["complete"])
            self.assertFalse(report["stages"][1]["complete"])
            daily = json.loads(monitor.daily.read_text())["runs"][monitor.run_id]
            self.assertEqual(daily["stages"][0]["evidence_pages"], 1)
            self.assertEqual(daily["stages"][0]["evidence_chars"], 6)
            self.assertNotIn("SECRET", monitor.local.read_text() + client.events.read_text() + monitor.daily.read_text())
