"""Security selection and presentation using fictional, offline reports."""
from contextlib import nullcontext
import unittest
from unittest.mock import patch

from jsonschema import ValidationError
from automation import curation, fetch_evidence, generate_daily, newsletter, prepare_daily_context
from automation import render_daily, validate_daily
from pipeline_fixture import URL, brief, localized


def candidate(title, source="tech", **changes):
    item = dict(title=title, source=source, url=f"https://{source}.example/article",
                tier=2, published_at="2026-12-25")
    return {**item, **changes}


def security_brief(category="lab"):
    doc = brief()
    story = doc["sections"][0]["stories"].pop()
    story.update(security_type=category,
                 title=localized("Testteam prüft die Zugriffsrechte eines KI-Assistenten",
                                 "Test team checks an AI assistant’s permissions"),
                 body={"de": ["Dieser Test verwendet ausschliesslich erfundene Beispieldaten."],
                       "en": ["This test uses only fictional sample data."]})
    doc["sections"].insert(1, {"kind": "security", "stories": [story]})
    return doc


class DiscoveryTests(unittest.TestCase):
    def test_feed_roles_and_ai_filter(self):
        sources = [s for s in prepare_daily_context.source_catalog() if "security" in s["roles"]]
        self.assertTrue(all(s.get("feed") for s in sources))
        self.assertTrue({"primary", "journalism", "discovery"} <= {s["role"] for s in sources})
        chosen, log = curation.shortlist([
            candidate("Email account breach reported", roles=["journalism", "security"]),
            candidate("AI company announces new offices", "vendor", roles=["security"]),
            candidate("MCP client vulnerability fixed", "dev", roles=["primary", "security"]),
        ], [], 50, 6)
        self.assertEqual([c["source"] for c in chosen], ["dev"])
        self.assertEqual(log[0]["decision"], "no clear AI security connection")
        self.assertEqual(chosen[0]["discovery"], "security")

    def test_detection_across_general_feeds_and_short_release_notes(self):
        for title in ("ChatGPT data leak", "Schwachstelle in Ollama", "Cyberangriffe mit KI",
                      "AI-assisted phishing", "Prompt injection in a coding assistant",
                      "Schutzmassnahmen für KI-Agenten", "New MCP security advisory"):
            with self.subTest(title=title):
                self.assertEqual(curation.signals(candidate(title)), "security")
        release = candidate("Ollama v1.2.3", url="https://github.com/test/app/releases/tag/v1.2.3",
                            summary="Security patch")
        self.assertEqual(curation.signals(release), "security")
        self.assertNotEqual(curation.signals(candidate("National security rules for AI chips")), "security")

    @patch.object(fetch_evidence, "MAX_PAGES", 4)
    @patch.object(fetch_evidence, "open_cache", return_value=nullcontext(None))
    def test_concrete_alert_precedes_generic_guides_in_both_budgets(self, _):
        guides = [candidate(f"AI security guide for teams {i}", f"team{i}") for i in range(8)]
        alert = candidate("Ollama vulnerability patched", "team0", url=URL)
        chosen, _ = curation.shortlist(guides + [alert], [], 6, 1)
        self.assertEqual(chosen[0]["url"], URL)
        with patch.object(fetch_evidence, "fetch_page", side_effect=lambda x: dict(x, status="ok")):
            pages = fetch_evidence.prefetch(chosen, [])
        self.assertIn(URL, [p["url"] for p in pages])

    def test_dated_followup_keeps_context_and_reaches_a_crowded_shortlist(self):
        old = dict(date="2026-12-24", title=localized("Original report"), url=URL)
        patch_note = candidate("AI assistant security patch", url=URL)
        items = [candidate(f"First free Docker tool for AI models {i}", f"news{i}") for i in range(8)]
        chosen, _ = curation.shortlist(items + [patch_note], [old], 3, 1)
        self.assertEqual(len(chosen), 3)
        self.assertEqual(chosen[0]["previous"]["date"], old["date"])
        self.assertEqual(chosen[0]["discovery"], "security")
        self.assertFalse(chosen[0].get("low_priority"))

    @patch.object(fetch_evidence, "MAX_PAGES", 6)
    @patch.object(fetch_evidence, "open_cache", return_value=nullcontext(None))
    def test_retrieval_budget_keeps_mandatory_sources_and_lesson(self, _):
        stories = [candidate("News", "general", score=99)]
        stories += [candidate("AI data leak", f"report{i}", score=40, discovery="security")
                    for i in range(6)]
        manual = [candidate("Mandatory", "manual", mandatory=True)]
        lesson = candidate("Lesson", "lesson")
        with patch.object(fetch_evidence, "fetch_page", side_effect=lambda x: dict(x, status="ok")):
            pages = fetch_evidence.prefetch(stories, manual, references=[lesson])
        self.assertEqual(len(pages), 6)
        self.assertEqual(sum(p.get("discovery") == "security" for p in pages), 4)
        self.assertIn("lesson", [p["source"] for p in pages])
        self.assertIn("manual", [p["source"] for p in pages])

    def test_long_advisory_retains_fix_and_exposure_detail_within_budget(self):
        text = "Issue reported. " + "Context. " * 800 + "Fixed in release A. " + "More. " * 400
        text += "No evidence of exposure. " + "End. " * 400
        excerpt = fetch_evidence.article_excerpt(text, security=True)
        pages = [dict(url=f"{URL}/{i}", text=excerpt, status="ok") for i in range(fetch_evidence.MAX_PAGES)]
        research = {"candidates": [{"url": pages[0]["url"], "discovery": "security"}]}
        news = generate_daily.research_excerpts(pages, research)
        self.assertLessEqual(sum(len(p["text"]) for p in news), 90000)
        for passage in ("Issue reported", "Fixed in release A", "No evidence of exposure"):
            self.assertIn(passage, news[0]["text"])


class SecuritySectionTests(unittest.TestCase):
    def test_labels_order_and_omission(self):
        for category, labels in newsletter.SECURITY_LABELS.items():
            doc = security_brief(category)
            generate_daily.validate_draft(doc, doc["date"], {URL})
            for lang, label in labels.items():
                html = render_daily.render(doc, lang)
                self.assertIn(f'data-security-type="{category}">{label}', html)
                self.assertLess(html.index("News &amp; Releases"), html.index('id="ai-security"'))
                self.assertLess(html.index("AI Security"), html.index("Quick Links"))
                validate_daily.validate_newsletter(html, lang, lang)
                with self.assertRaises(AssertionError):
                    validate_daily.validate_newsletter(html.replace(label, "Unknown"), lang, lang)
                self.assertNotIn("AI Security", render_daily.render(brief(), lang))

    def test_security_can_open_and_no_empty_or_duplicate_sections(self):
        doc = security_brief()
        news = doc["sections"].pop(0)
        doc["sections"][1]["stories"].extend(news["stories"])
        generate_daily.validate_draft(doc, doc["date"], {URL})
        validate_daily.validate_newsletter(render_daily.render(doc, "de"), "de")
        with self.assertRaisesRegex(ValueError, "once"):
            newsletter.check_order([("security", 2), ("security", 2)])
        for size in (0, 5):
            with self.assertRaises(ValueError):
                newsletter.check_order([("news", 4), ("security", size)])

    def test_type_mandatory_and_exclusive_to_security(self):
        doc = security_brief()
        del doc["sections"][1]["stories"][0]["security_type"]
        with self.assertRaises(ValidationError):
            generate_daily.validate_draft(doc, doc["date"], {URL})
        doc = brief()
        doc["sections"][0]["stories"][0]["security_type"] = "leak"
        with self.assertRaises(ValidationError):
            generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_no_incident_from_early_signal_or_missing_claim_support(self):
        for category in ("attack", "leak"):
            doc = security_brief(category)
            doc["sections"][1]["stories"][0]["evidence"] = "early_signal"
            with self.assertRaisesRegex(ValueError, "Preliminary"):
                generate_daily.validate_draft(doc, doc["date"], {URL})
        doc = security_brief()
        doc["sections"][1]["stories"][0]["sources"] = [dict(url=URL + "/other", label="Other")]
        with self.assertRaisesRegex(ValueError, "claim-level"):
            generate_daily.validate_draft(doc, doc["date"], {URL, URL + "/other"})

    def test_identifiers_must_agree_and_appear_in_cited_material(self):
        doc = security_brief("vulnerability")
        body = doc["sections"][1]["stories"][0]["body"]
        body["en"][0] += " CVE-2099-0001"
        with self.assertRaisesRegex(ValueError, "both languages"):
            generate_daily.validate_draft(doc, doc["date"], {URL})
        body["de"][0] += " CVE-2099-0001"
        pages = [dict(url=URL + "/other", status="ok", text="CVE-2099-0001")]
        with self.assertRaisesRegex(ValueError, "absent"):
            generate_daily.validate_draft(doc, doc["date"], {URL}, pages=pages)
        pages[0]["final_url"] = URL
        generate_daily.validate_draft(doc, doc["date"], {URL}, pages=pages)
