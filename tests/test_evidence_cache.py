"""Offline tests for the shared article cache and bounded HTML retrieval."""
from datetime import date
from email.message import Message
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from automation import evidence_cache, fetch_evidence, prepare_daily_context


def success(item):
    return {"url": item["url"], "status": "ok", "text": "Original excerpt",
            "final_url": item["url"], "fetched_at": "2026-12-20T07:00:00+00:00"}


class EvidenceCacheTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        env = patch.dict(os.environ, BRIEF_EVIDENCE_CACHE=str(self.folder / "cache.sqlite3"))
        env.start()
        self.addCleanup(env.stop)
        self.item = {"url": "https://news.example/article", "source": "News"}
        self.other = {"url": "https://news.example/another", "source": "News"}

    @patch("automation.fetch_evidence.build_opener")
    @patch("automation.fetch_evidence.public_url", side_effect=lambda url: url)
    def test_download_limit_is_independent_of_excerpt_limit(self, public, opener):
        for size in (3_000_000, 3_000_001):
            response = io.BytesIO(b"x" * size)
            response.headers = Message()
            response.headers["Content-Type"] = "text/html"
            response.url = self.item["url"]
            opener.return_value.open.return_value = response
            result = fetch_evidence.fetch_page(self.item)
            if size == 3_000_000:
                self.assertEqual(len(result["text"]), 5000)
                self.assertTrue(result["truncated"])
            else:
                self.assertEqual(result["error"], "Source exceeds byte limit")
                self.assertNotIn("text", result)

    @patch("automation.evidence_cache.date")
    @patch("automation.fetch_evidence.fetch_page", side_effect=success)
    def test_cache_shared_across_batches_and_expires_on_next_local_date(self, fetch, calendar):
        calendar.today.return_value = date(2026, 12, 20)
        fetch_evidence.prefetch([self.item], [])
        checkpoint = Mock()
        cached = fetch_evidence.prefetch([self.item], [], checkpoint=checkpoint)
        self.assertTrue(cached[0]["cached"])
        self.assertEqual(cached[0]["fetched_at"], success(self.item)["fetched_at"])
        checkpoint.assert_called_once_with(cached)
        self.assertEqual(fetch.call_count, 1)
        calendar.today.return_value = date(2026, 12, 21)
        fetch_evidence.prefetch([self.item], [])
        self.assertEqual(fetch.call_count, 2)

    @patch("automation.evidence_cache.time.time")
    @patch("automation.fetch_evidence.fetch_page")
    def test_forbidden_url_pause_and_domain_warning_expire(self, fetch, clock):
        clock.return_value = 100000
        fetch.side_effect = lambda item: dict(item, status="error", error="HTTP 403")
        fetch_evidence.prefetch([self.item], [])
        self.assertTrue(fetch_evidence.prefetch([self.item], [])[0]["cooldown"])
        self.assertEqual(evidence_cache.retrieval_warnings(), {})
        fetch_evidence.prefetch([self.other], [])
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(evidence_cache.retrieval_warnings(), {"news.example": 2})
        clock.return_value += evidence_cache.COOLDOWN + 1
        fetch_evidence.prefetch([self.item], [])
        self.assertEqual(fetch.call_count, 3)
        clock.return_value += evidence_cache.FAILURE_WINDOW + 1
        self.assertEqual(evidence_cache.retrieval_warnings(), {})

    @patch("automation.fetch_evidence.fetch_page")
    def test_rate_limit_pauses_host_but_preserves_cached_success(self, fetch):
        fetch.side_effect = [success(self.item), dict(self.other, status="error", error="HTTP 429")]
        fetch_evidence.prefetch([self.item], [])
        fetch_evidence.prefetch([self.other], [])
        result = fetch_evidence.prefetch([self.item, {"url": "https://news.example/third"}], [])
        self.assertTrue(result[0]["cached"])
        self.assertEqual(result[1]["status"], "error")
        self.assertTrue(result[1]["cooldown"])
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(evidence_cache.retrieval_warnings(), {"news.example": 1})

    @patch("automation.fetch_evidence.MAX_PAGES", 3)
    @patch("automation.fetch_evidence.fetch_page", side_effect=success)
    def test_mandatory_checks_and_accessible_primary_sources_take_priority(self, fetch):
        with evidence_cache.open_cache() as cache:
            cache.record(dict(self.item, status="error", error="HTTP 403"))
        manual = {"url": "https://mandatory.example", "mandatory": True}
        primary = {"url": "https://original.example", "role": "primary"}
        pages = fetch_evidence.prefetch([dict(self.item, role="primary"), self.other, primary], [manual])
        self.assertEqual([p["url"] for p in pages], [manual["url"], primary["url"], self.other["url"]])

    @patch("automation.fetch_evidence.MAX_PAGES", 1)
    @patch("automation.fetch_evidence.fetch_page", side_effect=success)
    def test_repeated_failure_deprioritizes_host_until_recovery(self, fetch):
        with evidence_cache.open_cache() as cache:
            for item in (self.item, self.other):
                cache.record(dict(item, status="error", error="TimeoutError"))
        alternative = {"url": "https://original.example", "role": "primary"}
        pages = fetch_evidence.prefetch([dict(self.item, role="primary"), alternative], [])
        self.assertEqual(pages[0]["url"], alternative["url"])
        fetch_evidence.prefetch([self.item], [])
        self.assertEqual(evidence_cache.retrieval_warnings(), {})
        self.assertEqual(fetch.call_count, 2)

    @patch("automation.prepare_daily_context.source_catalog", return_value=[])
    def test_research_packet_contains_recent_host_failures(self, _):
        with evidence_cache.open_cache() as cache:
            cache.record(dict(self.item, status="error", error="HTTP 429"))
        prepare_daily_context.build("2026-12-21", self.folder)
        research = json.loads((self.folder / "research-input.json").read_text())
        self.assertEqual(research["recent_fetch_problems"], {"news.example": 1})
