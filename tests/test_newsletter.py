"""Exercise curation, sourcing and the full bilingual newsletter without Codex or network."""
import copy
from contextlib import nullcontext
import unittest
from unittest.mock import patch

from jsonschema import ValidationError
from automation import curation, fetch_evidence, generate_daily, newsletter, prepare_daily_context
from automation import render_daily, validate_daily
from pipeline_fixture import URL, brief, localized


def item(name, title, source="Example"):
    return dict(url=f"https://example.org/{name}", title=title, source=source,
                tier=1, published_at="2026-12-25", summary="")


class CurationTests(unittest.TestCase):
    def test_weights_and_prior_coverage(self):
        news = item("release", "First free Docker tool for local AI models")
        scores = curation.score(news, [])
        self.assertEqual(curation.score(news, [curation.terms("Ollama opens chats")]), scores)
        self.assertEqual(scores, dict(relevance=25, novelty=30, practical=10,
                                      surprise=20, impact=15))
        _, log = curation.shortlist([news], ["Another · " + news["title"] + " · Third"], 1, 1)
        self.assertEqual(log[0]["points"]["novelty"], 0)

    def test_business_and_policy_events_contribute_to_impact(self):
        for title in ("New AI regulation adopted", "KI-Firma übernimmt Modellanbieter",
                      "AI startup announces funding round", "EU beschliesst KI-Gesetz"):
            with self.subTest(title=title):
                self.assertEqual(curation.score(item("policy", title))["impact"], 15)

    def test_evaluate_before_limiting_and_keep_variety(self):
        items = [item(str(i), f"Routine build {i}") for i in range(10)]
        items.extend([item("app", "Try this open source LLM tool"),
                      item("other", "Court bans AI recording", "Another")])
        chosen, log = curation.shortlist(items, [], 2, 6)
        self.assertEqual({x["url"] for x in chosen}, {x["url"] for x in items[-2:]})
        self.assertEqual(len(log), len(items))
        self.assertTrue(all("decision" in record for record in log))

    def test_cluster_across_languages_and_keep_versions_apart(self):
        items = [item("a", "Dutch court orders Meta to stop selling its AI smart glasses immediately"),
                 item("b", "Datenschutz geht vor: Niederlande verbieten Metas KI-Kamerabrille"),
                 item("c", "Sale of Meta smart glasses banned in Netherlands"),
                 item("d", "Local AI tool version 2.1"),
                 item("e", "Local AI tool version 2.2")]
        chosen, log = curation.shortlist(items, [], 5, 5)
        self.assertEqual(len(chosen), 3)
        self.assertEqual(sum(x["decision"] == "same event" for x in log), 2)
        self.assertEqual(sum(len(x.get("also_reported", [])) for x in chosen), 2)

    def test_reader_value_beats_maintenance_and_staffing(self):
        minor = item("releases/tag/v1.1", "Ollama v1.1", "A")
        minor["summary"] = "Fix a typo"
        security = dict(minor, url=minor["url"] + ".1", title="Ollama v1.1.1", summary="Fix data loss")
        team = item("team", "AI company appoints new CEO", "B")
        field = item("field", "How we built a coding agent for code review")
        tool = item("tool", "Self-hosted AI tool for Docker")
        chosen, log = curation.shortlist([minor, team, field, tool, security], [], 3, 3)
        self.assertEqual({i["url"] for i in chosen}, {field["url"], tool["url"], security["url"]})
        self.assertEqual([x["signal"] for x in log], ["maintenance", "announcement", "field report", "tool", ""])

    @patch.object(fetch_evidence, "MAX_PAGES", 5)
    @patch.object(fetch_evidence, "open_cache", return_value=nullcontext(None))
    def test_practical_retrieval_keeps_mandatory_and_lesson_slots(self, _):
        def candidate(key, **kw):
            return dict(url=f"https://{key}.example/article", source=key, **kw)
        items = [candidate("generic", score=99)]
        items += [candidate(key, discovery=kind, score=65)
                  for key, kind in zip("abc", ("tool", "field report", "workflow"))]
        with patch.object(fetch_evidence, "fetch_page", side_effect=lambda x: dict(x, status="ok")):
            pages = fetch_evidence.prefetch(items, [candidate("mandatory", mandatory=True)],
                                             references=[candidate("lesson")])
        self.assertEqual([p["source"] for p in pages], ["mandatory", "a", "c", "b", "lesson"])

    def test_archive_records_sources_versions_and_uses_fourteen_previous_days(self):
        draft = brief()
        story = draft["sections"][0]["stories"][0]
        story["sources"].append(dict(label="Manual", url=URL + "/manual"))
        story["title"] = localized("Ollama speichert lokale Chats", "Ollama saves local chats")
        draft["research_audit"]["claims"][0]["entities"] = ["Ollama"]
        candidate = dict(item("release", "Ollama v1.2.3"), url=URL)
        record = curation.story_record("tools", story, draft["research_audit"]["claims"], [candidate])
        self.assertEqual(record["entities"], ["Ollama"])
        self.assertEqual(record["versions"], ["v1.2.3"])
        self.assertTrue(record["summary"])
        data = {f"data/research/2026-12-{d}.json": {"selection": {"items": [record]}}
                for d in (10, 11, 25, 26)}
        with patch.object(prepare_daily_context, "load_json", side_effect=data.get):
            history = list(prepare_daily_context.recent_stories("2026-12-25"))
        self.assertEqual([r["date"] for r in history], ["2026-12-11"])
        repeated = [
            dict(item("a", "Reposted"), url=URL + "/manual/?utm_medium=email#install", published_at=None),
            item("b", story["title"]["de"]), item("c", story["title"]["en"]),
            item("d", "Ollama 1.2.3")]
        later = item("e", "Ollama v1.2.4")
        chosen, log = curation.shortlist(repeated + [later], history, 5, 5)
        self.assertEqual(log[0]["decision"], "already covered")
        self.assertEqual([r["points"]["novelty"] for r in log], [0, 0, 0, 0, 30])
        self.assertEqual(chosen[0]["url"], later["url"])
        self.assertEqual(chosen[1]["previous"]["date"], "2026-12-11")
        upgrade = dict(later, url=URL, published_at=None)
        self.assertEqual(curation.shortlist([upgrade], history, 1, 1)[0][0]["url"], URL)

    def test_legacy_audit_and_updates_to_rolling_documents(self):
        data = {"data/research/2026-12-24.json": {"claims": ["old-id", {"claim": "old fact",
                "support": [{"url": URL}]}]}}
        with patch.object(prepare_daily_context, "load_json", side_effect=data.get):
            history = list(prepare_daily_context.recent_stories("2026-12-25"))
        followup = dict(item("update", "The service now supports local AI"), url=URL)
        chosen, _ = curation.shortlist([followup], history, 5, 5)
        self.assertEqual(chosen[0]["previous"]["title"], "old fact")

    def test_discovery_extracts_originals(self):
        parser = prepare_daily_context.NewsletterLinks()
        parser.feed('<a href="https://tldr.tech/ai">Subscribe to this newsletter</a>'
                    '<a href="https://example.org/release?utm_source=roundup"><b>Try this</b> AI tool</a>')
        self.assertEqual(parser.links, [("Try this AI tool", "https://example.org/release")])
        trending = b'<article class="Box-row"><h2><a href="/acme/tool">acme/tool</a></h2><p>Local AI</p></article>'
        self.assertEqual(list(prepare_daily_context.trending_projects(trending)),
                         [("acme/tool", "https://github.com/acme/tool", "Local AI")])

    @patch.object(fetch_evidence, "MAX_PAGES", 2)
    @patch.object(fetch_evidence, "open_cache", return_value=nullcontext(None))
    def test_failed_story_uses_alternate_before_next_candidate(self, _):
        items = [item(k, k) for k in ("first", "second", "third")]
        alternate = item("alternate", "Same event elsewhere")
        items[0]["also_reported"] = [alternate]
        def fetch(candidate):
            return dict(candidate, status="ok" if candidate is alternate else "error")
        with patch.object(fetch_evidence, "fetch_page", side_effect=fetch):
            pages = fetch_evidence.prefetch(items, [], backfill=True)
        self.assertEqual([x["url"] for x in pages],
                         [items[0]["url"], items[1]["url"], alternate["url"], items[2]["url"]])

    def test_initial_prompt_bounded_without_changing_stored_text(self):
        evidence = [dict(url=f"{URL}/{i}", status="ok", text="a" * 5000) for i in range(32)]
        research = dict(lesson_references=[evidence[-1]["url"]],
                        manual_checks=[dict(url=evidence[0]["url"], mandatory=True)])
        news = generate_daily.research_excerpts(evidence, research)
        self.assertEqual(len(news), 31)
        self.assertEqual(len(news[0]["text"]), 500)
        self.assertLessEqual(sum(len(p["text"]) for p in news), 90500)
        self.assertTrue(all(p["truncated"] for p in news))
        self.assertTrue(all(len(p["text"]) == 5000 for p in evidence))


class NewsletterTests(unittest.TestCase):
    def test_twelve_items_in_eight_sections_and_global_visual_numbering(self):
        doc = brief()
        template = doc["sections"][0]["stories"][0]
        doc["sections"] = []
        for kind, count in zip(newsletter.SECTIONS, (2, 2, 2, 1, 1, 1, 1, 2)):
            stories = []
            for i in range(count):
                story = copy.deepcopy(template)
                if kind == "security":
                    story["security_type"] = ("attack", "defense")[i]
                for lang in ("de", "en"):
                    story["title"][lang] = f"{kind} {i} {lang}"
                    story["body"][lang][0] += f" {kind} {i}"
                stories.append(story)
            doc["sections"].append(dict(kind=kind, stories=stories))
        doc["visuals"][1]["target"] = "story-12"
        generate_daily.validate_draft(doc, doc["date"], {URL})
        for lang in ("de", "en"):
            output = render_daily.render(doc, lang)
            counts = validate_daily.validate_newsletter(output, lang)
            self.assertEqual([k for k, _ in counts], list(newsletter.SECTIONS))
            self.assertEqual(output.count('<h3><a href="https://'), 12)
            self.assertNotIn("news-lead", output)
            self.assertNotIn("News &amp; Releases", output)
            labels = (["Modelle &amp; Plattformen", "AI Security", "Tools &amp; Open Source",
                       "Engineering &amp; Praxis", "Forschung", "Business &amp; Politik", "Lesenswert", "Quick Links"]
                      if lang == "de" else
                      ["Models &amp; Platforms", "AI Security", "Tools &amp; Open Source",
                       "Engineering in Practice", "Research", "Business &amp; Policy", "Worth Reading", "Quick Links"])
            positions = [output.index("</span>" + label + "</h2>") for label in labels]
            self.assertEqual(positions, sorted(positions))
        doc["visuals"][1]["target"] = "story-13"
        with self.assertRaisesRegex(ValueError, "existing story"):
            generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_business_can_open_and_has_a_three_story_limit(self):
        doc = brief()
        section, quick = doc["sections"]
        section["kind"] = "business"
        generate_daily.validate_draft(doc, doc["date"], {URL})
        for lang in ("de", "en"):
            output = render_daily.render(doc, lang)
            self.assertEqual(validate_daily.validate_newsletter(output, lang), [("business", 3), ("quick", 1)])
            self.assertNotIn("news-models", output)
        section["stories"].extend(quick["stories"])
        doc["sections"].pop()
        with self.assertRaisesRegex(ValueError, "1–3 stories in business"):
            generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_old_news_is_readable_in_archived_html_only(self):
        doc = brief()
        output = render_daily.render(doc, "de").replace("news-models", "news-news").replace(
            "Modelle &amp; Plattformen", "News &amp; Releases")
        self.assertEqual(validate_daily.validate_newsletter(output, "de")[0], ("news", 3))
        doc["sections"][0]["kind"] = "news"
        with self.assertRaises(ValidationError):
            generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_optional_sections_may_start_with_tools(self):
        doc = brief()
        doc["sections"][0]["kind"] = "tools"
        generate_daily.validate_draft(doc, doc["date"], {URL})
        for kind in ("tools", "models"):
            doc["sections"][1]["kind"] = kind
            with self.assertRaisesRegex(ValueError, "once"):
                generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_old_summary_and_oversized_quick_links_are_rejected(self):
        doc = brief()
        doc["executive_summary"] = []
        with self.assertRaises(ValidationError):
            generate_daily.validate_draft(doc, doc["date"], {URL})
        del doc["executive_summary"]
        doc["sections"][1]["stories"][0]["body"]["de"] = ["Word " * 31]
        with self.assertRaisesRegex(ValueError, "at most 30"):
            generate_daily.validate_draft(doc, doc["date"], {URL})

    def activity(self):
        doc = brief()
        doc["try_today"] = {
            "title": localized("Zwei Testwerte vergleichen", "Compare two samples"),
            "requires": localized("Testdaten", "Sample data"),
            "action": localized("Öffnen Sie A & B.", "Open A & B."),
            "result": localized("B ist halb so gross wie A.", "B is half as large as A."),
            "sources": [dict(label="Manual", url=URL)],
        }
        return doc

    def test_optional_activity_rendered_once_before_lesson_outside_news_count(self):
        doc = self.activity()
        generate_daily.validate_draft(doc, doc["date"], {URL})
        for lang, label in (("de", "Heute ausprobieren"), ("en", "Try it today")):
            output = render_daily.render(doc, lang)
            self.assertIn("A &amp; B", output)
            self.assertLess(output.index('id="story-4"'), output.index(label))
            self.assertLess(output.index(label), output.index('<section class="concept">'))
            self.assertEqual(validate_daily.validate_newsletter(output, lang)[-1], ("try_today", 1))
            self.assertNotIn(label, render_daily.render(brief(), lang))
            damaged = output.replace('<p><strong>', '<p>', 1)
            with self.assertRaisesRegex(AssertionError, "try_today"):
                validate_daily.validate_newsletter(damaged, lang)
        doc["sections"][0]["stories"].pop()
        doc["research_audit"]["claims"].pop()
        generate_daily.validate_draft(doc, doc["date"], {URL})
        for lang in ("de", "en"):
            html = render_daily.render(doc, lang)
            self.assertEqual(validate_daily.validate_newsletter(html, lang),
                             [("models", 2), ("quick", 1), ("try_today", 1)])
        doc["sections"][0]["stories"].pop()
        with self.assertRaisesRegex(ValueError, "3–16"):
            generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_activity_and_sunday_forecasts_do_not_count_as_extra_stories(self):
        doc = self.activity()
        doc["date"] = "2026-12-27"
        doc["research_audit"]["prediction_scorecard"] = {
            key: 0 for key in ("confirmed", "falsified", "progress", "open", "expired")}
        for lang in ("de", "en"):
            counts = validate_daily.validate_newsletter(render_daily.render(doc, lang), lang)
            self.assertEqual(counts, [("models", 3), ("quick", 1), ("try_today", 1)])

    def test_activity_requires_documentation_and_complete_translation(self):
        doc = self.activity()
        doc["try_today"]["sources"][0]["url"] = URL + "/other"
        with self.assertRaisesRegex(ValueError, "primary claim"):
            generate_daily.validate_draft(doc, doc["date"], {URL, URL + "/other"})
        doc = self.activity()
        for claim in doc["research_audit"]["claims"]:
            claim["support"][0]["role"] = "journalism"
        with self.assertRaisesRegex(ValueError, "primary claim"):
            generate_daily.validate_draft(doc, doc["date"], {URL})
        doc = self.activity()
        del doc["try_today"]["action"]["en"]
        with self.assertRaises(ValidationError):
            generate_daily.validate_draft(doc, doc["date"], {URL})
        doc = self.activity()
        doc["try_today"]["action"]["en"] = "Long " * 81
        with self.assertRaisesRegex(ValueError, "80 words"):
            generate_daily.validate_draft(doc, doc["date"], {URL})

    def test_activity_repair_keeps_its_sources_and_paired_language(self):
        packet = generate_daily.repair_context.focused_inputs(
            self.activity(), [{"paths": ["$.draft.try_today.action.de"]}],
            [{"status": "ok", "url": URL, "text": "Manual"}], [])
        self.assertEqual(set(packet["editable_paths"]), {"/try_today/action/de", "/try_today/action/en"})
        self.assertEqual(packet["evidence"][0]["url"], URL)

    def test_short_news_title_in_each_language(self):
        for lang in ("de", "en"):
            doc = brief()
            doc["sections"][0]["stories"][0]["title"][lang] = "Word " * 17
            with self.assertRaisesRegex(ValueError, "16 words"):
                generate_daily.validate_draft(doc, doc["date"], {URL})
