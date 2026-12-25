#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from automation import prepare_daily_context as prepare  # noqa: E402
from automation import render_daily as renderer, validate_daily  # noqa: E402
from pipeline_fixture import brief  # noqa: E402


class DailyPipelineTests(unittest.TestCase):
    def test_source_catalog_is_broad_and_has_feeds(self) -> None:
        sources = prepare.source_catalog()
        self.assertGreaterEqual(len(sources), 60)
        self.assertGreaterEqual(sum(bool(source.get("feed")) for source in sources), 40)
        self.assertEqual(len({source["name"] for source in sources}), len(sources))

    def test_editorial_context_is_bounded(self) -> None:
        context = prepare.compact_context("2026-09-29")
        encoded = json.dumps(context, ensure_ascii=False)
        self.assertLess(len(encoded), 90_000)
        self.assertLessEqual(len(context["recent_archive"]), 3)
        self.assertLessEqual(len(context["recent_or_contested_claims"]), 24)

    def test_renderer_produces_bilingual_editorial_contract(self) -> None:
        doc = brief()
        renderer.validate_brief(doc, doc["date"])
        for lang, labels in (("de", ["In 60 Sekunden", "Die Geschichte des Tages", "Weitere Nachrichten",
                                    "Kurz gemeldet", "Konzept des Tages", "Was wir beobachten"]),
                             ("en", ["In 60 Seconds", "Story of the day", "More news",
                                    "In brief", "Concept of the Day", "What we’re watching"])):
            output = renderer.render(doc, lang)
            validate_daily.validate_digest(output, lang)
            positions = [output.index(label) for label in labels]
            self.assertEqual(positions, sorted(positions))
            self.assertTrue(output.startswith('<section class="executive"'))
            self.assertEqual(output.count('<article class="story">'), 4)
            self.assertGreaterEqual(output.count('href="https://'), 5)
            self.assertNotIn("confirmation_criteria", output)
            for index in range(1, 4):
                self.assertIn(f'href="#story-{index}"', output)
                self.assertEqual(output.count(f'id="story-{index}"'), 1)

    def test_digest_rejects_broken_navigation_and_unsourced_stories(self):
        output = renderer.render(brief(), "de")
        for before, after in [
            ('href="#story-2"', 'href="#story-3"'),
            ('id="story-3"', 'id="story-2"'),
            ('class="sources"', 'class="empty"'),
            ('<section class="concept">', '<section>'),
        ]:
            with self.subTest(before=before), self.assertRaises(AssertionError):
                validate_daily.validate_digest(output.replace(before, after, 1), "de")


if __name__ == "__main__":
    unittest.main()
