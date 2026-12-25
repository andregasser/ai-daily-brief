"""Exercise the one-shot runner without network, Git credentials or Codex quota."""
import json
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

    def launcher(self, *args, remote=None, fail=""):
        # Only the deployed entrypoint exists in this directory.
        directory = self.root / "server"
        directory.mkdir(exist_ok=True)
        shutil.copy(ROOT / "deploy/entrypoint.sh", directory)
        return subprocess.run(
            ["bash", "entrypoint.sh", *args], cwd=directory, capture_output=True, text=True,
            env=dict(os.environ, PATH=f"{self.root}:{os.environ['PATH']}",
                     TEST_DATE="2026-12-20", FAIL_VALIDATION=fail, CALLS=str(self.calls),
                     BRIEF_REMOTE=remote or self.root.as_uri(), BRIEF_STATE_DIR=str(self.state),
                     GIT_TRACE2_EVENT=str(self.root / "git-trace.jsonl"), TMPDIR=str(directory)))

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], text=True).strip()

    def prepare_remote(self):
        # Keep empty fixture directories present in a real shallow clone.
        for name in ("config", ".github", "assets/illustrations", "briefings", "weekly", "data"):
            (self.root / name / ".keep").touch()
        self.git("init", "-q", "-b", "main")
        self.git("add", "automation", "config", ".github", "assets", "briefings", "weekly", "data", "index.html")
        self.git("-c", "user.name=Fixture", "-c", "user.email=test@example.org",
                 "commit", "-qm", "test: prepare isolated daily source")

    def test_container_submit_uses_one_fresh_clone_and_preserves_candidate(self):
        self.prepare_remote()
        with (self.root / "automation/local_daily.sh").open("a") as script:
            script.write("\n# Uncommitted host edits must not be used\nexit 42\n")
        result = self.launcher("bash", "automation/local_daily.sh", "--submit")
        self.assertEqual(result.returncode, 0, result.stderr)
        events = [json.loads(line) for line in (self.root / "git-trace.jsonl").read_text().splitlines()]
        self.assertEqual(sum(e.get("name") == "clone" for e in events if e["event"] == "cmd_name"), 1)
        candidate = "brief/2026-12-20"
        self.assertEqual(self.git("rev-parse", candidate + "^"), self.git("rev-parse", "main"))
        self.assertEqual(self.git("diff", "--name-only", "main", candidate), "briefings/2026-12-20-de.html")
        self.assertEqual(self.git("log", "-1", "--format=%s", candidate),
                         "chore(brief): publish AI Daily Brief 2026-12-20")
        self.assertIn("Candidate already submitted", self.launcher("--submit").stdout)
        self.assertEqual(self.calls.read_text().splitlines(), ["prepare", "generate"])
        self.assertFalse((self.state / "latest").exists())
        self.assertEqual(os.listdir(self.root / "server"), ["entrypoint.sh"])

    def test_container_local_preview_and_failed_validation_never_push(self):
        self.prepare_remote()
        self.assertNotEqual(self.launcher("--submit", fail="1").returncode, 0)
        preview = self.launcher("--preview")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertFalse((self.state / "latest").exists())
        local = self.launcher()
        self.assertEqual(local.returncode, 0, local.stderr)
        self.assertTrue((self.state / "latest/briefings/2026-12-20-de.html").exists())
        self.assertEqual(self.git("branch", "--list", "brief/*"), "")

    def test_container_commands_bypass_git_and_clone_failure_stops_generation(self):
        remote = (self.root / "missing").as_uri()
        check = self.launcher("printf", "%s", "no checkout required", remote=remote)
        self.assertEqual(check.stdout, "no checkout required")
        self.assertNotEqual(self.launcher("--submit", remote=remote).returncode, 0)
        self.assertNotEqual(self.launcher("--typo").returncode, 0)
        self.assertFalse(self.calls.exists())
        self.assertEqual(os.listdir(self.root / "server"), ["entrypoint.sh"])
