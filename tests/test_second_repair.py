import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from automation import generate_daily
from pipeline_fixture import brief, URL


def finding(path, issue):
    return {"paths": [path], "issue": issue, "correction": "Clarify the rule"}


def replace(path, text):
    return {"changes": [{"op": "replace", "path": path, "value": text}]}


class SecondRepairTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name)
        self.calls = {}
        self.date = "2026-09-30"
        for name, data in {"research-input": {"run_date": self.date, "coverage": {}},
                           "editorial-context": {"run_date": self.date},
                           "evidence": [{"url": URL, "status": "ok", "text": "Survey excerpt"}]}.items():
            generate_daily.write(self.output / f"{name}.json", data)

        self.first = finding("$.draft.research_audit.claims[1].claim", "Missing denominator")
        self.new = finding("$.draft.predictions[1].confirmation_criteria[0]", "Overlapping tariff outcomes")
        self.new["paths"].append("$.draft.predictions[1].falsification_criteria[0]")
        self.responses = {
            "research": {"publish": True},
            "draft": brief(),
            "review": {"approved": False, "issues": [self.first], "source_checks": []},
            "repair": replace("/research_audit/claims/1/claim", "51% of attempted questions"),
            "review_repaired": {"approved": False, "previous_issues_resolved": True, "issues": [self.new]},
            "repair_second": {"changes": [
                {"op": "replace", "path": "/predictions/1/confirmation_criteria/0",
                 "value": "Latest qualifying price by deadline <= 0.5"},
                {"op": "replace", "path": "/predictions/1/falsification_criteria/0",
                 "value": "Latest qualifying price by deadline > 0.5"}]},
            "review_final": {"approved": True, "previous_issues_resolved": True,
                             "issues": [], "checks": ["Both findings resolved"], "source_checks": []},
        }

    def call(self, stage, instructions, inputs, **kwargs):
        self.assertNotIn(stage, self.calls)
        self.calls[stage] = inputs
        if stage in ("review_repaired", "repair_second", "review_final"):
            self.assertNotIn("at most ONE web tool call", instructions)
            self.assertFalse(kwargs["search"])
        return self.responses[stage]

    @patch("automation.generate_daily.prefetch")
    def test_distinct_story_and_counterevidence_after_body_repair(self, fetch):
        help_url = "https://example.org/help"
        fetch.return_value = [{"url": help_url, "status": "ok", "text": "Shortcut minimizes"}]
        self.responses["research"]["stories"] = [
            {"id": "launch", "facts": [{"sources": [{"url": URL}]}], "counterevidence": "Unknown"}]
        self.responses["review"]["source_checks"] = [{"url": help_url, "excerpt": "Shortcut minimizes"}]
        root = "/sections/0/stories/0"
        self.first["paths"] = [root + "/body/de/0", "/what_next/de/0", "/predictions/0/prediction"]
        self.responses["repair"] = replace(root + "/body/de/0", "Neue Angaben. " * 25)
        assessment = "/research_audit/counterevidence/0/assessment"
        other = "/sections/0/stories/1"
        self.new["paths"] = [other + "/body/de/0", assessment]
        self.responses["repair_second"] = replace(assessment, "Conflicting shortcut instructions")
        generate_daily.generate(self.date, self.output, self)
        self.assertIn(help_url, self.calls["repair"]["allowed_citation_urls"])
        packet = self.calls["repair_second"]
        self.assertEqual(set(packet["editable_paths"]), {
            other + "/body/de/0", other + "/body/en/0", assessment})
        self.assertEqual({page["url"] for page in packet["evidence"]}, {URL, help_url})
        self.assertEqual(self.calls["review_final"]["draft"]["research_audit"]["counterevidence"][0],
                         {"story_id": "launch", "assessment": "Conflicting shortcut instructions"})

    def test_new_builder_action_issue_gets_scoped_second_round_and_final_review(self):
        self.responses["research"]["stories"] = [
            {"id": "launch", "sources": [{"url": URL}], "builder_action": "Deploy now"}]
        path = "/research_audit/builder_actions/0/action"
        self.new["paths"] = [path]
        self.responses["repair_second"] = replace(path, "Verify eligibility first")
        generate_daily.generate(self.date, self.output, self)
        self.assertEqual(self.calls["repair_second"]["editable_paths"], [path])
        self.assertEqual(self.calls["review_final"]["draft"]["research_audit"]["builder_actions"],
                         [{"story_id": "launch", "action": "Verify eligibility first"}])

    def test_second_round_can_align_outlook_with_existing_criteria(self):
        self.new["forecast_logic_only"] = True
        self.new["paths"].append("$.draft.what_next.de[1]")
        for language in ("de", "en"):
            self.responses["repair_second"]["changes"].append({
                "op": "replace", "path": f"/what_next/{language}/1", "value": "Latest qualifying price"})
        generate_daily.generate(self.date, self.output, self)
        packet = self.calls["repair_second"]
        self.assertEqual(packet["evidence"], [])
        self.assertNotIn("/predictions/1/prediction", packet["editable_paths"])
        self.assertEqual(self.calls["review_final"]["draft"]["what_next"]["en"][1], "Latest qualifying price")

    def test_new_forecast_issue_gets_one_targeted_round_then_full_review(self):
        generate_daily.generate(self.date, self.output, self)
        self.assertEqual(list(self.calls), list(self.responses))
        repair = self.calls["repair_second"]
        self.assertNotIn("draft", repair)
        self.assertNotIn("dossier", repair)
        self.assertEqual(set(repair["draft_blocks"]), {"/predictions/1", "/what_next"})
        self.assertEqual(repair["evidence"], [])
        final = self.calls["review_final"]
        self.assertEqual(final["previous_issues"], [self.first, self.new])
        self.assertEqual(final["draft"]["research_audit"]["claims"][1]["claim"], "51% of attempted questions")
        self.assertIn("<= 0.5", final["draft"]["predictions"][1]["confirmation_criteria"][0])
        published = json.loads((self.output / "daily-brief.json").read_text())
        self.assertEqual(published["research_audit"]["red_team_report"], self.responses["review_final"])

    def test_no_second_attempt_for_repeated_unresolved_or_unscoped_issues(self):
        for resolved, issues in [(False, [self.new]), (True, [self.new, self.first]),
                                 (True, ["unclear"]), (True, []),
                                 (True, [finding("$.draft.date", "Change the date")])]:
            with self.subTest(issues=issues):
                self.calls.clear()
                self.responses["review_repaired"].update(previous_issues_resolved=resolved, issues=issues)
                with self.assertRaisesRegex(ValueError, "no safe targeted"):
                    generate_daily.generate(self.date, self.output, self)
                self.assertNotIn("repair_second", self.calls)
                self.assertFalse((self.output / "daily-brief.json").exists())

    def test_new_path_in_already_modified_block_is_protected(self):
        self.responses["review_repaired"]["issues"] = [
            finding("$.draft.predictions[1].falsification_criteria[0]", "Ambiguous cutoff")]
        self.responses["review"]["issues"] = [
            finding("$.draft.predictions[1].confirmation_criteria[0]", "Ambiguous threshold")]
        self.responses["repair"] = replace("/predictions/1/confirmation_criteria/0", "Updated threshold")
        with self.assertRaisesRegex(ValueError, "no safe targeted"):
            generate_daily.generate(self.date, self.output, self)
        self.assertNotIn("repair_second", self.calls)

    def test_out_of_scope_patch_cannot_reach_final_review(self):
        self.responses["repair_second"] = replace("/headline/en", "Unexpected change")
        with self.assertRaisesRegex(ValueError, "allowed text replacement"):
            generate_daily.generate(self.date, self.output, self)
        self.assertNotIn("review_final", self.calls)
        self.assertFalse((self.output / "daily-brief.json").exists())

    def test_failed_final_check_stops_without_a_third_round(self):
        self.responses["review_final"].update(approved=False, issues=[self.new])
        with self.assertRaisesRegex(ValueError, "Material review issues"):
            generate_daily.generate(self.date, self.output, self)
        self.assertEqual(list(self.calls), list(self.responses))
        self.assertFalse((self.output / "daily-brief.json").exists())
