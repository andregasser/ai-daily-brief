"""Regression cases for story selection, local feedback and the optional exercise."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from automation import curation, editorial_feedback, generate_daily, newsletter, selection_report
from pipeline_fixture import URL, brief, localized


def lead(title, index=0):
    return dict(title=title, source="Feed", url=f"{URL}/{index}", published_at="2026-09-30")


def exercise():
    return dict(title=localized("Zwei Modelle vergleichen", "Compare two models"),
                requires=localized("Browser ohne API-Schlüssel", "Browser without an API key"),
                action=localized("Öffnen Sie zwei Beispiele.", "Open two examples."),
                result=localized("B ist schneller.", "B is faster."),
                sources=[dict(label="Documentation", url=URL)])


class EditorialFeedbackTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "feedback.json"
        env = patch.dict(os.environ, BRIEF_FEEDBACK_FILE=str(self.path))
        env.start()
        self.addCleanup(env.stop)

    def test_walkthrough_loses_priority_but_result_and_security_still_qualify(self):
        leads = [lead("I Never Thought to Call an MCP Server From My Own Code (7 minute read)"),
                 lead("How to configure an MCP server for existing customers", 1),
                 lead("Anleitung für ein KI-Plugin", 2),
                 lead("Case study: local AI cuts costs by 40%", 3),
                 lead("MCP client vulnerability patched for existing customers", 4)]
        chosen, log = curation.shortlist(leads, [], 5, 6)
        self.assertEqual({e["url"] for e in chosen[:2]}, {e["url"] for e in leads[3:]})
        self.assertEqual(chosen[0]["discovery"], "security")
        self.assertTrue(all(c.get("low_priority") and "discovery" not in c for c in chosen[2:]))
        self.assertEqual(log[0]["score"], 20)
        self.assertTrue(all(e["points"]["novelty"] == 0 for e in log[:3]))
        self.assertEqual(log[3]["points"]["novelty"], 30)
        selection_report.render(self.root, "2026-09-30", log)
        self.assertIn("Nachrangige Anleitungen und Spezialfälle (3)", (self.root / "selection.md").read_text())

    def test_fresh_post_alone_is_weaker_than_actual_change(self):
        self.assertLess(curation.score(lead("AI developer notes"))["novelty"],
                        curation.score(lead("AI platform now supports local inference"))["novelty"])
        self.assertEqual(curation.score(lead("AI platform now supports local inference"), covered=True)["novelty"], 0)

    def test_private_examples_survive_new_runs_and_prompt_size_is_bounded(self):
        initial = editorial_feedback.load(self.root / "first")
        self.assertIn("VitalWall", initial["less"][0]["title"])
        rows = [dict(rating="more", title=f"Example {i}", reason="R" * 500, private="not sent")
                for i in range(9)]
        rows.append(dict(rating="less", title="Listing", reason="Only setup"))
        self.path.write_text(json.dumps(rows))
        examples = editorial_feedback.load(self.root / "next")
        self.assertEqual(len(examples["more"]), 4)
        self.assertEqual(examples["more"][0]["title"], "Example 5")
        self.assertEqual(len(examples["more"][0]["reason"]), 200)
        self.assertNotIn("not sent", str(examples))
        self.assertEqual(examples["less"][0]["title"], "Listing")
        self.assertEqual(json.loads(self.path.read_text()), rows)
        for invalid in ("[]", "{", '[{"rating":"unknown"}]'):
            self.path.write_text(invalid)
            self.assertEqual(editorial_feedback.load(self.root), {})
            self.assertEqual(self.path.read_text(), invalid)

    def test_missing_development_or_tip_only_cannot_be_selected(self):
        base = dict(id="a", title="Tutorial", reader_value="try", why="Example", sources=[{"url": URL}])
        for data in [dict(news_value="change"), dict(news_value="finding", changed=" "),
                     dict(news_value="tip_only", changed="New blog post")]:
            decision = {"F001": {"story_id": "a", "code": "selected"}}
            screened = generate_daily.screen_stories({"stories": [{**base, **data}]}, decision, require_news=True)
            self.assertFalse(screened["stories"])
            self.assertIn("screened_out", decision["F001"])

    def test_restricted_unlinked_or_unconfirmed_exercises_are_omitted(self):
        story = dict(id="a", builder_action="Compare demo outputs", builder_access="public")
        for access, requires, allowed in [
                ("public", "Browser", True), ("free_account", "Free personal account", True),
                ("local", "Docker", True), ("unknown", "Browser", False),
                ("public", "Enterprise account", False), ("public", "API key", False),
                ("free_account", "Zugriffsschlüssel für VitalWall", False),
                ("public", "Firmenzugang", False), ("public", "Einladung", False)]:
            doc = brief()
            doc["sections"][0]["stories"][0]["research_id"] = "a"
            doc["try_today"] = exercise()
            doc["try_today"]["requires"]["en"] = requires
            generate_daily.omit_restricted_activity(doc, [dict(story, builder_access=access)])
            self.assertEqual("try_today" in doc, allowed, requires)
        doc = brief()
        doc["try_today"] = exercise()
        generate_daily.omit_restricted_activity(doc, [story])
        self.assertNotIn("try_today", doc)
        self.assertFalse(newsletter.accessible_action(dict(story, builder_action="Use a paid plan")))

    def test_new_pipeline_uses_feedback_only_for_selection_and_keeps_it_private(self):
        doc = brief()
        examples = {"more": [{"title": "Test subject", "reason": "Unique private preference"}]}
        stories, decisions = [], []
        for i, item in enumerate(s for sec in doc["sections"] for s in sec["stories"]):
            item["research_id"] = str(i)
            stories.append(dict(id=str(i), title=f"News {i}", reader_value="capability", why="Runs locally",
                                news_value="change", changed="A new model runs locally", sources=item["sources"],
                                builder_action="Check with an API key", builder_access="public"))
            decisions.append([f"F{i}", "selected", str(i)])
        doc["try_today"] = exercise()
        for name, data in {
            "feed-items": {"run_date": doc["date"], "sources": [], "feeds": [], "items": [],
                           "reader_examples": examples},
            "research-input": dict(schema_version=4, candidates=[dict(candidate_id=r[0], url=URL) for r in decisions],
                                   run_date=doc["date"], reader_examples=examples,
                                   coverage=dict(catalog_sources=0, feed_sources=0, successful_feeds=0,
                                                 failed_feeds=[], observations=[])),
            "editorial-context": dict(run_date=doc["date"]),
            "evidence": [dict(url=URL, status="ok", text="test")],
        }.items():
            generate_daily.write(self.root / f"{name}.json", data)
        client = Mock()
        client.call.side_effect = [dict(publish=True, stories=stories, decisions=decisions), doc,
                                   dict(approved=True, issues=[], checks=["Reviewed"])]
        generate_daily.generate(doc["date"], self.root, client)
        research, draft, review = client.call.call_args_list
        self.assertIn(newsletter.RESEARCH_GUIDE, research.args[1])
        self.assertEqual(research.args[2]["research"]["reader_examples"], examples)
        self.assertNotIn("try_today", review.args[2]["draft"])
        for stage in [draft, review]:
            self.assertNotIn("Unique private preference", json.dumps(stage.args[2]))
        self.assertIn("Unique private preference", (self.root / "selection.md").read_text())
        result = (self.root / "daily-brief.json").read_text()
        for private in ("Unique private preference", "Check with an API key", "reader_examples", "try_today"):
            self.assertNotIn(private, result)
