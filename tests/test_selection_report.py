"""Offline regression tests for the private feed-to-edition audit."""
from contextlib import nullcontext
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from automation import curation, fetch_evidence, generate_daily, prepare_daily_context as prepare
from automation import restore_checkpoint, selection_report as report
from pipeline_fixture import brief, URL


def item(i, **extra):
    return dict(title=f"First free local AI tool version 2.{i}", url=f"{URL}/{i}",
                source=f"Feed {i}", published_at="2026-09-29") | extra


class SelectionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.day = "2026-09-30"

    def read(self, filename):
        return json.loads((self.root / filename).read_text())

    def test_all_fifty_ids_required_even_when_reordered(self):
        candidates = [dict(candidate_id=f"F{i:03d}") for i in range(50)]
        rows = [[c["candidate_id"], "low_relevance"] for c in reversed(candidates)]
        rows[0] = ["F049", "selected", "new"]
        stories = [{"id": "new"}]
        self.assertEqual(report.validate(rows, candidates, stories)["F049"]["story_id"], "new")
        self.assertEqual(report.validate([], [], []), {})
        for bad in [None, rows[1:], rows + rows[:1], [["F050", "duplicate"]] + rows[1:],
                    [["F049", "bogus"]] + rows[1:], [["F049", "selected", "missing"]] + rows[1:]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                report.validate(bad, candidates, stories)
        with self.assertRaises(ValueError):
            report.validate(rows, candidates, stories * 2)

    def test_single_compact_repair_for_missing_reason_never_uses_web(self):
        candidates = [dict(item(2), candidate_id="F002", score=70, summary="private text")]
        dossier = {"decisions": [["F002", "low_novelty"]]}
        client = Mock()
        client.call.return_value = {"decisions": [["F002", "low_novelty", "Nur eine Umbenennung"]]}
        decisions = report.read_decisions(client, dossier, candidates, "selection_repair")
        self.assertEqual(decisions["F002"]["reason"], "Nur eine Umbenennung")
        client.call.assert_called_once()
        self.assertFalse(client.call.call_args.kwargs["search"])
        self.assertNotIn("private text", str(client.call.call_args))
        self.assertNotIn("decisions", dossier)

    @patch.object(fetch_evidence, "open_cache", return_value=nullcontext(None))
    @patch.object(fetch_evidence, "fetch_page", side_effect=lambda c: dict(url=c["url"], status="ok"))
    def test_prepare_preserves_snapshot_and_replays_all_ranks(self, fetch, cache):
        items = [item(i, title=f"AI tool {i}") for i in range(120)]
        items.extend([item(0, title="AI tool 0"), item(130, source="Feed 1", title="Claude Code workflow")])
        feeds = [dict(source="Feed 0", status="ok", url=URL, items=items),
                 dict(source="Broken", status="error", url=URL, items=[], error="HTTP 403")]
        sources = [dict(name=f["source"], feed=URL) for f in feeds]
        with patch.object(prepare, "source_catalog", return_value=sources), \
             patch.object(prepare, "fetch_feed", side_effect=lambda s, _: next(
                 f for f in feeds if s["name"] == f["source"])), \
             patch.object(prepare, "editorial_packet", return_value={}), \
             patch.object(prepare, "recent_stories", return_value=[]), \
             patch.object(prepare.concept_plan, "shortlist", return_value=([], {"area": "tools"})), \
             patch.object(prepare.concept_plan, "assignment", return_value={}):
            prepare.build(self.day, self.root)
        snapshot = self.read("feed-items.json")
        log = self.read("selection.json")
        packet = self.read("research-input.json")
        self.assertEqual(len(snapshot["items"]), len(items))
        self.assertEqual(packet["schema_version"], 4)
        self.assertEqual(packet["reader_examples"], snapshot["reader_examples"])
        self.assertEqual(len(packet["candidates"]), 50)
        self.assertEqual([e["candidate_id"] for e in sorted(log, key=lambda e: e.get("rank", 999))
                          if e.get("in_research")], [c["candidate_id"] for c in packet["candidates"]])
        chosen, replay = report.shortlist(snapshot)
        self.assertEqual(len(chosen), 100)
        self.assertEqual(log[-2]["grouped_id"], log[0]["candidate_id"])
        self.assertEqual(sum(e.get("penalty", 0) for e in log), 4)
        self.assertTrue(any(e.get("fetch", {}).get("position") for e in log))
        for before, after in zip(replay, log, strict=True):
            self.assertEqual(before, {k: after[k] for k in before})
        text = (self.root / "selection.md").read_text()
        self.assertEqual(text.count("### F"), 100)
        self.assertEqual(text.count("Nicht vorgelegt"), 50)
        self.assertIn("Broken (Fehler)", text)

    def test_budget_and_rejection_are_distinct_and_feed_text_is_escaped(self):
        items = [item(1, title="First local AI tool 4 GB | <b>\n## FAKE\x1b[1m"),
                 item(2), item(3, source="Feed 2")]
        _, log = curation.shortlist(items, [], 2, 1)
        log[0]["in_research"] = True
        log[1]["in_research"] = False
        self.assertTrue(all(e["score"] >= 70 for e in log))
        self.assertIn("local", log[0]["matches"])
        data = {"decisions": {"F001": {"code": "low_novelty", "reason": "Bekannt"}}}
        report.render(self.root, self.day, log, data)
        text = (self.root / "selection.md").read_text()
        self.assertIn("Wenig Neues · Bekannt", text)
        self.assertIn("Redaktionell abgelehnt oder entfallen (1)", text)
        self.assertIn("Durch ein Limit ausgeschlossen (2)", text)
        self.assertIn("Quellenlimit", text)
        self.assertIn(r"\| &lt;b&gt;", text)
        self.assertNotIn("\n## FAKE", text)
        self.assertNotIn("\x1b", text)

    def test_local_source_history_counts_only_last_approved_run_per_prior_day(self):
        for day, run, qty in [("2026-09-30", "a", 1), ("2026-09-29", "a", 1),
                              ("2026-09-29", "b", 1), ("2026-09-28", "a", None), ("2026-09-15", "a", 1)]:
            folder = self.root / day / f"run.{run}" / ".ai-daily"
            folder.mkdir(parents=True)
            data = dict(run_date=day, source_stats={"Feed": {"approved": qty or 0}})
            if qty:
                data["approved"] = [{"title": "story"}]
            report.save_json(folder / "selection-review.json", data)
        today = self.root / self.day / "run.a" / ".ai-daily"
        self.assertEqual(list(report.previous_days(today, self.day)), [{"Feed": {"approved": 1}}])

    def pipeline(self):
        candidates, log = curation.shortlist([item(i) for i in range(5)], [], 5, 6)
        for e in log:
            e["in_research"] = True
        for name, data in {
            "research-input": dict(schema_version=3, candidates=candidates, run_date=self.day, coverage={}),
            "editorial-context": dict(run_date=self.day), "selection": log,
            "evidence": [dict(url=URL, status="ok", text="test content")],
        }.items():
            report.save_json(self.root / f"{name}.json", data)
        doc = brief()
        stories, rows = [], []
        for i, story in enumerate(s for section in doc["sections"] for s in section["stories"]):
            story["research_id"] = str(i)
            stories.append(dict(id=str(i), title=f"Original {i}", sources=story["sources"],
                                why=f"Try {i}", reader_value="try"))
            rows.append([candidates[i]["candidate_id"], "selected", str(i)])
        rows.append([candidates[-1]["candidate_id"], "unverified_date", "Undatiert"])
        return dict(publish=True, stories=stories[::-1], decisions=rows), doc

    def test_end_to_end_uses_ids_even_for_shared_changed_urls_and_keeps_ledger_private(self):
        dossier, doc = self.pipeline()
        client = Mock()
        client.call.side_effect = [dossier, doc, dict(approved=True, issues=[], checks=["OK"])]
        generate_daily.generate(self.day, self.root, client)
        calls = client.call.call_args_list
        self.assertEqual([c.args[0] for c in calls], ["research", "draft", "review"])
        self.assertIn(report.GUIDE, calls[0].args[1])
        self.assertIn("research_id", calls[1].args[2]["schema"]["$defs"]["story"]["required"])
        for call in calls[1:]:
            self.assertNotIn("decisions", call.args[2]["dossier"])
        data = self.read("selection-review.json")
        self.assertEqual(data["approved"][0]["why"], "Try 0")
        self.assertEqual(data["approved"][0]["story_id"], "0")
        self.assertEqual(data["source_stats"]["Feed 0"]["approved"], 1)
        self.assertEqual(data["source_stats"]["Feed 4"]["approved"], 0)
        self.assertIn("Undatiert", (self.root / "selection.md").read_text())
        published = (self.root / "daily-brief.json").read_text()
        self.assertNotIn("research_id", published)
        self.assertNotIn("Undatiert", published)

    def test_incomplete_ledger_stops_before_drafting(self):
        dossier, _ = self.pipeline()
        dossier.pop("decisions")
        client = Mock()
        client.call.side_effect = [dossier, {"decisions": []}]
        with self.assertRaisesRegex(ValueError, "Missing candidate decisions"):
            generate_daily.generate(self.day, self.root, client)
        self.assertEqual(client.call.call_count, 2)
        self.assertIn("unvollständig", (self.root / "selection.md").read_text())
        self.assertNotIn("approved", self.read("selection-review.json"))

    def test_checkpoint_restores_inputs_but_no_approval(self):
        dossier, _ = self.pipeline()
        report.save_json(self.root / "feed-items.json", {"feeds": []})
        report.save_json(self.root / "selection-review.json", {"approved": []})
        report.save_json(self.root / "research.json", dossier)
        report.save_json(self.root / "research.response.json", {"status": "completed", "output": [
            {"type": "message", "content": [{"type": "output_text", "text": json.dumps(dossier)}]}]})
        target = self.root / "restored"
        self.assertTrue(restore_checkpoint.restore(self.root, target, self.day))
        for name in ("selection.json", "feed-items.json"):
            self.assertEqual((target / name).read_text(), (self.root / name).read_text())
        self.assertFalse((target / "selection-review.json").exists())

    def test_revision_replaces_decisions_and_preserves_the_initial_record(self):
        original, _ = self.pipeline()
        revised, doc = self.pipeline()
        original["stories"][0]["sources"] = [{"label": "unavailable", "url": URL + "/missing"}]
        original["decisions"][-1][2] = "Vorher"
        client = Mock()
        client.call.side_effect = [original, revised, doc, dict(approved=True, issues=[], checks=["OK"])]
        failure = dict(url=URL + "/missing", status="error", error="HTTP 403")
        with patch.object(generate_daily, "prefetch", return_value=[failure]):
            generate_daily.generate(self.day, self.root, client)
        self.assertIn(report.GUIDE, client.call.call_args_list[1].args[1])
        self.assertEqual(self.read("selection-before-revision.json")["decisions"]["F005"]["reason"], "Vorher")
        self.assertEqual(self.read("selection-review.json")["decisions"]["F005"]["reason"], "Undatiert")

    def test_screening_and_draft_omissions_are_visible(self):
        dossier, doc = self.pipeline()
        dossier["stories"][0]["why"] = ""
        dossier["stories"].append(dict(dossier["stories"][1], id="unwritten", title="Unused"))
        dossier["decisions"][-1] = ["F005", "selected", "unwritten"]
        doc["sections"].pop()
        doc["research_audit"]["claims"].pop()
        client = Mock()
        client.call.side_effect = [dossier, doc, dict(approved=True, issues=[], checks=["OK"])]
        generate_daily.generate(self.day, self.root, client)
        text = (self.root / "selection.md").read_text()
        self.assertIn("Nach Recherche ausgesondert", text)
        self.assertIn("Im Entwurf entfallen", text)
        self.assertEqual(len(self.read("selection-review.json")["approved"]), 3)

    def test_draft_cannot_reuse_the_same_story_id(self):
        _, doc = self.pipeline()
        doc["sections"][0]["stories"][0]["research_id"] = "1"
        with self.assertRaisesRegex(ValueError, "distinct research_id"):
            generate_daily.validate_draft(doc, self.day, {URL}, research_ids=["0", "1", "2", "3"])
