"""Exercise the one-shot runner without network, Git credentials or Codex quota."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LocalDailyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ("automation", "config", ".github", "assets/illustrations", "briefings", "weekly", "data"):
            (self.root / name).mkdir(parents=True)
        (self.root / "index.html").touch()
        shutil.copy(ROOT / "automation/local_daily.sh", self.root / "automation")
        for name, body in {
            "date": 'echo "$TEST_DATE"',
            "python3": '''
if [[ $1 == automation/run_step.py ]]; then
  echo "$2" >> "$CALLS"
elif [[ $1 == automation/render_daily.py ]]; then
  touch "briefings/$TEST_DATE-de.html"
elif [[ $1 == automation/validate_daily.py ]]; then
  test -z "$FAIL_VALIDATION"
fi''',
        }.items():
            path = self.root / name
            path.write_text("#!/bin/bash\n" + body + "\n")
            path.chmod(0o755)
        (self.root / "automation/generate_daily.py").write_text("class Codex: pass")
        self.calls = self.root / "calls"
        self.state = self.root / "home" / "runs"

    def invoke(self, day, mode="--local", fail=""):
        return subprocess.run(["bash", "automation/local_daily.sh", mode], cwd=self.root,
                              capture_output=True, text=True,
                              env=dict(os.environ, PATH=f"{self.root}:{os.environ['PATH']}",
                                       BRIEF_STATE_DIR=str(self.state), CALLS=str(self.calls),
                                       TEST_DATE=day, FAIL_VALIDATION=fail))

    def test_daily_history_skip_and_failure(self):
        latest = self.state / "latest"
        first = self.invoke("2026-12-19")
        self.assertEqual(first.returncode, 0, first.stderr)
        original = latest.resolve()
        self.assertTrue((original / "briefings/2026-12-19-de.html").is_file())
        self.assertEqual(self.invoke("2026-12-19").returncode, 0)
        self.assertEqual(self.calls.read_text().splitlines(), ["prepare", "generate"])
        self.assertNotEqual(self.invoke("2026-12-20", fail="1").returncode, 0)
        self.assertEqual(latest.resolve(), original)
        self.assertEqual(self.invoke("2026-12-20").returncode, 0)
        self.assertEqual(len(list((latest / "briefings").glob("*.html"))), 2)

    def test_preview_does_not_promote_results(self):
        result = self.invoke("2026-12-20", "--preview")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.state / "latest").exists())
        self.assertFalse(list((self.root / "briefings").iterdir()))
