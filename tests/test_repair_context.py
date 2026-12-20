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

    def test_separate_summary_title_uses_grounded_body_of_same_entry(self):
        body = {"paths": ["$.draft.executive_summary[0].body.de",
                          "$.draft.sections[0].stories[0].body.en[1]",
                          "$.draft.research_audit.claims[1].claim"]}
        title = {"paths": ["$.draft.executive_summary[0].title.de"]}
        for issues in ([body, title], [title, body]):
            data = repair_context.focused_inputs(self.doc, issues, self.inputs["evidence"], [])
            self.assertEqual(len(data["editable_paths"]), 7)
            self.assertIn("/executive_summary/0/title/en", data["editable_paths"])
            self.assertEqual([page["url"] for page in data["evidence"]], [URL])
        unrelated = {"paths": ["$.draft.executive_summary[1].title.de"]}
        self.assertIsNone(repair_context.focused_inputs(self.doc, [body, unrelated], self.inputs["evidence"], []))

    def test_forecast_criteria_use_complete_prediction_but_limit_edits(self):
        self.doc["predictions"][1]["confirmation_criteria"].append("A newer tariff exists")
        issues = [{"paths": ["$.draft.predictions[1].confirmation_criteria[0]",
                             "$.draft.predictions[1].confirmation_criteria[1]",
                             "$.draft.predictions[1].falsification_criteria[0]"]}]
        data = repair_context.focused_inputs(self.doc, issues, self.inputs["evidence"], [])
        self.assertEqual(data["draft_blocks"]["/predictions/1"], self.doc["predictions"][1])
        self.assertEqual(data["draft_blocks"]["/what_next"], self.doc["what_next"])
        self.assertEqual(data["evidence"], [])
        self.assertEqual(len(data["editable_paths"]), 3)
        self.assertNotIn("/predictions/1/prediction", data["editable_paths"])
        self.assertNotIn("/predictions/1/review_after", data["editable_paths"])
        self.assertIsNone(repair_context.focused_inputs(
            self.doc, [{"paths": ["$.draft.predictions[1].prediction"]}], [], []))

    def test_grounded_forecast_and_outlook_allow_only_flagged_text_and_translation(self):
        issue = {"paths": ["$.draft.what_next.de[0]", "$.draft.predictions[0].prediction",
                           "$.draft.sections[0].stories[0].body.de[0]"]}
        data = repair_context.focused_inputs(self.doc, [issue], self.inputs["evidence"], [])
        self.assertEqual(set(data["editable_paths"]), {
            "/what_next/de/0", "/what_next/en/0", "/predictions/0/prediction",
            "/sections/0/stories/0/body/de/0", "/sections/0/stories/0/body/en/0"})

    def test_two_forecast_conflicts_share_one_targeted_call_without_sources(self):
        # Mobile rollout and follow-up study from the December 20 preview.
        for field in ("confirmation_criteria", "falsification_criteria"):
            self.doc["predictions"][1][field].append("Only the first announcement counts")
        issues = [
            {"forecast_logic_only": True, "issue": "Announcement versus access",
             "correction": "Use the first statement of actual access", "paths": [
                 "$.draft.what_next.de[1]", "$.draft.what_next.en[1]", "$.draft.predictions[1].prediction",
                 "$.draft.predictions[1].confirmation_criteria[0]", "$.draft.predictions[1].confirmation_criteria[1]",
                 "$.draft.predictions[1].falsification_criteria[0]", "$.draft.predictions[1].falsification_criteria[1]"]},
            {"forecast_logic_only": True, "issue": "Any study versus first comprehension study",
             "correction": "Restrict both criteria to the first comprehension study", "paths": [
                 "$.draft.what_next.de[2]", "$.draft.what_next.en[2]",
                 "$.draft.predictions[2].confirmation_criteria[0]", "$.draft.predictions[2].falsification_criteria[0]"]},
        ]
        generate_daily.Draft202012Validator(generate_daily.REVIEW_ISSUES).validate(issues)
        client = Mock()
        paths = [repair_context.pointer(p) for issue in issues for p in issue["paths"]]
        client.call.return_value = {"changes": [
            {"op": "replace", "path": p, "value": "Aligned forecast text"} for p in paths]}
        fixed = generate_daily.repair_draft(client, "Full draft", self.inputs, self.doc, issues)
        client.call.assert_called_once()
        packet = client.call.call_args.args[2]
        self.assertEqual(packet["editable_paths"], sorted(paths))
        self.assertEqual(set(packet["draft_blocks"]), {"/predictions/1", "/predictions/2", "/what_next"})
        self.assertEqual(packet["evidence"], [])
        self.assertEqual(packet["independent_source_checks"], [])
        self.assertNotIn("draft", packet)
        self.assertEqual(fixed["predictions"][2]["prediction"], self.doc["predictions"][2]["prediction"])

    def test_logic_flag_cannot_bypass_missing_evidence_or_ambiguous_paths(self):
        criterion = "/predictions/1/confirmation_criteria/0"
        outlook = "/what_next/de/1"
        for paths in ([outlook], [outlook, "/predictions/1/prediction"],
                      [criterion, "/what_next/en/0"], [criterion, "/predictions/2/prediction"],
                      [criterion, "/headline/de"], [criterion, "/predictions/1/review_after"]):
            with self.subTest(paths=paths):
                issue = {"forecast_logic_only": True, "paths": paths}
                self.assertIsNone(repair_context.focused_inputs(self.doc, [issue], [], []))
        logic = {"forecast_logic_only": True, "paths": [criterion, outlook]}
        data = repair_context.focused_inputs(self.doc, [logic], [], [])
        self.assertEqual(set(data["editable_paths"]), {criterion, outlook, "/what_next/en/1"})
        for factual in ({"paths": [criterion, outlook]}, {"forecast_logic_only": False, "paths": [criterion]},
                        {"forecast_logic_only": False, "paths": ["/predictions/2/prediction"]}):
            self.assertIsNone(repair_context.focused_inputs(self.doc, [logic, factual], [], []))
        for language in ("de", "en"):
            self.doc["what_next"][language].pop()
        self.assertIsNone(repair_context.focused_inputs(self.doc, [logic], [], []))

    def test_counterevidence_requires_unique_research_story(self):
        self.doc["research_audit"]["counterevidence"] = [{"story_id": "abc", "assessment": "Gap"}]
        issue = {"paths": ["$.draft.research_audit.counterevidence[0].assessment"]}
        story = {"id": "abc", "sources": [{"url": URL}]}
        for stories in ([], [story, story], [dict(story, id="other")], [{"id": "abc"}]):
            self.assertIsNone(repair_context.focused_inputs(
                self.doc, [issue], self.inputs["evidence"], [], {"stories": stories}))

    def test_builder_action_uses_story_id_and_limits_edits_to_flagged_action(self):
        self.doc["research_audit"]["builder_actions"] = [
            {"story_id": key, "action": "Check availability"} for key in ("b", "c", "a")]
        self.inputs["dossier"]["stories"] = [
            {"id": "a", "facts": [{"sources": [{"url": URL}]}]},
            {"id": "b", "sources": [{"url": "https://other.org"}]},
            {"id": "c", "sources": [{"url": "https://other.org"}]}]
        issues = [{"paths": ["$.draft.research_audit.builder_actions[2].action"]}]
        path = "/research_audit/builder_actions/2/action"
        client = Mock()
        client.call.return_value = {"changes": [
            {"op": "replace", "path": path, "value": "Check regional eligibility"}]}
        fixed = generate_daily.repair_draft(client, "Full draft", self.inputs, self.doc, issues)
        client.call.assert_called_once()
        packet = client.call.call_args.args[2]
        self.assertEqual(packet["editable_paths"], [path])
        self.assertEqual(packet["evidence"], self.inputs["evidence"][:1])
        self.assertNotIn("Unrelated", json.dumps(packet))
        self.assertEqual(fixed["research_audit"]["builder_actions"][2],
                         {"story_id": "a", "action": "Check regional eligibility"})

    def test_builder_action_fails_closed_without_unique_retrieved_evidence(self):
        self.doc["research_audit"]["builder_actions"] = [{"story_id": "a", "action": "Check"}]
        issue = {"paths": ["/research_audit/builder_actions/0/action"]}
        story = {"id": "a", "sources": [{"url": URL}]}
        for stories in ([], [story, story], [{"id": "a"}],
                        [{"id": "a", "sources": [{"url": "https://missing.org"}]}]):
            self.assertIsNone(repair_context.focused_inputs(
                self.doc, [issue], self.inputs["evidence"], [], {"stories": stories}))
        for path in ("builder_actions[0].story_id", "builder_actions[1].action",
                     "coverage_gaps[0]", "retrieval[0].status"):
            self.assertIsNone(repair_context.focused_inputs(
                self.doc, [{"paths": ["$.draft.research_audit." + path]}],
                self.inputs["evidence"], [], {"stories": [story]}))

    def test_reject_edits_outside_allowlist(self):
        path = "/concept/title/de"
        valid = {"op": "replace", "path": path, "value": "Titel"}
        for edits in ([dict(valid, path="/date")], [dict(valid, op="remove")],
                      [valid, valid], [dict(valid, value=123)]):
            with self.assertRaises(ValueError):
                repair_context.validate_patch({"changes": edits}, [path])
