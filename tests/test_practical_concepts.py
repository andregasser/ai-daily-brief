import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from jsonschema import ValidationError

from automation import concept_plan, generate_daily, render_daily, render_visuals
from pipeline_fixture import URL, brief


ROOT = Path(__file__).resolve().parents[1]


class PracticalConceptTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for folder in ("config", "data"):
            (self.root / folder).mkdir()
        self.groups = json.loads((ROOT / "config/concept_catalog.json").read_text())
        self.save("config/concept_catalog", self.groups)
        self.save("data/concepts", {"concepts": []})

    def save(self, name, value):
        (self.root / (name + ".json")).write_text(json.dumps(value))

    def test_catalogue_is_practical_and_rotation_exhausts_every_area_before_reuse(self):
        topics = [t for group in self.groups.values() for t in group["topics"]]
        self.assertEqual(len(self.groups), 8)
        self.assertEqual(len(set(t["id"] for t in topics)), len(topics))
        self.assertTrue(all(t["question"].endswith("?") and t["url"].startswith("https://") for t in topics))
        records = []
        for index in range(len(topics)):
            choices, _ = concept_plan.shortlist(self.root)
            choice = choices[0]
            self.assertEqual(choice["area"], list(self.groups)[index % len(self.groups)])
            records.append(dict(id=choice["id"], area=choice["area"], first_seen=f"{index:04}"))
            self.save("data/concepts", {"concepts": records})
        remaining, fallback = concept_plan.shortlist(self.root)
        self.assertEqual(remaining, [])
        self.assertNotIn("id", fallback)
        self.assertEqual(len({r["id"] for r in records}), len(topics))

    def test_history_beyond_recent_packet_and_translated_question_titles(self):
        records = [dict(id="legacy", title={"en": "What are TOKENS?"})]
        records.extend(dict(id=f"recent-{i}") for i in range(20))
        self.save("data/concepts", {"concepts": records})
        choices, _ = concept_plan.shortlist(self.root)
        self.assertEqual(choices[0]["id"], "context-window")
        concept = brief()["concept"]
        concept["title"]["de"] = "Was sind Tokens?"
        with self.assertRaisesRegex(ValueError, "already covered"):
            concept_plan.validate(concept, records, "2026-12-21")

    def test_failed_reference_selects_next_available_lesson(self):
        options, fallback = concept_plan.shortlist(self.root)
        pages = [dict(url=options[0]["url"], status="error"),
                 dict(url=options[1]["url"], status="ok", text="Useful reference")]
        self.assertEqual(concept_plan.assignment(options, fallback, pages), options[1])
        pages[1]["text"] = ""
        self.assertEqual(concept_plan.assignment(options, fallback, pages), fallback)

    def test_require_complete_explanation_and_retrieved_lesson_reference(self):
        doc = brief()
        plan = {"id": doc["concept"]["id"], "url": URL}
        generate_daily.validate_draft(doc, doc["date"], {URL}, plan)
        for key, value in (("id", "unrelated"), ("url", URL + "/other")):
            with self.assertRaises(ValueError):
                generate_daily.validate_draft(doc, doc["date"], {URL}, {**plan, key: value})
        for field in ("example", "sources", "technical_depth"):
            doc = brief()
            if field == "example":
                del doc["concept"][field]
            elif field == "sources":
                doc["concept"][field] = []
            else:
                doc["concept"][field]["de"] = []
            with self.assertRaises((ValidationError, ValueError)):
                generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_lesson_subheadings_and_continuity_links(self):
        for lang, headings in (("de", ["Worum geht es?", "Wie funktioniert das?", "Ein Beispiel aus dem Alltag", "Selbst ausprobieren"]),
                               ("en", ["What is it?", "How does it work?", "An everyday example", "Try it yourself"])):
            html = render_daily.concept_html(brief()["concept"], lang)
            positions = [html.index(f"<h3>{heading}</h3>") for heading in headings]
            self.assertEqual(positions, sorted(positions))
        history = [dict(id="prior", area="agents", first_seen="2026-12-11"),
                   dict(id="other", area="quality", first_seen="2026-12-12")]
        metadata = concept_plan.metadata(dict(id="mcp", area="agents", area_label={}), history)
        self.assertEqual(metadata["related_concepts"], ["prior"])

    def test_new_same_day_preview_has_only_one_card_for_the_fragment(self):
        doc = brief()
        self.save("data/archive", [])
        self.save("data/covers", {})
        (self.root / "data/research").mkdir()
        with patch.object(render_daily, "ROOT", self.root):
            render_daily.update_metadata(doc)
            doc["concept"]["id"] = "replacement"
            render_daily.update_metadata(doc)
        self.assertEqual([c["id"] for c in concept_plan.library(self.root)], ["replacement"])

    def test_news_and_lesson_are_independent_and_review_can_block(self):
        doc = brief()
        lesson = dict(id=doc["concept"]["id"], area="agents", name="Fixture", url=URL, area_label={})
        self.save("editorial-context", dict(run_date=doc["date"]))
        self.save("research-input", dict(run_date=doc["date"], coverage={}, lesson=lesson, lesson_references=[URL]))
        self.save("evidence", [dict(url=URL, status="ok", text="Book")])
        client = Mock()
        client.call.side_effect = [dict(publish=True, stories=[], concept={}), doc,
                                   dict(approved=True, issues=[], checks=["Synthetic"], readability=dict(clear=False))]
        with self.assertRaisesRegex(ValueError, "readability"):
            generate_daily.generate(doc["date"], self.root, client)
        research, draft, review = [call.args[2] for call in client.call.call_args_list]
        self.assertEqual(research["evidence"], [])
        self.assertEqual(draft["dossier"]["concept"]["id"], lesson["id"])
        self.assertEqual(draft["evidence"][0]["text"], "Book")
        self.assertEqual(review["dossier"]["concept"], draft["dossier"]["concept"])
        self.assertFalse((self.root / "daily-brief.json").exists())

    def test_readability_required_in_both_review_schemas(self):
        for schema in (generate_daily.REVIEW_SCHEMA, generate_daily.RECHECK_SCHEMA):
            self.assertIn("readability", schema["required"])
            self.assertEqual(set(schema["properties"]["readability"]["required"]),
                             {"clear", "de", "en", "concept", "visuals"})

    def test_graphic_explains_the_question_and_answer_without_colour(self):
        spec = brief()["visuals"][0]
        spec["src"] = {"en": "synthetic.svg"}
        html = render_visuals.figure(spec, "en").split("<figcaption>")[1]
        self.assertIn(spec["question"]["en"], html)
        self.assertIn(spec["takeaway"]["en"], html)
        spec["items"][1]["label"] = spec["items"][0]["label"]
        with self.assertRaisesRegex(ValueError, "distinct"):
            render_visuals.validate_readability([spec])
        visuals = json.loads((ROOT / "data/visuals/2026-09-30.json").read_text())
        decision = next(v for v in visuals if v["kind"] == "decision")
        for option in decision["outcomes"]:
            self.assertIn(option["detail"]["en"], render_visuals.description(decision, "en"))
