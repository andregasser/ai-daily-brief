"""Exercise local ranking, prompt limits and editorial decisions without live calls."""
from contextlib import nullcontext
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from automation import curation, fetch_evidence, generate_daily, newsletter
from automation import prepare_daily_context as prepare
from pipeline_fixture import brief, URL


def lead(i, title, **extra):
    return dict(title=title, url=f"{URL}/{i}", source="publisher", published_at="2026-12-24") | extra


class ReaderSelectionTests(unittest.TestCase):
    def test_discovery_signals_in_both_languages(self):
        for title, kind in [
            ("26B reasoning in 4.8 GB", "local model"),
            ("KI erzeugt realistische 3D-Videos aus Programmcode", "experiment"),
            ("How Claude Code's creator changed his workflow", "coding"),
            ("KI-Agent scheitert beim Bestellen", "experiment"),
            ("Model-Routing erklärt: Automatisierte KI-Wahl spart Geld", "workflow"),
        ]:
            with self.subTest(title=title):
                self.assertEqual(curation.signals(lead(1, title)), kind)
        repo = lead(2, "org/project", source="GitHub Trending", summary="Run an AI assistant")
        self.assertEqual(curation.signals(repo), "tool")

    def test_interest_precedes_source_tier_and_specialist_rollouts(self):
        local = lead(1, "New open-source AI tool for self-hosting", tier=3)
        niche = lead(2, "New AI tool for financial services", tier=1)
        self.assertEqual(curation.score(local), curation.score(dict(local, tier=1)))
        self.assertGreater(sum(curation.score(local).values()), sum(curation.score(niche).values()))
        self.assertEqual(curation.score(lead(3, "Surprising football result"))["surprise"], 0)
        self.assertNotEqual(curation.signals(lead(4, "Database bug", summary="Malicious filename found by Claude")), "security")

    @patch.object(fetch_evidence, "MAX_PAGES", 4)
    @patch.object(fetch_evidence, "open_cache", return_value=nullcontext(None))
    def test_four_strong_stories_beat_a_weak_first_item_in_both_stages(self, _):
        strong = [lead(i, f"First free local AI tool version 2.{i}") for i in range(4)]
        weak = lead(9, "New AI product for legal teams", source="other")
        chosen, log = curation.shortlist([weak, *strong], [], 5, 6)
        self.assertEqual([x["url"] for x in chosen[:4]], [x["url"] for x in strong])
        self.assertEqual(log[-1]["ranking_score"], log[-1]["score"] - 12)
        with patch.object(fetch_evidence, "fetch_page", side_effect=lambda c: dict(c, status="ok")):
            pages = fetch_evidence.prefetch(chosen, [])
        self.assertNotIn(weak["url"], [p["url"] for p in pages])

    def test_large_shortlist_preserves_retrieved_alternate_in_bounded_packet(self):
        items = [lead(i, f"AI tool {i}", source=str(i)) for i in range(120)]
        chosen, _ = curation.shortlist(items, [], prepare.MAX_CANDIDATES, prepare.MAX_PER_SOURCE)
        self.assertEqual(len(chosen), 100)
        chosen[-1]["also_reported"] = [{"url": URL}]
        packet = prepare.research_candidates(chosen, [{"url": URL, "status": "ok"}])
        self.assertEqual(len(packet), 50)
        self.assertEqual(packet[-1], chosen[-1])
        self.assertEqual(packet[:49], chosen[:49])

    def test_listing_alone_does_not_establish_a_launch(self):
        doc = brief()
        listing = "https://www.producthunt.com/r/p/123"
        doc["sections"][0]["stories"][0]["sources"][0]["url"] = listing
        with self.assertRaisesRegex(ValueError, "discovery listing"):
            generate_daily.validate_draft(doc, doc["date"], {URL, listing})

    def test_three_story_pipeline_records_selected_and_rejected_without_extra_call(self):
        doc = brief()
        doc["sections"].pop()
        doc["research_audit"]["claims"].pop()
        stories, pages = [], []
        for i, story in enumerate(doc["sections"][0]["stories"]):
            url = URL if i == 0 else f"{URL}/{i}"
            story["sources"] = [dict(story["sources"][0], url=url)]
            doc["research_audit"]["claims"][i]["support"][0]["url"] = url
            stories.append(dict(id=str(i), title=story["title"]["en"], sources=story["sources"],
                                why=f"Try local model {i} on a laptop", reader_value="try"))
            pages.append(dict(url=url, status="ok", text="test content"))
        weak = [dict(stories[0], title="No benefit", reader_value="hype"),
                dict(stories[0], title="Missing explanation", why=" "),
                dict(stories[0], title="Unsupported", sources=[])]
        dossier = dict(publish=True, stories=stories + weak)
        client = Mock()
        client.call.side_effect = [dossier, doc, dict(approved=True, issues=[], checks=["OK"])]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for key, value in {
                "research-input": dict(schema_version=2, run_date=doc["date"], coverage={}),
                "editorial-context": dict(run_date=doc["date"]), "evidence": pages,
                "selection": [dict(rank=51, decision="shortlisted", in_research=False, title="Outside")],
            }.items():
                generate_daily.write(root / f"{key}.json", value)
            generate_daily.generate(doc["date"], root, client)
            report = json.loads((root / "selection-review.json").read_text())
            self.assertEqual(len(report["approved"]), 3)
            self.assertEqual(report["approved"][1]["why"], stories[1]["why"])
            self.assertEqual([x["title"] for x in report["rejected"]], [x["title"] for x in weak])
            self.assertEqual(report["outside_research"][0]["title"], "Outside")
            self.assertEqual([c.args[0] for c in client.call.call_args_list], ["research", "draft", "review"])
            for call in client.call.call_args_list:
                self.assertIn(newsletter.READER_GUIDE, call.args[1])
            client.call.reset_mock()
            client.call.side_effect = [dict(dossier, stories=stories[:2] + weak)]
            with self.assertRaisesRegex(ValueError, "threshold"):
                generate_daily.generate(doc["date"], root, client)
            client.call.assert_called_once()
            self.assertNotIn("approved", json.loads((root / "selection-review.json").read_text()))
