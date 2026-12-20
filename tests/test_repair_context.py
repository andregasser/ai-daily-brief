import json
import unittest
from unittest.mock import Mock

from automation import generate_daily, repair_context
from pipeline_fixture import brief, URL


class RepairContextTests(unittest.TestCase):
    def setUp(self):
        self.doc = brief()
        self.doc["research_audit"]["claims"][1]["contradictions"] = ["Unclear denominator"]
        for language in ("de", "en"):
            self.doc["concept"]["technical_depth"][language] *= 4
        self.paths = [
            f"$.draft.{field.format(language)}"
            for field in ("editorial_lead.{}", "sections[1].stories[0].title.{}",
                          "sections[1].stories[0].body.{}[1]", "concept.technical_depth.{}[3]")
            for language in ("de", "en")
        ] + ["$.draft.research_audit.claims[1].claim", "$.draft.research_audit.claims[1].contradictions[0]"]
        self.issues = [{"paths": self.paths, "issue": "51% of what?", "correction": "Specify attempts"}]
        self.inputs = {
            "evidence": [{"url": URL, "status": "ok", "text": "Survey excerpt"},
                         {"url": "https://other.org", "status": "ok", "text": "Unrelated article"}],
            "independent_source_checks": [{"url": URL + "/", "excerpt": "51% of attempts"},
                                          {"url": "https://other.org", "excerpt": "Unrelated check"}],
            "dossier": {"rejected": ["Unrelated event"]}, "schema": {"title": "Unrelated schema"},
        }

    def test_ten_locations_only_include_relevant_context(self):
        client = Mock()
        client.call.return_value = {"changes": [
            {"op": "replace", "path": "/research_audit/claims/1/claim", "value": "51% of attempts"}]}
        fixed = generate_daily.repair_draft(client, "Write a full edition", self.inputs, self.doc, self.issues)
        client.call.assert_called_once()
        _, prompt, data = client.call.call_args.args
        self.assertNotIn("Write a full edition", prompt)
        self.assertEqual(len(data["editable_paths"]), 10)
        self.assertIn("/sections/1/stories/0/body/en/1", data["editable_paths"])
        self.assertIn("/concept/technical_depth/de/3", data["editable_paths"])
        self.assertNotIn("Unrelated", json.dumps(data))
        self.assertNotIn("/sections/0/stories/0", data["draft_blocks"])
        self.assertEqual(len(data["independent_source_checks"]), 1)
        self.assertEqual(fixed["sections"], self.doc["sections"])
        self.assertLess(len(json.dumps(data)), len(json.dumps(self.doc)))

    def test_single_pointer_includes_translation_and_redirect(self):
        pages = [{"url": "https://original.org", "final_url": URL, "status": "ok", "text": "source"}]
        data = repair_context.focused_inputs(self.doc, [{"paths": ["/sections/0/stories/1/title/de"]}],
                                             pages, [{"url": "https://original.org"}])
        self.assertEqual(data["editable_paths"], ["/sections/0/stories/1/title/de", "/sections/0/stories/1/title/en"])
        self.assertEqual(len(data["independent_source_checks"]), 1)

    def test_ambiguous_issue_or_missing_evidence_uses_full_context(self):
        for issue in ("Structural problem", {"paths": []}, {"paths": ["$.draft.sections[1]"]},
                      {"paths": ["$.draft.concept.title.en", "$.draft.concept.technical_depth.en[9]"]},
                      {"paths": ["$.draft.headline.en"]}):
            self.assertIsNone(repair_context.focused_inputs(self.doc, [issue], self.inputs["evidence"], []))
        self.assertIsNone(repair_context.focused_inputs(self.doc, self.issues, [], []))

    def test_reject_edits_outside_allowlist(self):
        path = "/concept/title/de"
        valid = {"op": "replace", "path": path, "value": "Titel"}
        for edits in ([dict(valid, path="/date")], [dict(valid, op="remove")],
                      [valid, valid], [dict(valid, value=123)]):
            with self.assertRaises(ValueError):
                repair_context.validate_patch({"changes": edits}, [path])
