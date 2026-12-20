"""Exercise excerpt selection offline through the complete editorial pipeline."""
import json
from pathlib import Path
import tempfile
import unittest

from automation import generate_daily
from pipeline_fixture import URL, brief


def page(name):
    return {"url": f"https://example.org/{name}", "status": "ok", "text": name * 100}


def source(url):
    return {"sources": [{"url": url}]}


class EvidenceSelectionTests(unittest.TestCase):
    def test_redirects_counterevidence_concept_and_continuity(self):
        pages = [page(name) for name in ("original", "counter", "concept", "history", "unrelated")]
        pages[0]["final_url"] = URL
        dossier = {"stories": [{"facts": [source(URL + "/?utm_source=test")], **source(pages[1]["url"])}],
                   "concept": source(pages[2]["url"]), "continuity_reviews": [source(pages[3]["url"])]}
        selected = generate_daily.select_evidence("draft", pages, dossier, {})
        self.assertEqual(selected, pages[:4])
        self.assertEqual(len(pages), 5)

    def test_ambiguous_mapping_preserves_all_pages(self):
        pages = [page("evidence"), page("other")]
        for stories in ([], [source(URL), {}], [source("https://example.org/missing")]):
            self.assertEqual(generate_daily.select_evidence("draft", pages, {"stories": stories}, {}), pages)

    def test_review_reselects_after_repair_and_preserves_full_audit(self):
        pages = [page(name) for name in ("evidence", "press", "critic", "draft", "repair", "check", "other")]
        pages.append({"status": "error", "url": "https://example.org/error", "error": "HTTP 403"})
        date = "2026-09-30"
        research = {"run_date": date, "coverage": {},
                    "candidates": [{"url": pages[1]["url"], "roles": ["business_strategy", "journalism"]}],
                    "manual_checks": [{"url": pages[2]["url"], "role": "contrarian"}]}
        calls = {}

        class Client:
            def call(_, stage, instructions, inputs, **kwargs):
                calls[stage] = inputs["evidence"]
                if stage == "research":
                    return {"publish": True, "stories": [dict(id=str(i), **source(URL)) for i in range(4)]}
                if stage == "draft":
                    doc = brief()
                    doc["sections"][0]["stories"][0]["sources"][0]["url"] = pages[3]["url"]
                    return doc
                if stage == "review":
                    return {"approved": False, "issues": ["Replace source"],
                            "source_checks": [{"url": pages[5]["url"], "excerpt": "check"}]}
                if stage == "repair":
                    return {"changes": [{"op": "replace", "path": "/sections/0/stories/0/sources/0/url",
                                         "value": pages[4]["url"]}]}
                return {"approved": True, "previous_issues_resolved": True, "issues": [], "checks": ["Corrected"]}

        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            for name, data in (("research-input", research), ("editorial-context", {"run_date": date}),
                               ("evidence", pages)):
                generate_daily.write(output / f"{name}.json", data)
            generate_daily.generate(date, output, Client())
            audit = json.loads((output / "daily-brief.json").read_text())["research_audit"]
            provenance = json.loads((output / "provenance.json").read_text())
        self.assertEqual(calls["research"], pages)
        self.assertEqual(calls["draft"], pages[:1])
        self.assertEqual(calls["review"], pages[:4])
        self.assertEqual(calls["repair"], pages[:-1])
        self.assertEqual(calls["review_repaired"], pages[:3] + pages[4:6])
        self.assertEqual(len(audit["retrieval"]), len(pages))
        self.assertEqual(audit["retrieval"][-1]["error"], "HTTP 403")
        self.assertEqual(set(provenance["retrieved_urls"]), {p["url"] for p in pages[:-1]})
