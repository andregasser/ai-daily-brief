"""Exercise excerpt selection offline through the complete editorial pipeline."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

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

    @patch("automation.generate_daily.prefetch")
    def test_compact_repair_includes_review_sources_and_preserves_full_audit(self, fetch):
        pages = [page(name) for name in ("evidence", "press", "critic", "dossier", "unused", "checked")]
        extra = page("new")
        extra["final_url"] = "https://example.org/redirect"
        failed = {"url": "https://example.org/blocked", "status": "error", "error": "HTTP 403"}
        fetch.return_value = [extra, failed]
        date = "2026-09-30"
        research = {"run_date": date, "coverage": {},
                    "candidates": [{"url": pages[1]["url"], "roles": ["journalism"]}],
                    "manual_checks": [{"url": pages[2]["url"], "role": "contrarian"}]}
        checks = [{"url": p["url"]} for p in (pages[5], extra, failed)]
        issue = {"paths": ["$.draft.predictions[1].prediction"], "forecast_logic_only": False,
                 "issue": "Availability changed", "correction": "Use the latest rollout status"}
        client = Mock()
        client.call.side_effect = [
            {"publish": True, "stories": [dict(id=str(i), **source(pages[3]["url"])) for i in range(4)]},
            brief(), {"approved": False, "issues": [issue], "source_checks": checks},
            {"changes": [{"op": "add", "path": "/sections/0/stories/0/sources/1",
                          "value": {"label": "Status", "url": extra["final_url"]}}]},
            {"approved": True, "previous_issues_resolved": True, "issues": [], "checks": ["Corrected"]}]
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            for name, data in (("research-input", research), ("editorial-context", {"run_date": date}),
                               ("evidence", pages)):
                generate_daily.write(output / f"{name}.json", data)
            generate_daily.generate(date, output, client)
            audit = json.loads((output / "daily-brief.json").read_text())["research_audit"]
        calls = client.call.call_args_list
        self.assertEqual([c.args[0] for c in calls], ["research", "draft", "review", "repair", "review_repaired"])
        self.assertFalse(calls[3].kwargs["search"])
        packet = calls[3].args[2]
        selected = pages[:4] + [pages[5], extra]
        self.assertEqual(packet["evidence"], selected)
        self.assertEqual(packet["draft"]["sections"], brief()["sections"])
        self.assertEqual(packet["independent_source_checks"], checks[:2])
        self.assertEqual(set(packet["allowed_citation_urls"]), {p["url"] for p in selected} | {extra["final_url"]})
        self.assertNotIn(failed["url"], json.dumps(packet))
        self.assertEqual(calls[4].args[2]["evidence"], selected)
        self.assertEqual(len(audit["retrieval"]), len(pages) + 2)
        self.assertEqual(audit["initial_review_source_checks"], checks)

    def test_unlinked_forecast_uses_compact_context_and_rejects_omitted_citation(self):
        pages = [page("evidence"), page("other")]
        inputs = {"dossier": {"stories": [source(URL)]}, "independent_source_checks": [], "evidence": pages}
        issues = [{"paths": ["/what_next/de/0"], "forecast_logic_only": False}]
        client = Mock()
        client.call.return_value = {"changes": [{"op": "replace", "path": "/sections/0/stories/0/sources/0/url",
                                                 "value": pages[1]["url"]}]}
        with self.assertRaisesRegex(ValueError, "outside the supplied excerpts"):
            generate_daily.repair_draft(client, "Repair", inputs, brief(), issues)
        client.call.assert_called_once()
        self.assertEqual(client.call.call_args.args[2]["evidence"], pages[:1])
        self.assertEqual(inputs["evidence"], pages)

    def test_unclear_mapping_and_schema_repair_keep_full_context(self):
        pages = [page("evidence"), page("other")]
        issue = {"paths": ["/what_next/en/0"], "forecast_logic_only": False}
        for stories, finding, editorial in (([source(URL), {}], issue, True),
                                           ([source(URL)], {"paths": ["/what_next/en/9"]}, True),
                                           ([source(URL)], issue, False)):
            with self.subTest(stories=stories, finding=finding, editorial=editorial):
                inputs = {"dossier": {"stories": stories}, "evidence": pages, "schema": {"title": "Draft"}}
                if editorial:
                    inputs["independent_source_checks"] = []
                client = Mock()
                client.call.return_value = {"changes": [{"op": "replace", "path": "/what_next/en/0",
                                                         "value": "Updated forecast"}]}
                generate_daily.repair_draft(client, "Repair", inputs, brief(), [finding])
                packet = client.call.call_args.args[2]
                self.assertEqual(packet["evidence"], pages)
                self.assertEqual(packet["schema"], inputs["schema"])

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
