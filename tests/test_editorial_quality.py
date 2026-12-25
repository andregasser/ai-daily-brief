import json
import unittest
from contextlib import nullcontext
from unittest.mock import patch

from jsonschema import ValidationError

from automation import fetch_evidence, generate_daily, prepare_daily_context, render_daily
from pipeline_fixture import URL, brief


class EditorialTests(unittest.TestCase):
    def test_distinct_headlines_in_both_languages(self):
        for lang in ("de", "en"):
            doc = brief()
            stories = doc["sections"][0]["stories"]
            stories[1]["title"][lang] = "  " + stories[0]["title"][lang].upper() + "!"
            with self.assertRaisesRegex(ValueError, "distinct"):
                generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_news_does_not_use_boilerplate(self):
        doc = brief()
        for lang in ("de", "en"):
            html = render_daily.render(doc, lang)
            for label in ("Praxistest", "Practical check", "Signal vs. Hype", "confirmed_primary"):
                self.assertNotIn(label, html)
        doc["sections"][0]["stories"][0]["engineering"] = doc["headline"]
        with self.assertRaises(ValidationError):
            generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_reading_budgets_and_formats(self):
        for lang in ("de", "en"):
            for field in ("headline", "outlook", "short", "length", "concept"):
                with self.subTest(lang=lang, field=field):
                    doc = brief()
                    if field == "headline":
                        doc["headline"][lang] = "Only one topic"
                    if field == "concept":
                        doc["concept"]["example"][lang] = "Word " * 160
                    if field == "outlook":
                        doc["what_next"][lang][0] = "Word " * 31
                    if field == "short":
                        doc["sections"][1]["stories"][0]["body"][lang].append("Extra paragraph")
                    if field == "length":
                        doc["sections"][0]["stories"][0]["body"][lang] = ["Word " * 91]
                    with self.assertRaises(ValueError):
                        generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_story_cannot_copy_another_paragraph(self):
        doc = brief()
        doc["sections"][0]["stories"][0]["body"]["de"][0] = doc["sections"][0]["stories"][1]["body"]["de"][0]
        with self.assertRaisesRegex(ValueError, "repeats"):
            generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_no_forecasts_required_on_quiet_days(self):
        doc = brief()
        doc.update(predictions=[], what_next={"de": [], "en": []}, visuals=[])
        generate_daily.validate_draft(doc, doc["date"], {URL})
        for lang in ("de", "en"):
            self.assertNotIn("digest-outlook", render_daily.render(doc, lang))

    def test_outlook_and_predictions_correspond(self):
        doc = brief()
        doc["what_next"]["de"].append("Eine weitere Prognose ohne Kriterien.")
        with self.assertRaisesRegex(ValueError, "outlook"):
            generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_excerpt_retains_late_methodology_and_exclusions_in_order(self):
        lead = "Researchers report 51 percent. "
        text = (lead + "Background. " * 600 + "The sample size was 94. "
                + "Details. " * 300 + "Skipped responses were excluded. " + "Appendix. " * 200)
        excerpt = fetch_evidence.article_excerpt(text)
        self.assertTrue(excerpt.startswith(lead))
        self.assertEqual(excerpt.count(" […] "), 2)
        self.assertLess(excerpt.index("sample size"), excerpt.index("were excluded"))
        self.assertLessEqual(len(excerpt), 5000)
        self.assertEqual(fetch_evidence.article_excerpt(lead), lead)
        self.assertEqual(fetch_evidence.article_excerpt("A" * 6100), "A" * 5000)

    def test_independent_sources_fit_existing_limit_and_mandatory_priority(self):
        def item(name, role):
            return dict(url=f"https://{name}.example/news", source=name, role=role)
        manual = [dict(item(f"check{i}", "primary"), mandatory=True) for i in range(12)]
        candidates = [item(f"vendor{i}", "primary") for i in range(25)]
        candidates += [item("news", "journalism"), item("news", "journalism"),
                       item("analysis", "contrarian"), item("report", "journalism")]
        with patch.object(fetch_evidence, "open_cache", return_value=nullcontext(None)), \
                patch.object(fetch_evidence, "fetch_page", side_effect=lambda x: dict(x, status="ok")):
            pages = fetch_evidence.prefetch(candidates, manual)
        self.assertEqual(len({p["url"] for p in pages}), fetch_evidence.MAX_PAGES)
        self.assertEqual([p["url"] for p in pages[:12]], [p["url"] for p in manual])
        self.assertEqual({p["source"] for p in pages[12:15]}, {"news", "analysis", "report"})

    def test_memory_orders_by_date_rotates_due_items_and_counts_both_caps(self):
        due = dict(status="open", review_after="2026-12-01", prediction="Test " * 60,
                   confirmation_criteria=["Result " * 50], falsification_criteria=["Opposite"])
        predictions = [dict(due, id=f"p{i:02}") for i in range(18)]
        predictions += [dict(due, id="closed", status="confirmed"),
                        dict(due, id="later", review_after="2027-03-01"),
                        dict(due, id="soon", review_after="2026-12-23")]
        claims = [dict(id=str(i), date="2026-12-12") for i in range(25)]
        claims += [dict(id="new", date="2026-12-20"), dict(id="future", date="2027-01-01")]
        concepts = [dict(id="latest", last_seen="2026-12-20")] + [
            dict(id=str(i), last_seen="2026-12-01") for i in range(18)]
        data = {"data/predictions.json": {"predictions": predictions},
                "data/claims.json": {"claims": claims}, "data/concepts.json": {"concepts": concepts}}
        key = "predictions_due_or_near_due"
        with patch.object(prepare_daily_context, "load_json", side_effect=data.get):
            packet = prepare_daily_context.editorial_packet("2026-12-21")
            self.assertEqual(packet["recent_concepts"][0]["id"], "latest")
            self.assertEqual(packet["recent_or_contested_claims"][0]["id"], "new")
            self.assertEqual(packet["omitted_context"]["recent_or_contested_claims"], 26 - len(packet["recent_or_contested_claims"]))
            self.assertEqual(len(packet[key]) + packet["omitted_context"][key], 19)
            self.assertLessEqual(len(json.dumps(packet, ensure_ascii=False)), 18000)
            self.assertEqual(packet[key][0]["id"], "p00")
            for field in ("prediction", "confirmation_criteria", "falsification_criteria"):
                self.assertEqual(packet[key][0][field], due[field])
            predictions[0]["last_reviewed"] = "2026-12-21"
            self.assertEqual(prepare_daily_context.editorial_packet("2026-12-22")[key][0]["id"], "p01")
