"""The collector owns feed counts, even across full-draft editorial repairs."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from automation import feed_coverage, generate_daily, validate_daily
from pipeline_fixture import URL, brief


class FeedCoverageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name)
        self.day = brief()["date"]
        feeds = [dict(source=f"Feed {i}", url=f"{URL}/{i}", status="ok" if i < 80 else "error")
                 for i in range(83)]
        feeds[1]["link_error"] = "TimeoutError"
        self.snapshot = dict(run_date=self.day, feeds=feeds, items=[{"source": "Feed 0"}],
                             sources=[dict(name=f["source"], feed=f["url"]) for f in feeds] + [{"name": "Manual"}])
        self.coverage = feed_coverage.measure(self.snapshot)
        for name, data in {
            "feed-items": self.snapshot,
            "research-input": dict(run_date=self.day, coverage=self.coverage),
            "editorial-context": dict(run_date=self.day),
            "evidence": [{"url": URL, "status": "ok", "text": "Article text"}],
        }.items():
            generate_daily.write(self.output / f"{name}.json", data)
        self.objection = dict(paths=["$.draft.research_audit.source_coverage.feed_sources",
                                     "$.draft.research_audit.source_coverage.successful_feeds"],
                              issue="Counted 79 of 82", correction="Change the totals")

    def test_empty_feeds_and_link_errors_are_successful_feed_fetches(self):
        self.assertEqual(self.coverage["catalog_sources"], 84)
        self.assertEqual(self.coverage["feed_sources"], 83)
        self.assertEqual(self.coverage["successful_feeds"], 80)
        self.assertEqual(len(self.coverage["failed_feeds"]), 3)
        self.assertEqual(self.coverage["observations"][0]["items_seen"], 1)
        self.assertEqual(feed_coverage.summary(self.coverage)["link_errors"], {"Feed 1": "TimeoutError"})
        self.assertEqual(self.coverage["observations"][1],
                         dict(source="Feed 1", status="ok", items_seen=0, link_error="TimeoutError"))

    def test_invalid_counts_or_failure_names_cannot_pass_validation(self):
        for changes in [dict(feed_sources=82, successful_feeds=79), dict(feed_sources=81, successful_feeds=78),
                        dict(successful_feeds=79), dict(failed_feeds=[{"source": "other"}] * 3)]:
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "Feed counts"):
                feed_coverage.validate({**self.coverage, **changes})
        self.snapshot["feeds"].pop()
        with self.assertRaisesRegex(ValueError, "configured feeds"):
            feed_coverage.measure(self.snapshot)

    def test_inconsistent_snapshot_stops_before_model_call_even_on_resume(self):
        # The aggregate may agree while the identities of the failed feeds differ.
        self.snapshot["feeds"][0]["status"] = "error"
        self.snapshot["feeds"][80]["status"] = "ok"
        generate_daily.write(self.output / "feed-items.json", self.snapshot)
        generate_daily.write(self.output / "checkpoint-restored.json", {"phases": ["research"]})
        client = Mock()
        with self.assertRaisesRegex(ValueError, "feed snapshot"):
            generate_daily.generate(self.day, self.output, client)
        client.call.assert_not_called()

    def test_replacing_parent_or_editing_nested_observation_preserves_measurement(self):
        doc = brief()
        doc["research_audit"]["source_coverage"] = self.coverage
        for change in [
            dict(op="remove", path="/research_audit/source_coverage"),
            dict(op="replace", path="/research_audit/source_coverage/observations/0/status", value="error"),
            dict(op="replace", path="/research_audit", value={"source_coverage": {}, "claims": []}),
        ]:
            with self.subTest(path=change["path"]):
                fixed = generate_daily.apply_repairs(doc, {"changes": [change]})
                self.assertEqual(fixed["research_audit"]["source_coverage"], self.coverage)

    def test_mixed_review_keeps_text_changes_and_full_measurements_out_of_prompts(self):
        text_issue = dict(paths=["$.draft.headline.de"], issue="Misleading", correction="Fix headline")
        title = "Korrigierter Titel · Redaktion · Test"
        summary = feed_coverage.summary(self.coverage)
        calls = []

        def call(stage, instructions, inputs, **kwargs):
            calls.append(stage)
            self.assertNotIn('"observations"', json.dumps(inputs))
            if stage == "research":
                self.assertEqual(inputs["research"]["coverage"], summary)
                return {"publish": True}
            if stage == "draft":
                self.assertEqual(inputs["coverage"], summary)
                return brief()
            self.assertEqual(inputs["draft"]["research_audit"]["source_coverage"], summary)
            if stage == "review":
                return {"approved": False, "issues": [text_issue, self.objection]}
            if stage == "repair":
                self.assertEqual(inputs["issues"], [text_issue])
                return {"changes": [
                    dict(op="replace", path="/headline/de", value=title),
                    dict(op="replace", path="/research_audit/source_coverage/feed_sources", value=82),
                    dict(op="replace", path="/research_audit/source_coverage/successful_feeds", value=79),
                ]}
            self.assertEqual(inputs["draft"]["headline"]["de"], title)
            self.assertEqual(inputs["previous_issues"], [text_issue, self.objection])
            return {"approved": True, "issues": [], "previous_issues_resolved": True}

        generate_daily.generate(self.day, self.output, Mock(call=call))
        self.assertEqual(calls, ["research", "draft", "review", "repair", "review_repaired"])
        result = json.loads((self.output / "daily-brief.json").read_text())
        self.assertEqual(result["research_audit"]["source_coverage"], self.coverage)
        self.assertEqual(result["headline"]["de"], title)

    def test_count_only_finding_skips_model_edit_but_still_requires_approval(self):
        client = Mock()
        client.call.side_effect = [
            {"publish": True}, brief(), {"approved": False, "issues": [self.objection]},
            {"approved": False, "issues": [self.objection], "previous_issues_resolved": False},
        ]
        with self.assertRaisesRegex(ValueError, "Material review issues"):
            generate_daily.generate(self.day, self.output, client)
        self.assertEqual([call.args[0] for call in client.call.call_args_list],
                         ["research", "draft", "review", "review_repaired"])
        self.assertFalse((self.output / "daily-brief.json").exists())

    def test_publishing_checks_against_recorded_metrics(self):
        observed = copy.deepcopy(self.coverage["observations"])
        observed[0]["items_seen"] += 1
        docs = {
            "data/latest.json": [f"briefings/{self.day}-{lang}.html" for lang in ("de", "en")],
            f"data/research/{self.day}.json": dict(date=self.day, source_coverage=self.coverage),
            "data/source_metrics.json": {"pipeline_observations": {self.day: observed}},
        }
        docs["data/archive.json"] = docs["data/latest.json"]
        with patch.object(validate_daily.sys, "argv", ["validate_daily.py", self.day]), \
             patch.object(validate_daily, "validate_html", return_value={}), \
             patch.object(validate_daily, "load_json", side_effect=docs.__getitem__), \
             self.assertRaisesRegex(AssertionError, "source metrics"):
            validate_daily.main()
