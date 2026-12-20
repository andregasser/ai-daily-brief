import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from automation import generate_daily
from pipeline_fixture import brief, URL


class ResearchRevisionTests(unittest.TestCase):
    def setUp(self):
        self.missing = "https://example.org/blocked"
        self.stories = [
            {"id": str(i), "category": "Models", "title": f"Story {i}",
             "facts": [{"claim": "Supported", "sources": [{"url": URL}]}],
             "sources": []} for i in range(4)]
        self.replacement = copy.deepcopy(self.stories[1])
        self.stories[1]["facts"][0]["sources"].append({"url": self.missing})
        self.dossier = {"publish": True, "stories": self.stories, "coverage_gaps": ["Existing"]}
        self.inputs = {"run_date": "2026-09-30", "window_start": "2026-09-29",
                       "unavailable_urls": [self.missing],
                       "evidence": [{"url": "https://example.org/redirect", "final_url": URL,
                                     "status": "ok", "text": "Supported"},
                                    {"url": "https://example.org/unrelated", "status": "ok", "text": "Other"}]}
        self.response = {"publish": True, "stories": [self.replacement], "coverage_gaps": ["Blocked"]}
        self.client = Mock()
        self.client.call.return_value = self.response

    @patch("automation.generate_daily.prefetch")
    def test_only_affected_story_and_redirected_evidence_reach_revision(self, fetch):
        fetch.return_value = [{"url": self.missing, "status": "error", "error": "HTTP 403"}]
        self.client.call.side_effect = [self.dossier, self.response, brief(),
                                        {"approved": True, "issues": [], "checks": ["Evidence"]}]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, data in [("research-input", {"run_date": self.inputs["run_date"], "coverage": {}}),
                               ("editorial-context", {"run_date": self.inputs["run_date"]}),
                               ("evidence", self.inputs["evidence"])]:
                (root / f"{name}.json").write_text(json.dumps(data))
            generate_daily.generate(self.inputs["run_date"], root, self.client)
        calls = self.client.call.call_args_list
        self.assertEqual([c.args[0] for c in calls], ["research", "research_revision", "draft", "review"])
        research, revision, draft, review = calls
        self.assertTrue(research.kwargs["search"])
        self.assertIn("at most ONE web tool call", research.args[1])
        self.assertNotIn("at most THREE", research.args[1])
        self.assertFalse(revision.kwargs["search"])
        self.assertFalse(draft.kwargs.get("search", False))
        self.assertTrue(review.kwargs["search"])
        self.assertIn("at most ONE web tool call", review.args[1])
        self.assertIn("Skip web search if the supplied evidence suffices", review.args[1])
        self.assertNotIn("at most THREE", review.args[1])
        packet = calls[1].args[2]
        self.assertNotIn("previous_dossier", packet)
        self.assertNotIn("context", packet)
        self.assertEqual(packet["stories"], [self.stories[1]])
        self.assertEqual(packet["evidence"], self.inputs["evidence"][:1])
        for call in calls[2:]:
            revised = call.args[2]["dossier"]
            self.assertEqual(revised["stories"], [self.stories[0], self.replacement, *self.stories[2:]])
            self.assertEqual(revised["coverage_gaps"], ["Existing", "Blocked"])

    def test_ambiguous_or_unsubstantiated_cases_defer_without_call(self):
        self.dossier["concept"] = {"sources": [{"url": self.missing}]}
        self.assertIsNone(generate_daily.revise_stories(self.client, self.dossier, self.inputs))
        del self.dossier["concept"]
        self.stories[1]["facts"][0]["sources"].pop(0)
        self.assertIsNone(generate_daily.revise_stories(self.client, self.dossier, self.inputs))
        self.stories[0]["sources"] = self.stories[2]["sources"] = [{"url": self.missing}]
        self.assertIsNone(generate_daily.revise_stories(self.client, self.dossier, self.inputs))
        self.client.call.assert_not_called()

    def test_reject_unauthorized_edits_or_unsupported_facts(self):
        for edit in ({"id": "0"}, {"category": "Other"}, {"facts": []},
                     {"facts": [{"claim": "Guess", "sources": []}]},
                     {"sources": [{"url": self.missing}]},
                     {"sources": [{"url": "https://example.org/unrelated"}]}):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                self.response["stories"] = [{**self.replacement, **edit}]
                generate_daily.revise_stories(self.client, self.dossier, self.inputs)

    def test_replacements_match_ids_even_in_reverse_order(self):
        other = copy.deepcopy(self.stories[3])
        self.stories[3]["sources"].append({"url": self.missing})
        self.response["stories"].insert(0, other)
        revised = generate_daily.revise_stories(self.client, self.dossier, self.inputs)
        self.assertEqual([s["id"] for s in revised["stories"]], ["0", "1", "2", "3"])
        self.response["stories"] = [other, other]
        with self.assertRaises(ValueError):
            generate_daily.revise_stories(self.client, self.dossier, self.inputs)
