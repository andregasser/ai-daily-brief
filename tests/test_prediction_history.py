import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from automation import generate_daily, render_daily, restore_checkpoint, update_intelligence as ledger
from pipeline_fixture import URL, brief


class PredictionHistoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "data/predictions.json"
        self.path.parent.mkdir()
        self.doc = brief()
        self.date = self.doc["date"]
        self.item = dict(id="due", created="2026-09-01", status="open", prediction="A launch by September",
                         review_after=self.date, confirmation_criteria=["Available"], falsification_criteria=["Cancelled"])
        self.records = [self.item, dict(self.item, id="closed", status="falsified")]
        ledger.save(self.path, dict(predictions=self.records))
        self.audit = self.doc["research_audit"]
        self.review = dict(kind="prediction", id="due", outcome="confirmed", assessment="Launch documented.",
                           summary={"de": "Start wie erwartet <heute>.", "en": "Launch on time."},
                           sources=[{"label": "Source", "url": URL}])
        self.audit.update(continuity_reviews=[self.review], retrieval=[dict(url=URL, status="ok", final_url=URL+"/news")])
        self.audit["red_team_report"]["source_checks"] = [dict(url=URL+"/news", excerpt="Available today.")]

    def test_verified_outcome_keeps_criteria_and_replays_without_duplicates(self):
        doc = ledger.prepare_predictions(self.doc, self.root)
        self.assertEqual(json.loads(self.path.read_text())["predictions"], self.records)
        self.assertEqual(doc["scorecard"], dict(open=3, progress=0, confirmed=1, falsified=1, expired=0))
        self.assertEqual(doc["last_daily_review"], self.date)
        updated = doc["predictions"][0]
        self.assertEqual(updated["reviews"][0]["summary"], self.review["summary"])
        self.assertEqual(updated["status"], "confirmed")
        self.assertEqual(updated["confirmation_criteria"], self.item["confirmation_criteria"])
        self.assertEqual(doc["predictions"][1], self.records[1])
        ledger.save(self.path, doc)
        self.assertEqual(ledger.prepare_predictions(self.doc, self.root), doc)
        self.review["summary"]["de"] = "Different conclusion"
        with self.assertRaisesRegex(ValueError, "closed"):
            ledger.prepare_predictions(self.doc, self.root)

    def test_no_evidence_leaves_status_open_and_sunday_shows_totals(self):
        self.audit["continuity_reviews"] = [dict(kind="prediction", id="due", assessment="No evidence", sources=[])]
        doc = ledger.prepare_predictions(self.doc, self.root)
        self.assertEqual(doc["predictions"][0]["status"], "open")
        self.assertEqual(doc["predictions"][0]["last_reviewed"], self.date)
        self.audit["prediction_scorecard"] = doc["scorecard"]
        self.assertEqual(render_daily.forecast_history(self.doc, "de"), "")
        self.doc["date"] = "2026-10-04"
        self.assertIn("4 offen", render_daily.forecast_history(self.doc, "de"))
        self.assertIn("1 falsified", render_daily.forecast_history(self.doc, "en"))

    def test_material_updates_have_bilingual_summary_and_link(self):
        self.audit["prediction_scorecard"] = ledger.prepare_predictions(self.doc, self.root)["scorecard"]
        de, en = (render_daily.forecast_history(self.doc, lang) for lang in ("de", "en"))
        self.assertIn("Bestätigt", de)
        self.assertIn("&lt;heute&gt;", de)
        self.assertNotIn("Launch on time", de)
        self.assertIn("Launch on time", en)
        self.assertIn(f'href="{URL}"', en)

    def test_requires_complete_distinct_reviews_for_supplied_ids(self):
        for reviews in ([], [self.review] * 2, [dict(self.review, id="unknown")]):
            with self.subTest(reviews=reviews), self.assertRaises(ValueError):
                ledger.validate_prediction_reviews(dict(self.audit, continuity_reviews=reviews), [self.item], self.date)

    def test_incomplete_research_cannot_start_draft_or_be_restored(self):
        ledger.save(self.root / "editorial-context.json", dict(run_date=self.date, predictions_due_or_near_due=[self.item]))
        ledger.save(self.root / "research-input.json", dict(run_date=self.date, coverage={}))
        ledger.save(self.root / "evidence.json", [])
        client = Mock()
        dossier = dict(publish=True, continuity_reviews=[])
        client.call.return_value = dossier
        with self.assertRaisesRegex(ValueError, "Missing review"):
            generate_daily.generate(self.date, self.root, client)
        client.call.assert_called_once()
        self.assertEqual(client.call.call_args.args[0], "research")
        ledger.save(self.root / "research.json", dossier)
        content = dict(type="output_text", text=json.dumps(dossier))
        ledger.save(self.root / "research.response.json",
                    dict(status="completed", output=[dict(type="message", content=[content])]))
        self.assertFalse(restore_checkpoint.restore(self.root, self.root / "restore", self.date))

    def test_rejects_unverified_early_or_unscorable_outcomes(self):
        for case in ("unapproved", "unavailable", "unchecked", "premature", "resolved", "no criteria",
                     "missing language", "missing sources", "unrelated citation", "expired"):
            audit = copy.deepcopy(self.audit)
            review, item = audit["continuity_reviews"][0], self.item.copy()
            if case == "unapproved":
                audit["red_team_report"]["approved"] = False
            elif case == "unavailable":
                audit["retrieval"][0]["status"] = "error"
            elif case == "unchecked":
                audit["red_team_report"]["source_checks"][0]["excerpt"] = ""
            elif case == "premature":
                item["review_after"] = "2026-10-01"
            elif case == "resolved":
                item["status"] = "confirmed"
            elif case == "no criteria":
                del item["confirmation_criteria"]
            elif case == "missing language":
                del review["summary"]["en"]
            elif case == "missing sources":
                review["sources"] = []
            elif case == "unrelated citation":
                review["sources"][0]["url"] = "https://example.org/other"
            elif case == "expired":
                review["outcome"] = "expired"
            with self.subTest(case=case), self.assertRaises(ValueError):
                ledger.validate_prediction_reviews(audit, [item], self.date)
