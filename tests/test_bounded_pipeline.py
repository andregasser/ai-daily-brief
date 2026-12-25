from __future__ import annotations

import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from automation import fetch_evidence, generate_daily, prepare_daily_context, render_daily, render_visuals, restore_checkpoint, run_step, update_intelligence
from pipeline_fixture import brief, URL


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)

    def test_context_budget_and_source_roles(self):
        packet = prepare_daily_context.editorial_packet("2026-09-30")
        self.assertLessEqual(len(json.dumps(packet, ensure_ascii=False)), 18_000)
        sources = {x["name"]: x for x in prepare_daily_context.source_catalog()}
        self.assertEqual(sources["OpenAI"]["role"], "primary")
        self.assertIn("journalism", sources["Reuters AI"]["roles"])
        self.assertTrue(sources["OpenAI"]["mandatory"])

    def test_timeout_is_measured_and_fails(self):
        code = run_step.run("slow", [sys.executable, "-c", "import time; time.sleep(5)"], .05, self.path)
        self.assertEqual(code, 124)
        timing = json.loads((self.path / "slow.timing.json").read_text())
        self.assertEqual(timing["status"], "timeout")
        self.assertLess(timing["elapsed_seconds"], 2)

    @patch("automation.generate_daily.subprocess.run")
    def test_only_chatgpt_login_allowed(self, run):
        for status in ("Logged in using an API key", "Not logged in"):
            run.return_value = subprocess.CompletedProcess([], 0, "", status)
            with self.assertRaisesRegex(RuntimeError, "ChatGPT login"):
                generate_daily.Codex(self.path)
        self.assertEqual(run.call_count, 2)

    @patch.dict("os.environ", {"OPENAI_API_KEY": "secret", "CODEX_API_KEY": "secret"})
    @patch("automation.generate_daily.subprocess.run")
    def test_codex_isolated_sessions(self, run):
        def execute(args, **kwargs):
            self.assertNotIn("OPENAI_API_KEY", kwargs["env"])
            self.assertNotIn("CODEX_API_KEY", kwargs["env"])
            if args[1] == "login":
                return subprocess.CompletedProcess(args, 0, "", "Logged in using ChatGPT")
            self.assertIn("read-only", args)
            self.assertIn("--ephemeral", args)
            self.assertIn('forced_login_method="chatgpt"', args)
            self.assertNotIn("private prompt", args)
            self.assertIn("private prompt", kwargs["input"])
            Path(args[args.index("--output-last-message")+1]).write_text('{"ok":true}')
            return subprocess.CompletedProcess(args, 0)
        run.side_effect = execute
        client = generate_daily.Codex(self.path)
        for stage in ("research", "draft"):
            self.assertEqual(client.call(stage, "private prompt", {}, seconds=5,
                                         search=stage == "research"), {"ok": True})
        self.assertIn('web_search="live"', run.call_args_list[1].args[0])
        self.assertIn('web_search="disabled"', run.call_args_list[2].args[0])
        with self.assertRaises(generate_daily.ValidationError):
            client.call("review", "private prompt", {}, seconds=5, schema=generate_daily.REVIEW_SCHEMA)
        self.assertFalse((self.path / "review.json").exists())

    @patch("automation.generate_daily.subprocess.run")
    def test_codex_failure_no_retry_or_partial_draft(self, run):
        run.side_effect = [subprocess.CompletedProcess([], 0, "Logged in using ChatGPT", ""),
                           subprocess.CompletedProcess([], 1), subprocess.TimeoutExpired([], 1)]
        client = generate_daily.Codex(self.path)
        for error in (RuntimeError, TimeoutError):
            with self.assertRaises(error):
                client.call("draft", "JSON", {}, seconds=1)
        self.assertEqual(run.call_count, 3)
        self.assertFalse((self.path / "draft.json").exists())

    @patch("automation.generate_daily.prefetch", return_value=[])
    def test_discovered_url_requires_successful_fetch(self, fetch):
        self.prepare_inputs()
        class Client:
            def call(_, *args, **kwargs):
                return {"publish": True, "sources": [{"url": "https://example.org/unverified"}]}
        with self.assertRaisesRegex(ValueError, "did not retrieve"):
            generate_daily.generate("2026-09-30", self.path, Client())
        fetch.assert_called_once()

    @patch("automation.generate_daily.prefetch")
    def test_revise_unavailable_citations_once(self, fetch):
        self.prepare_inputs()
        missing = "https://example.org/unavailable"
        fetch.return_value = [{"status": "error", "url": missing, "error": "HTTP 403"}]
        calls = []
        class Client:
            def call(_, stage, instructions, inputs, **kwargs):
                calls.append(stage)
                if stage == "research":
                    return {"publish": True, "sources": [{"url": missing}]}
                if stage == "research_revision":
                    self.assertFalse(kwargs["search"])
                    self.assertEqual([item["url"] for item in inputs["evidence"]], [URL])
                    return {"publish": True, "stories": [
                        {"id": str(i), "facts": [{"sources": [{"url": URL}]}]} for i in range(4)]}
                if stage == "draft":
                    return brief()
                return {"approved": True, "issues": [], "checks": ["Evidence"]}
        generate_daily.generate("2026-09-30", self.path, Client())
        self.assertEqual(calls, ["research", "research_revision", "draft", "review"])
        self.assertNotIn(missing, json.loads((self.path / "provenance.json").read_text())["retrieved_urls"])

    def test_unknown_citations_and_missing_visuals_are_rejected(self):
        doc = brief()
        generate_daily.validate_draft(doc, doc["date"], {URL})
        doc["research_audit"]["claims"][0]["support"][0]["url"] = "https://example.org/invented"
        with self.assertRaisesRegex(ValueError, "Unretrieved"):
            generate_daily.validate_draft(doc, doc["date"], {URL})
        doc = brief()
        doc["visuals"][0]["target"] = "story-1"
        with self.assertRaisesRegex(ValueError, "unique"):
            generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_primary_evaluation_is_primary_but_reporting_is_not(self):
        doc = brief()
        claim = doc["research_audit"]["claims"][0]
        claim["evidence_state"] = "confirmed_primary"
        claim["support"] = [{"role": "primary_evaluation", "name": "Original evaluation", "url": URL}]
        generate_daily.validate_draft(doc, doc["date"], {URL})
        claim["support"][0]["role"] = "independent_reporting"
        with self.assertRaisesRegex(ValueError, r"claims\[0\].*requires primary evidence"):
            generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_ap_aliases_use_retrieved_urls_without_authorizing_other_articles(self):
        article_id = '89ac416717adbfb1d72f2d85e6ce83d1'
        retrieved = 'https://apnews.com/article/' + article_id
        urls = ['https://apnews.com/article/descriptive-slug-' + article_id,
                'https://apnews.com/article/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
                'https://other.example/article/' + article_id,
                'https://apnews.com.evil.example/article/' + article_id,
                'https://user@apnews.com/article/' + article_id]
        doc = {'stories': [{'sources': [{'url': url} for url in urls]}]}
        generate_daily.align_retrieved_sources(doc, {retrieved})
        self.assertEqual([s['url'] for s in doc['stories'][0]['sources']], [retrieved, *urls[1:]])
        self.assertEqual(generate_daily.all_source_urls(doc) - {retrieved}, set(urls[1:]))

    def test_completed_research_can_resume_without_a_draft_but_requires_new_review(self):
        source = self.path / 'source'
        source.mkdir()
        self.prepare_inputs()
        for name in ('research-input.json', 'editorial-context.json', 'evidence.json'):
            shutil.copyfile(self.path / name, source / name)
        dossier = {'publish': True}
        response = {'status': 'completed', 'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': json.dumps(dossier)}]}]}
        (source / 'research.json').write_text(json.dumps(dossier))
        (source / 'research.response.json').write_text(json.dumps(response))
        (source / 'review.json').write_text('{"approved":true}')
        self.assertTrue(restore_checkpoint.restore(source, self.path, '2026-09-30'))
        self.assertFalse((self.path / 'review.json').exists())
        calls = []
        class Client:
            evidence_urls = set()
            def call(_, stage, *args, **kwargs):
                calls.append(stage)
                return brief() if stage == 'draft' else {'approved': True, 'issues': [], 'checks': ['Fresh review']}
        generate_daily.generate('2026-09-30', self.path, Client())
        self.assertEqual(calls, ['draft', 'review'])
        response['status'] = 'incomplete'
        (source / 'research.response.json').write_text(json.dumps(response))
        self.assertFalse(restore_checkpoint.restore(source, self.path / 'incomplete', '2026-09-30'))

    def test_checkpoint_requires_matching_completed_same_day_data_and_new_review(self):
        source = self.path / "source"
        source.mkdir()
        self.prepare_inputs()
        for name in ("research-input.json", "editorial-context.json", "evidence.json"):
            shutil.copyfile(self.path / name, source / name)
        for phase, value in (("research", {"publish": True}), ("draft", brief())):
            (source / (phase + ".json")).write_text(json.dumps(value))
            response = {"status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": json.dumps(value)}]}]}
            (source / (phase + ".response.json")).write_text(json.dumps(response))
        (source / "review.json").write_text('{"approved": true}')
        self.assertFalse(restore_checkpoint.restore(source, self.path / "wrong", "2026-10-01"))
        self.assertTrue(restore_checkpoint.restore(source, self.path, "2026-09-30"))
        self.assertFalse((self.path / "review.json").exists())
        calls = []
        class Client:
            evidence_urls = set()
            def call(_, stage, *args, **kwargs):
                calls.append(stage)
                return {"approved": True, "issues": [], "checks": ["Fresh review"]}
        generate_daily.generate("2026-09-30", self.path, Client())
        self.assertEqual(calls, ["review"])
        (source / "draft.json").write_text('{"date":"2026-09-30"}')
        self.assertFalse(restore_checkpoint.restore(source, self.path / "mismatch", "2026-09-30"))

    def test_legacy_news_checkpoint_reuses_research_and_recategorizes_the_draft(self):
        self.prepare_inputs()
        old = brief()
        old["sections"][0]["kind"] = "news"
        generate_daily.write(self.path / "research.json", {"publish": True})
        generate_daily.write(self.path / "draft.json", old)
        generate_daily.write(self.path / "checkpoint-restored.json", {"phases": ["research", "draft"]})
        calls = []

        class Client:
            def call(_, stage, *args, **kwargs):
                calls.append(stage)
                return brief() if stage == "draft" else {"approved": True, "issues": [], "checks": ["Review"]}

        generate_daily.generate("2026-09-30", self.path, Client())
        self.assertEqual(calls, ["draft", "review"])

    def test_small_repairs_preserve_original_and_still_require_validation(self):
        doc = brief()
        fixed = generate_daily.apply_repairs(doc, {"changes": [
            {"op": "replace", "path": "/headline/de", "value": "Korrigierter Titel · Redaktion · Test"},
            {"op": "add", "path": "/temporary", "value": True},
            {"op": "remove", "path": "/temporary"},
        ]})
        self.assertEqual(fixed["headline"]["de"], "Korrigierter Titel · Redaktion · Test")
        self.assertNotEqual(doc["headline"]["de"], fixed["headline"]["de"])
        self.assertEqual(doc["sections"], fixed["sections"])
        generate_daily.validate_draft(fixed, fixed["date"], {URL})
        for path in ("", "/sections/-1", "/sections/999"):
            with self.assertRaises(ValueError):
                generate_daily.apply_repairs(doc, {"changes": [{"op": "replace", "path": path, "value": "x"}]})

    def test_repair_appends_evidence_and_handles_cancelled_object_edit(self):
        original = {"support": [{"url": URL}], "body": {"de": "Original"}}
        result = generate_daily.apply_repairs(original, {"changes": [
            {"op": "add", "path": "/support/1", "value": {"url": "https://example.org/second"}},
            {"op": "replace", "path": "/body/ de", "value": "Temporary"},
            {"op": "remove", "path": "/body/ de"},
            {"op": "replace", "path": "/body/de", "value": "Corrected"},
        ]})
        self.assertEqual(len(result["support"]), 2)
        self.assertEqual(result["body"], {"de": "Corrected"})
        self.assertEqual(original["body"], {"de": "Original"})
    def test_refused_review_keeps_last_edition_and_bounds_repair(self):
        self.prepare_inputs()
        calls = []
        class Client:
            evidence_urls = set()
            def call(_, stage, *args, **kwargs):
                calls.append(stage)
                if stage == "research": return {"publish": True, "stories": [], "continuity_reviews": []}
                if stage == "draft": return brief()
                if stage == "repair": return {"changes": [{"op": "replace", "path": "/headline/de", "value": "Korrigiert · Redaktion · Test"}]}
                return {"approved": False, "issues": ["Unsupported factual claim"], "checks": ["Evidence"]}
        with self.assertRaisesRegex(ValueError, "Material review issues"):
            generate_daily.generate("2026-09-30", self.path, Client())
        self.assertEqual(calls, ["research", "draft", "review", "repair", "review_repaired"])
        self.assertFalse((self.path / "daily-brief.json").exists())

    def test_approved_generation_renders_and_validates_in_isolation(self):
        self.prepare_inputs()
        class Client:
            evidence_urls = set()
            def call(_, stage, *args, **kwargs):
                self.assertIn(generate_daily.newsletter.SECTION_GUIDE, args[0])
                self.assertNotIn("{{SECTION_GUIDE}}", args[0])
                if stage == "research": return {"publish": True, "stories": [], "continuity_reviews": []}
                if stage == "draft": return brief()
                self.assertTrue(kwargs["search"])
                self.assertEqual(args[1]["draft"]["research_audit"]["source_coverage"], {})
                audit = args[1]['draft']['research_audit']
                self.assertEqual(audit['selection']['selected_stories'], sum(len(s['stories']) for s in args[1]['draft']['sections']))
                self.assertEqual(len(audit['visual_provenance']), 3)
                return {"approved": True, "issues": [], "checks": ["Evidence and bilingual equivalence"]}
        generate_daily.generate("2026-09-30", self.path, Client())
        output = json.loads((self.path / "daily-brief.json").read_text())
        self.assertTrue(output["research_audit"]["red_team_report"]["approved"])
        self.assertEqual(len(output["research_audit"]["visual_plan"]), 3)
        selected = output["research_audit"]["selection"]["items"]
        self.assertEqual([item["kind"] for item in selected], ["models", "models", "models", "quick"])
        self.assertEqual(selected[-1]["url"], URL)
        for folder in ("automation", "config", "data"):
            shutil.copytree(ROOT / folder, self.path / folder, ignore=shutil.ignore_patterns("__pycache__"))
        # The fixture reuses a published date. Keep its empty feed log isolated from the real edition.
        (self.path / "data/source_metrics.json").write_text(json.dumps({"sources": {}}))
        subprocess.run([sys.executable, str(self.path / "automation/render_daily.py"), str(self.path / "daily-brief.json"), "--date", "2026-09-30", "--approved"], check=True, capture_output=True)
        subprocess.run([sys.executable, str(self.path / "automation/validate_daily.py"), "2026-09-30"], check=True, capture_output=True)
        self.assertEqual(json.loads((self.path / "data/latest.json").read_text())["date"], "2026-09-30")

    @patch("automation.generate_daily.prefetch")
    def test_review_discoveries_need_local_evidence_before_citation(self, fetch):
        self.prepare_inputs()
        blocked = "https://apnews.com/article/" + "a" * 32
        discovered = "https://example.org/analysis"
        checks = [{"url": url, "excerpt": "Independent check", "assessment": "Check scope"}
                  for url in (blocked, discovered, discovered + "/")]
        path = self.path / "evidence.json"
        generate_daily.write(path, json.loads(path.read_text()) +
                             [{"url": blocked, "status": "error", "error": "HTTP 403"}])
        fetch.return_value = [{"url": discovered, "status": "ok", "text": "Retrieved analysis"}]

        class Client:
            def call(_, stage, instructions, inputs, **kwargs):
                if stage == "research":
                    return {"publish": True, "stories": [{"id": "s", "sources": [{"url": URL}]}]}
                if stage == "draft":
                    return brief()
                if stage == "review":
                    return {"approved": False, "source_checks": checks, "issues": [
                        {"paths": ["$.draft.sections[0].stories[0].body.de[0]",
                                   "$.draft.research_audit.counterevidence[0].assessment"],
                         "issue": "Conflicting reports", "correction": "Disclose the discrepancy"},
                        {"paths": ["$.draft.sections[1].stories[0].body.en[0]"],
                         "issue": "Additional benchmark", "correction": "Add corroboration"}]}
                if stage == "repair":
                    self.assertEqual(set(inputs["allowed_citation_urls"]), {URL, discovered})
                    self.assertNotIn(checks[0], inputs["independent_source_checks"])
                    self.assertNotIn(blocked, json.dumps(inputs))
                    self.assertEqual(inputs["unavailable_review_pages"],
                                     [{"host": "apnews.com", "reason": "HTTP 403"}])
                    self.assertNotIn("retrieval", inputs["draft"]["research_audit"])
                    self.assertTrue(all(p["status"] == "ok" for p in inputs["evidence"]))
                    return {"changes": [{"op": "add", "path": "/sections/0/stories/0/sources/1",
                                         "value": {"label": "Analysis", "url": discovered}}]}
                self.assertIn(fetch.return_value[0], inputs["evidence"])
                return {"approved": True, "issues": [], "previous_issues_resolved": True, "checks": ["OK"]}

        generate_daily.generate("2026-09-30", self.path, Client())
        fetch.assert_called_once_with([{"url": discovered}], [])
        audit = json.loads((self.path / "daily-brief.json").read_text())["research_audit"]
        self.assertEqual([p["status"] for p in audit["retrieval"]], ["ok", "error", "ok"])
        self.assertEqual(audit["initial_review_source_checks"], checks)
        urls = json.loads((self.path / "provenance.json").read_text())["retrieved_urls"]
        self.assertEqual(set(urls), {URL, discovered})

    @patch("automation.generate_daily.prefetch")
    def test_failed_review_discovery_cannot_be_added_by_repair(self, fetch):
        self.prepare_inputs()
        blocked = "https://example.org/unavailable"
        fetch.return_value = [{"url": blocked, "status": "error", "error": "HTTP 403"}]

        class Client:
            def call(_, stage, instructions, inputs, **kwargs):
                if stage == "research":
                    return {"publish": True}
                if stage == "draft":
                    return brief()
                if stage == "review":
                    return {"approved": False, "issues": ["Add citation"], "source_checks": [{"url": blocked}]}
                self.assertEqual(stage, "repair")
                self.assertNotIn(blocked, inputs["allowed_citation_urls"])
                return {"changes": [{"op": "replace", "path": "/sections/0/stories/0/sources/0/url",
                                     "value": blocked}]}

        with self.assertRaisesRegex(ValueError, "Unretrieved citation URLs"):
            generate_daily.generate("2026-09-30", self.path, Client())
        self.assertFalse((self.path / "daily-brief.json").exists())

    def test_repair_retains_supplementary_review_evidence(self):
        self.prepare_inputs()
        gap = "Five excerpts were truncated. No further retrieval was performed."
        checks = [{"url": URL, "excerpt": "51% of attempted questions",
                   "assessment": "Independent retrieval clarified the denominator."}]
        issues = [{"paths": ["$.draft.research_audit.claims[0].claim"],
                   "issue": "Wrong denominator", "correction": "Use attempted questions"}]
        calls = []

        class Client:
            def call(_, stage, instructions, inputs, **kwargs):
                calls.append(stage)
                if stage == "research":
                    return {"publish": True, "coverage_gaps": [gap]}
                if stage == "draft":
                    return brief()
                if stage == "repair":
                    self.assertNotIn("draft", inputs)
                    self.assertEqual(inputs["independent_source_checks"], checks)
                    return {"changes": [{"op": "replace", "path": "/research_audit/claims/0/claim",
                                         "value": "51% of attempted questions"}]}
                audit = inputs["draft"]["research_audit"]
                self.assertNotIn("coverage", inputs)
                self.assertIn("source_coverage", audit)
                self.assertIn("before independent review", audit["coverage_gaps"][0])
                if stage == "review":
                    return {"approved": False, "issues": issues, "checks": ["Methodology"],
                            "source_checks": checks}
                self.assertFalse(kwargs.get("search"))
                self.assertEqual(inputs["previous_issues"], issues)
                self.assertEqual(audit["initial_review_source_checks"], checks)
                self.assertEqual(audit["claims"][0]["claim"], checks[0]["excerpt"])
                return {"approved": True, "previous_issues_resolved": True, "issues": [], "checks": ["Corrected"], "source_checks": []}

        generate_daily.generate("2026-09-30", self.path, Client())
        self.assertEqual(calls, ["research", "draft", "review", "repair", "review_repaired"])
        audit = json.loads((self.path / "daily-brief.json").read_text())["research_audit"]
        self.assertEqual(audit["initial_review_source_checks"], checks)
        self.assertIn(gap, audit["coverage_gaps"][0])
        self.assertEqual(audit["red_team_report"]["source_checks"], [])

    def test_published_continuity_keeps_reviewed_corrections(self):
        self.prepare_inputs()
        class Client:
            evidence_urls = set()
            def call(_, stage, *args, **kwargs):
                if stage == "research": return {"publish": True, "continuity_reviews": [{"assessment": "Unverified old observation"}]}
                if stage == "draft": return brief()
                if stage == "review": return {"approved": False, "issues": ["Remove unverified continuity observation"], "checks": ["Continuity"]}
                if stage == "repair": return {"changes": [{"op": "replace", "path": "/research_audit/continuity_reviews", "value": []}]}
                return {"approved": True, "previous_issues_resolved": True, "issues": [], "checks": ["Corrected continuity"]}
        generate_daily.generate("2026-09-30", self.path, Client())
        final = json.loads((self.path / "daily-brief.json").read_text())
        self.assertEqual(final["research_audit"]["continuity_reviews"], [])

    def prepare_inputs(self):
        for name, data in {"research-input": {"run_date": "2026-09-30", "coverage": {}},
                           "editorial-context": {"run_date": "2026-09-30"},
                           "evidence": [{"url": URL, "status": "ok", "text": "Synthetic evidence"}]}.items():
            (self.path / f"{name}.json").write_text(json.dumps(data))

    def test_render_persists_bilingual_diagrams_and_preserves_history(self):
        shutil.copytree(ROOT / "data", self.path / "data")
        doc = brief()
        render_visuals.materialize(doc, self.path)
        self.assertEqual(len(list((self.path / "assets/illustrations").glob("*.svg"))), 6)
        self.assertNotEqual(doc["cover"]["illustration"]["src"]["de"], doc["cover"]["illustration"]["src"]["en"])
        before = json.loads((self.path / "data/claims.json").read_text())["claims"]
        update_intelligence.update(doc, self.path)
        update_intelligence.update(doc, self.path)
        after = json.loads((self.path / "data/claims.json").read_text())["claims"]
        self.assertEqual(after[:len(before)], before)
        self.assertEqual(len(after), len(before) + 4)
        svg = (self.path / doc["visuals"][0]["src"]["en"]).read_text()
        self.assertIn("From source to verification", svg)
        self.assertIn('aria-labelledby="title desc"', svg)

    def test_article_extraction_ignores_scripts_and_navigation(self):
        parser = fetch_evidence.ArticleText()
        parser.feed('<nav>Noise</nav><main><h1>Actual headline</h1><script>do evil()</script><p>Evidence.</p></main><footer>Noise</footer>')
        self.assertEqual(parser.text(), "Actual headline Evidence.")
        with self.assertRaises(ValueError):
            fetch_evidence.public_url("file:///etc/passwd")


if __name__ == "__main__":
    unittest.main()
