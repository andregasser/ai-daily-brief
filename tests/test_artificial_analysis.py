"""Offline checks for the public Artificial Analysis changelog and evidence budget."""
from contextlib import nullcontext
from datetime import date, datetime, timezone
import io
import unittest
from unittest.mock import Mock, patch

from automation import artificial_analysis as aa, curation, fetch_evidence, generate_daily
from automation import prepare_daily_context as prepare
from pipeline_fixture import brief, URL


TODAY = date(2026, 12, 25)
CUTOFF = datetime(2026, 12, 24, 14, tzinfo=timezone.utc)
MODEL = aa.DOMAIN + "/models/sample-3"
REPORT = aa.DOMAIN + "/articles/price-check"
CARDS = b"""
<h4>25 Dec 2026</h4>
<a href="/models/sample-3"><span>New evaluation</span><h3>Sample 3 (High)</h3><p>Index: 41</p></a>
<a href="/models/sample-3"><h3>Sample 3 (Low)</h3><p>Index: 29</p></a>
<a href="/models/sample-3/providers"><h3>API endpoints</h3></a>
<a href="//other.example/models/bad"><h3>External</h3></a>
<h4>24 Dec 2026</h4>
<a href="https://artificialanalysis.ai/articles/price-check"><h3>Price &amp; speed</h3><p>A <b>test</b>.</p></a>
<h4>20 Dec 2026</h4><a href="/models/atlas-2-1"><h3>Atlas 2.1 (Max)</h3></a>
<h4>01 Dec 2026</h4><a href="/models/older-2"><h3>Older 2</h3></a>
<h4>Tomorrow</h4><a href="/articles/unknown"><h3>Undated</h3></a>
<h4>30 Dec 2026</h4><a href="/articles/future"><h3>Future</h3></a>
"""


def source():
    return next(s for s in prepare.source_catalog() if s["name"] == aa.NAME)


class BenchmarkTests(unittest.TestCase):
    def test_dated_cards_link_directly_and_preserve_one_effort_setting(self):
        item = source()
        self.assertTrue(item["mandatory"])
        self.assertEqual(item["role"], "primary_benchmark")
        self.assertEqual(item["feed"], aa.DOMAIN + "/changelog")
        entries, models = aa.entries(CARDS, item, CUTOFF, today=TODAY)
        self.assertEqual([e["url"] for e in entries], [MODEL, REPORT])
        self.assertEqual(entries[0]["title"], "Sample 3 (High)")
        self.assertEqual(entries[0]["summary"], "Index: 41")
        self.assertEqual(entries[1]["published_at"], "2026-12-24")
        self.assertEqual(entries[1]["title"], "Price & speed")
        self.assertEqual([page["model"] for page in models], ["Sample 3", "Atlas 2.1"])

    @patch.object(prepare.urllib.request, "urlopen")
    def test_quiet_days_are_distinct_from_broken_markup(self, fetch):
        fetch.side_effect = [io.BytesIO(CARDS), io.BytesIO(b"<h4>no longer supported</h4>")]
        cutoff = datetime(2030, 1, 1, tzinfo=timezone.utc)
        quiet = prepare.fetch_feed(source(), cutoff)
        self.assertEqual((quiet["status"], quiet["items"]), ("ok", []))
        self.assertEqual(prepare.fetch_feed(source(), cutoff)["status"], "error")

    def test_previous_model_page_only_supplies_context_for_a_matching_version(self):
        entries, models = aa.entries(CARDS, source(), CUTOFF, today=TODAY)
        self.assertFalse(aa.comparison_pages(entries, models))
        for name in ["Atlas 2.10", "Atlas 2.1.5", "Atlas 2.1-mini", "Atlas 2.1 Pro", "Older 2"]:
            self.assertFalse(aa.comparison_pages([dict(title=name)], models))
        matches = aa.comparison_pages([dict(title="New pricing for ATLAS 2.1")] * 2, models)
        self.assertEqual([p["url"] for p in matches], [aa.DOMAIN + "/models/atlas-2-1"])
        self.assertEqual(matches[0]["listed_on"], "2026-12-20")

    def test_crowded_shortlist_preserves_benchmark_and_security_leads(self):
        entries, _ = aa.entries(CARDS, source(), CUTOFF, today=TODAY)
        other = [dict(title=f"First free Docker tool for local AI models {i}",
                      source=f"Other {i}", url=f"https://example.org/{i}") for i in range(8)]
        alert = dict(title="Ollama security patch", source="Lab", url=URL)
        chosen, _ = curation.shortlist(other + entries + [alert], [], 3, 6)
        self.assertEqual([i["url"] for i in chosen], [URL, REPORT, MODEL])

    @patch.object(fetch_evidence, "open_cache", return_value=nullcontext(None))
    @patch.object(fetch_evidence, "MAX_PAGES", 4)
    def test_references_share_slots_with_reports_without_displacing_lesson(self, _):
        entries, models = aa.entries(CARDS, source(), CUTOFF, today=TODAY)
        manual = dict(url=URL, mandatory=True)
        lesson = dict(url=URL + "/lesson")
        with patch.object(fetch_evidence, "fetch_page", side_effect=lambda x: dict(x, status="ok")):
            results = fetch_evidence.prefetch(entries, [manual], references=[lesson],
                                              benchmark_references=[models[1]])
        self.assertEqual([p["url"] for p in results], [URL, models[1]["url"], REPORT, lesson["url"]])

    @patch.object(fetch_evidence, "MAX_PAGES", 2)
    def test_paused_reference_yields_to_a_fresh_report_and_cached_model(self):
        entries, models = aa.entries(CARDS, source(), CUTOFF, today=TODAY)
        cache = Mock()
        cache.warnings.return_value = {}
        saved = {models[1]["url"]: dict(models[1], status="error", cooldown=True),
                 MODEL: dict(models[0], status="ok", cached=True)}
        cache.lookup.side_effect = lambda item: saved.get(item["url"])
        with patch.object(fetch_evidence, "open_cache", return_value=nullcontext(cache)), \
                patch.object(fetch_evidence, "fetch_page", side_effect=lambda x: dict(x, status="ok")) as fetch:
            results = fetch_evidence.prefetch(entries, [], benchmark_references=models[::-1])
        self.assertEqual({p["url"] for p in results}, {REPORT, MODEL})
        fetch.assert_called_once_with(entries[1])

    def test_research_retains_late_measurement_context_within_budget(self):
        text = "Sample 3. " + "intro " * 700 + "Intelligence Index v5.2. " + "body " * 420
        text += "Cost per task $1. " + "body " * 420 + "Output speed 46 tok/s. " + "tail " * 240
        full = fetch_evidence.article_excerpt(text, benchmark=True)
        pages = [dict(url=REPORT, status="ok", text=full)]
        pages += [dict(url=f"{URL}/{i}", text="x" * 5000) for i in range(35)]
        compact = generate_daily.research_excerpts(pages, {})
        self.assertLessEqual(len(full), 5000)
        self.assertLessEqual(sum(len(p["text"]) for p in compact), 90000)
        for fact in ("Sample 3", "Intelligence Index v5.2", "Cost per task $1", "Output speed 46 tok/s"):
            self.assertIn(fact, compact[0]["text"])

    def test_review_retains_relevant_comparison_and_excludes_unrelated_pages(self):
        pages = [dict(url=u, text="evidence", status="ok") for u in (URL, MODEL, REPORT)]
        research = {"benchmark_references": [{"url": MODEL}]}
        dossier = {"stories": [{"sources": [{"url": URL}]}]}
        doc = brief()
        self.assertEqual(generate_daily.select_evidence("review", pages, dossier, research, doc), pages[:2])
        doc["sections"][0]["kind"] = "engineering"
        self.assertEqual(generate_daily.select_evidence("review", pages, dossier, research, doc), pages[:1])

    def test_named_results_require_direct_retrieved_evidence(self):
        doc = brief()
        story = doc["sections"][0]["stories"][0]
        story["title"]["en"] = "Artificial Analysis tests Sample 3"
        for url in (URL, aa.DOMAIN + "/", aa.DOMAIN + "/changelog", aa.DOMAIN + "/changelog/?page=2",
                    "https://artificialanalysis.ai.example.org/articles/test"):
            story["sources"] = [{"url": url, "label": "Measurement"}]
            with self.assertRaisesRegex(ValueError, "Artificial Analysis"):
                generate_daily.validate_draft(doc, doc["date"], {URL, url})
        story["sources"] = [{"url": REPORT, "label": "Measurement"}]
        with self.assertRaisesRegex(ValueError, "Unretrieved"):
            generate_daily.validate_draft(doc, doc["date"], {URL})
        generate_daily.validate_draft(doc, doc["date"], {URL, REPORT})
