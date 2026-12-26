# AI Daily Brief

Bilingual daily AI intelligence for builders — evidence-first, no hype.

The project is not only a news digest. It maintains a small structured intelligence system around daily AI developments: source roles and source quality, research watches, claim-level evidence, story memory, predictions, emerging signals, builder experiments, trend momentum, concepts and reproducible research audits.

## Daily output

Each research run produces one canonical research set and two editorially equivalent editions:

- `briefings/YYYY-MM-DD-de.html`
- `briefings/YYYY-MM-DD-en.html`

`data/latest.json` points the homepage to the current DE/EN versions. `data/archive.json` contains previous editions.

## Intelligence architecture

Core configuration:

- `config/EDITORIAL_POLICY.md` — canonical editorial/research policy
- `config/sources.yaml` — source catalog and mandatory coverage floor
- `config/source_roles.yaml` — multi-role source classification
- `config/research_watches.yaml` — persistent thematic research watches
- `config/intelligence.yaml` — advanced intelligence features and quality gates
- `config/evals.yaml` — small reproducible house-eval policy

Persistent intelligence state:

- `data/entities.json` — recurring entities and aliases
- `data/claims.json` — claim/evidence graph
- `data/storylines.json` — persistent storylines and emerging signals
- `data/theses.json` — falsifiable six-month theses
- `data/predictions.json` — What-comes-next prediction scorecard
- `data/builder_radar.json` — builder experiments and follow-up lifecycle
- `data/trends.json` — internal trend heatmap
- `data/concepts.json` — Concept-of-the-Day knowledge base
- `data/evals.json` — house-eval results
- `data/source_metrics.json` — measured source contribution and quality
- `data/research/YYYY-MM-DD.json` — per-edition research audit

## Editorial intelligence passes

Every run can combine several explicit passes:

1. **Emerging Signals** — detect independent developments converging on a structural trend.
2. **Contrarian Evidence** — actively look for credible evidence that weakens dominant narratives or vendor claims.
3. **Builder Radar** — identify concrete, testable tools/techniques worth trying and follow them over time.
4. **Claim/Evidence Graph** — score material claims individually rather than granting one evidence label to an entire story.
5. **Prediction Scorecard** — preserve and evaluate prior predictions instead of remembering only successes.
6. **Red-Team Pass** — adversarially challenge the draft before publication.
7. **House Evals** — run small reproducible tests when they materially improve a model/tool decision.
8. **Trend Heatmap** — track momentum from independent events rather than article volume.
9. **Concept Knowledge Base** — turn Concepts of the Day into a reusable AI-engineering library.
10. **Weekly Intelligence Review** — on Sundays, synthesize what changed our assessment rather than summarizing seven daily editions.

## Editorial standards

Daily editions open with the first relevant section below the date and reading time.
Each development appears once, with its title linked to the best verified source.
Choose the section by the main consequence for the reader. All eight are optional.

| German | English | What belongs here |
| --- | --- | --- |
| Modelle & Plattformen | Models & Platforms | Models, platform features, API changes, access and prices |
| AI Security | AI Security | Vulnerabilities, attacks, leaks, security research and mitigations |
| Tools & Open Source | Tools & Open Source | Apps, developer tools and self-hosted projects |
| Engineering & Praxis | Engineering in Practice | Deployment experience, architecture, workflows and automation |
| Forschung | Research | Study results explained through practical examples |
| Business & Politik | Business & Policy | Deals, investments, company strategy and regulation |
| Lesenswert | Worth Reading | Perspectives from interviews, essays and reports |
| Quick Links | Quick Links | Standalone resources that need only a short explanation |

Select 3–16 verified events by reader value. Three strong stories are enough on
a quiet day. Fewer than three keep the previous edition online. Lead with a consequence that
changes a familiar task or a result worth sharing. Use a title of at most
16 words and one paragraph, usually 35–65 words, at most 90. Quick links
have up to 30 words. Keep concrete examples, attribution and limitations together.

**Artificial Analysis** feeds Models & Platforms through its public
[changelog](https://artificialanalysis.ai/changelog). The daily run checks new
articles and model evaluations and looks for recent model pages matching
other headlines. It prioritises up to two candidates and two page requests
within the existing limits. No extra API key or model call is required.
A story can use a verified comparison when it helps readers weigh quality,
price or speed. Link the underlying measurement directly. Skip routine rankings.

**AI Security** appears after Models & Platforms, or first if that section is
absent. It contains up to four verified developments. Each item identifies
a vulnerability, observed attack, data leak, mitigation or lab finding and
explains who is affected and what they can do. Both languages use the same
classification and advisory identifiers. Omit any quiet section entirely.

An optional “Try it today” exercise follows the news when primary documentation
supports a specific check. It covers access, one reversible step and an observable
result in up to 80 words. Each edition also teaches a standalone practical
concept in 120–180 words. Sourced forecast updates and an optional outlook
follow the lesson.

The [editorial policy](config/EDITORIAL_POLICY.md#5-editorial-format) explains
selection, length targets, readability review and the bilingual contract.
The [writer instructions](.github/codex/prompts/publish-daily-brief.md)
and [schema](config/daily_brief.schema.json) implement the same reading order.

The 18,000-character context prioritizes the newest claims and concepts.
It rotates unresolved forecasts due within 14 days or earlier, keeping their
original criteria intact. The audit counts omissions before all limits.
A change to a forecast requires a due review date, retrieved sources, review
excerpts, bilingual explanation and approval. The renderer recomputes totals
from the ledger. Material changes appear under “How our forecasts held up”
with sources. Sunday editions include totals even without changes.

### Everyday AI and IT

Write for people who build software, run IT systems or use AI at work.
Explain technical terms where they first matter. Each independent review
records readability observations for German, English, the lesson and the
visuals. Material comprehension problems must be corrected before publication.

The [lesson catalogue](config/concept_catalog.json) starts with eight areas
and 48 practical questions. Add a topic to an area's ordered list with a
unique lowercase slug, name, everyday question, optional aliases and a
retrievable reference URL. The planner rotates areas and checks the complete
library for earlier IDs and titles. Up to two of the initial 36 page slots
supply lesson references, preserving mandatory and independent news checks.
Only the selected reference goes to the writer as lesson evidence. If both
references fail or the catalogue runs out, research must supply a new,
sourced, everyday topic in the least recently covered area.

Each lesson explains a familiar problem, how it works, an example and a
check the reader can try. The library lets readers search the archive, filter
new lessons by area and follow earlier lessons. Older editions retain their
original text. The detailed rules live in the [editorial policy](config/EDITORIAL_POLICY.md).

## Publishing contract

For each new edition:

1. Load current policy, source roles, watches and intelligence state.
2. Research and prioritize developments once.
3. Build claim-level evidence and run continuity/intelligence checks.
4. Generate German and English versions from the same factual/editorial basis.
5. Run the adversarial red-team/quality gates.
6. Store the research audit and update intelligence state.
7. Create both dated briefing files under `briefings/`.
8. Update `data/latest.json` and `data/archive.json`.
9. Include edition-specific cover metadata in `data/covers.json` and its original assets in `assets/illustrations/`; the publishing runner stages both with the content. From the 2026-09-25 edition onward, follow the approved illustrated presentation in `config/EDITORIAL_POLICY.md`.
10. On Sundays, additionally publish the Weekly Intelligence Review under `weekly/`.

The site intentionally separates presentation from generated briefing content so the publisher can evolve the intelligence system without coupling the homepage to the research pipeline.

## Automated publishing

For a dedicated Ubuntu host, see the [Docker Compose and systemd setup](deploy/README.md).

Editorial work runs locally using [Codex CLI with ChatGPT sign-in](https://learn.chatgpt.com/docs/auth). GitHub receives generated files only. There is no API-key fallback. Codex usage counts against the account's plan limits. Keep the login on a trusted machine and never commit or upload its credentials.

### Local setup

Use Bash, flock, Git, Python 3.11+ and a recent Codex CLI (flags tested with 0.179.0). From the project root, run the following commands under the account that will run the scheduler.

```bash
python3 -m venv .ai-daily/venv
source .ai-daily/venv/bin/activate
python3 -m pip install -r automation/requirements.txt
codex login  # select ChatGPT if not signed in yet
codex login status
python3 -m unittest discover -s tests
automation/local_daily.sh
```

The last command uses live feeds and Codex quota. It creates an isolated copy of the local project files, prints its path and leaves the result there for inspection. No push occurs. Keep the run referenced by `.ai-daily/latest` when cleaning up old diagnostics. An existing valid edition for the Zurich date is skipped.

Each phase runs in a fresh, read-only [codex exec](https://learn.chatgpt.com/docs/non-interactive-mode) session. The CLI selects its default OpenAI model. Only research and independent review enable live search. Research shortlists events from supplied material and skips search when excerpts suffice. It may batch material evidence gaps into one web call. Independent review checks the entire draft against supplied excerpts first. It skips search when those suffice and may batch unresolved material gaps or conflicts into one separate web call. Unsupported material claims still block approval. Both rechecks run with search disabled. These limits are prompt guidance. Check the actual counts in each stage’s `web_searches` metric. Python retrieves newly cited pages and rejects unavailable evidence. A schema repair or an editorial repair uses the first repair slot. The editorial budget is 30 minutes. Missing ChatGPT authentication, CLI errors, malformed output and failed checks stop publication.

The daily runner shares a SQLite cache across preparation, research and review. Article downloads are limited to 3,000,000 bytes and excerpts to 5,000 characters. Successful excerpts are reused by URL until local midnight. RSS feeds are fetched afresh. After a 403 the URL pauses for 30 minutes. A 429 pauses new requests to the host for 30 minutes. Two failures or one rate limit within six hours flag a host for lower retrieval priority and alert the research and review prompts. Successful retrieval clears earlier failures for that URL. Mandatory checks keep priority. Up to a quarter of remaining feed slots (maximum three) prioritize independent journalism and counterevidence from distinct accessible hosts. Up to six of the 100 local candidates and four distinct hosts within the 36 initial page requests are prioritised for AI security, counting security reporting already selected. Unused capacity returns to other topics. Up to six further slots prioritise tools, coding agents, local models, experiments, workflows and transferable field reports. Remaining slots follow score and availability with a small preference for source variety. Long pages retain their opening and up to two passages about methods, limitations, results or security fixes and exposure. Artificial Analysis excerpts can retain up to three passages on methodology, cost and speed. A […] marks gaps within the same 5,000-character limit.

When unavailable citations affect only one or two stories and each retains retrieved evidence, `research_revision` receives those stories and their remaining excerpts. Python accepts only replacements with the same IDs, categories and fields, sourced facts and citations drawn from each story’s remaining URLs. It preserves the other stories and appends new coverage gaps. Broader failures, incomplete mappings or loss of a story’s sole source use the full dossier from the start. The console explains why a full revision was selected. Both paths share one offline revision attempt. An invalid response stops generation.

**Avoiding repeats.** Each daily audit records the final selection with both
translated titles, original feed titles when matched, cited URLs, entities,
detected version strings and a short excerpt. The selector consults the
previous 14 calendar days, using headlines and claim support for older
formats. It excludes older or undated matches and lowers the priority of
possible updates. Security follow-ups keep their priority so a new patch or
confirmed incident can be checked against the original report. Only matching history goes into the dossier for checking
the new development. The independent review checks that follow-ups explain
the difference. No additional Codex calls are required.

**Topic selection.** Score the titles and summaries locally for reader relevance
(25%), novelty (30%), surprise (20%), practical value (10%) and impact (15%).
A fresh publication date alone earns at most ten novelty points. A dated
event, finding or release can earn all thirty. Tutorials and narrow customer
examples without a material development or result lose priority and receive
no novelty points. Security alerts retain their protected places.
Each additional item from one publisher costs four ranking points. Up to six
can qualify. Credible supporting evidence is mandatory. Prioritise new AI
capabilities, coding agents, open tools, self-hosting, local models, security
and unexpected results over specialised internal rollouts. See the
[editorial criteria](config/EDITORIAL_POLICY.md#4-ranking-and-editorial-selection).

Python shortlists up to 100 events for page retrieval. Codex receives up to 50
candidates, including events with retrieved alternate coverage. The remaining
places go to the strongest leads for possible verification. Each research pick
must explain a concrete reason to share, try, reconsider a technical limit,
save time or money, revisit an expectation or respond to a security risk.
The independent review checks the final story against the evidence.

**Feed counts.** Python counts one result per configured feed, including
successful feeds with no new items. A failed article download or a failure
to extract further links from a newsletter leaves that feed's status intact.
Before generation and rendering, Python compares the counts and observations
with the saved feed snapshot when available. Codex receives a read-only
summary with failures. Editorial repairs cannot change these measurements.
A finding confined to the measurements goes straight to independent rechecking.
Approval is still required. The published audit retains the full observations,
which the publication validator checks against the source metrics.

**Reader feedback.** The first preparation creates `feedback.json` in the
persistent run directory (`.ai-daily` locally) from [the example](config/feedback.example.json).
Edit the persistent file to keep your preferences across disposable checkouts.
Set `BRIEF_FEEDBACK_FILE` to an absolute path to override its location.
An empty array disables examples. Invalid JSON produces a warning and leaves
the file untouched. A restored run retains its original selection inputs.

Each example has a `rating` of `more` or `less`, a `title` and a short `reason`.
The latest four entries per rating guide research and full research revisions.
Their titles and reasons (up to 160 and 200 characters respectively) are
sent to Codex and saved in the local selection report and run inputs. Keep
sensitive details out. The examples are excluded from the public audit and
do not grant ranking points or block an entire product or source.

Each new research pick must identify a change, finding, decision or risk,
explain what happened and justify its value. The optional hands-on exercise
needs a documented, reversible experiment with an observable result. Prefer
a public demo or free local tool. A documented free personal account is
acceptable. Omit restricted and unlinked exercises before review.

**Local selection report.** Each fresh run writes a German Markdown report and
three JSON files in its private `.ai-daily` directory. Use the run name printed
after `Edition and diagnostics`. On the Ubuntu host, substitute the actual date
and run name in this example.

```bash
RUN=/srv/data/ai-daily-brief/runs/2026-12-25/run.XXXXXXXX/.ai-daily
less "$RUN/selection.md"
```

Search for `/Verpasste Chancen` or a run-local ID such as `/F012` in `less`.
Press `n` to find the next match and `q` to quit. Runs that skip generation
because the edition already exists do not produce another report.

- `feed-items.json` saves normalized feed items before scoring, the coverage
  window, recent story index, catalog, feed outcomes and limits. It contains
  the inputs to local ranking after feed parsing and date filtering.
- `selection.json` records every candidate ID, score components, matched
  terms, rules, duplicate group, publisher penalty, raw and final ranks,
  reserved slots, retrieval and inclusion in the research packet.
- `selection-review.json` maps each submitted ID to a decision, and selected
  IDs to research stories. The writer carries each story ID through editing
  even if the headline, URL or order changes. The temporary mapping is removed
  before rendering. The file also records unlinked discoveries, rejections,
  coverage gaps, source counts and final editorial approval. During a full
  revision the preceding decisions remain in `selection-before-revision.json`.
- `selection.md` summarises the funnel, lists all shortlisted items in actual
  rank order and explains their scores. It separates editorial misses at 70+
  raw points from strong leads excluded by budget. Source statistics credit
  the feed that suggested a lead. The history counts days with approved
  leads from that feed across the preceding 14 calendar days, using the
  latest locally approved run per day, including previews. Approval alone
  does not establish publication.

The report is available after preparation and updates after research and
approval. The research response includes compact decision rows. A missing or
invalid decision triggers one short correction without web access per affected
research response. If that fails, generation stops. The additional rows use
tokens in the research stage. They stay out of the draft and review prompts.

To simulate the local ranking with the current code, run the following from
the repository root with the saved snapshot accessible. The command needs only
Python, makes no network or model calls and leaves the original files intact.
It does not simulate page retrieval or editorial judgement.

```bash
python3 automation/selection_report.py "$RUN/feed-items.json" > "$RUN/simulation.json"
jq '.[] | select(.candidate_id == "F012")' "$RUN/simulation.json"
```

The initial batch allows 36 pages including mandatory and lesson checks.
If articles fail, up to six additional slots try alternate reports on the same
event first, then other ranked candidates. New discovery sources include GitHub
Trending, product release feeds, Docker AI, Product Hunt and links extracted
from TLDR AI and The Rundown AI. A listing alone cannot establish a launch.

The first research pass excludes lesson references and limits article text
to 90,000 characters total plus 500 characters per mandatory landing page.
Full stored excerpts remain available for later checks. The writer receives excerpts referenced by the final dossier, including counterevidence, concept sources and continuity checks. Review also includes draft citations and retrieved journalism and contrarian sources identified in the feed and manual check inputs. After repairs the selection is rebuilt to include changed citations and available first-review sources. Incomplete story mappings fall back to all evidence. The audit retains every retrieval outcome and citation validation uses the complete set of successfully retrieved URLs.

Before editorial repair, Python fetches previously unseen URLs from the first review’s source checks within the existing page limit. Failed retrievals remain in the audit and cannot authorize citations. Python chooses one of three contexts before the first repair call. The choice never adds a model call or another retry.

**Targeted repair.** For editorial text issues with exact paths and matching evidence, the repair step sends only affected bilingual blocks, related audit claims and relevant sources. It accepts text replacements at the flagged locations and their translation counterparts. Separate findings about the same draft block share the evidence linked by the review. Counterevidence assessments and builder actions use the audit entry’s story ID to select a unique research story and its retrieved story and fact sources. Only the flagged text is editable. Newly retrieved review evidence may require changes to source lists, so it skips this text-only mode.

**Compact repair.** For known text locations that need wider context, such as a forecast without directly linked evidence, Python keeps the full editorial draft, schema, dossier and context. It sends only excerpts cited by the draft or dossier, protected journalism and contrarian sources, and successfully retrieved review checks. This includes new pages and redirect targets. The citation list is limited to the selected pages and Python rejects citations outside that set.

**Full repair.** Schema errors, unclear locations or incomplete source mappings keep all successfully retrieved excerpts. The full retrieval log remains in the audit in all modes. The console compares compact and full prompt sizes in characters. Token metrics measure the actual call. All modes validate and independently recheck the complete corrected draft.

For internal forecast conflicts, the reviewer marks each finding with `forecast_logic_only: true`. Python checks that the flagged paths cover one prediction with at least one criterion. Any flagged bilingual outlook must have the same index and matching list lengths. These corrections use the structured prediction, both outcome rules and the bilingual outlook without article excerpts. The repair can change only flagged text and translation counterparts. Deadlines and factual premises must be preserved. Factual findings still require linked evidence for targeted repair. The full corrected draft goes back through independent review.

A second repair is possible only after an editorial recheck explicitly confirms resolution of all first-round issues and finds new issues in untouched blocks. A different untouched paragraph may qualify after a body correction if both translations of that paragraph and the title are unchanged and the original sources remain. Counterevidence and builder action corrections also receive successful supplementary review excerpts. All findings must have precise paths and qualify for targeted repair. There is no full-context fallback or third attempt. The separate `repair_second` and `review_final` stages use no web search and share the same editorial deadline. The final review checks the entire corrected draft against both sets of findings. Missing approval, unresolved issues or an invalid patch stop publication.

### Daily submission

First deploy the generator and both workflows to main. The old scheduled API workflow stays active until replaced. Remove the obsolete OPENAI_API_KEY repository secret after migration. The local account needs Git push access to origin and GitHub Actions needs permission to push tested editions to main. Restrict write access to trusted publishers.

Run `automation/local_daily.sh --submit` to generate from the current origin/main and push a single candidate commit to `brief/YYYY-MM-DD`. GitHub checks its parent and paths, validates the edition and runs Chromium tests before fast-forwarding main. A separate workflow requests the Pages build. If tests fail, inspect the candidate and rerun the failed job. If main advances, regenerate on the new base after resolving the old candidate branch. The script never force-pushes.

For daily operation on a machine with cron supporting CRON_TZ, adapt this example to the installation paths. Ensure the scheduler can access the same ChatGPT login and Git credentials. The host must be awake at the scheduled time.

```cron
CRON_TZ=Europe/Zurich
PATH=/absolute/path/to/ai-daily-brief/.ai-daily/venv/bin:/absolute/path/to/codex-bin:/usr/local/bin:/usr/bin:/bin
0 7 * * * cd /absolute/path/to/ai-daily-brief && automation/local_daily.sh --submit >> .ai-daily/scheduler.log 2>&1
```

## Visual editorial system

Daily editions include zero to three graphics, with no compulsory cover or concept image. The generator chooses sourced bar charts on a shared zero-based scale, matrices comparing the same dimensions, or explicitly illustrative decision examples with alternative outcomes. Each must answer a concrete question and give a takeaway. Generic text-box diagrams and decorative quotas are excluded. Source specifications are retained in `data/visuals/YYYY-MM-DD.json`; `python3 automation/refresh_visuals.py YYYY-MM-DD` updates just an existing edition's graphics and their audit, without regenerating or rewriting its articles. Every original graphic carries source attribution and meaningful alternative text.


## Editorial presentation

The dark theme uses Space Grotesk headings, Inter reading copy, graphite/navy
surfaces and ice-blue links. A compact masthead shows the date and estimated
reading time (200 words per minute). The first section carries
`data-edition="newsletter"`. Story numbering spans all visible sections.
Each `#story-N` heading links to the first cited source. The archive and
browser tab use the translated three-topic `headline` as metadata.

`assets/editorial.js` places any cover graphic with the first item.
Historical editions retain their opening covers, links, decks and
callouts. Archive links open the chosen language at `#edition`.

Concept cards link to `concept.html?id=<concept-id>&lang=de|en`. `assets/concepts.js` resolves the selected record from `data/concepts.json`, loads its language-specific `briefing` path and renders only the `.concept` explanation (or historical `.concept-story` section) on the dedicated page. Paragraphs, diagrams, code and source links are preserved; daily briefing chrome and unrelated news are excluded. Future concepts need a unique ID, translated title/summary and `briefing.de` / `briefing.en` paths to fragments containing one `.concept` section. Explicit URL language takes precedence over saved preferences. Unknown IDs and load failures show recoverable states.

Preview locally with `python3 -m http.server 8766 --bind 127.0.0.1`, then open `http://localhost:8766/`. Check both languages and archived editions at desktop and 320px widths when changing the shell. Explicit `?lang=de` / `?lang=en` links take precedence over the saved language preference. `node tests/theme.cjs` checks dark surfaces, loaded fonts, text contrast and responsive layout on daily and companion routes.

With Playwright and Chromium available, run `node tests/typography.cjs` against that preview (`BRIEF_URL` overrides its URL). The regression check covers every date in `data/archive.json` in DE/EN at four widths and verifies content/link preservation, heading roles, readable fonts, aligned text, overview prominence, cover/navigation labels and overflow. Run `node tests/concepts.cjs` to check all concept routes in both languages at desktop/mobile widths, content and source preservation, language switching, unknown IDs and load-error recovery.

The September 24 edition includes an original SVG lead illustration, a common-scale SPACE bypass chart (0/108, 0/54, 11/54, with the post-fix caveat kept outside the scale), and an illustrated network-authority chain reused on its concept detail page. Sources and provenance accompany each visual. New editions should use the same visual classes with their own evidence and date-specific art.

Edition menu and archive links open `#edition` at the masthead. `#brief` opens the first section. Historical editions with a title illustration retain their return link. Cover metadata bypasses browser cache so newly added art appears on reload. Run `node tests/cover-navigation.cjs` to check image loading and both entry paths at desktop and mobile widths. `node tests/archive.cjs` verifies the separate archive route, all edition links, language preservation, legacy anchors, empty-state handling and retry after loading errors.

## Commit messages

All new commits, including automated publications, must follow [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/).

Use `<type>[optional scope][!]: <description>`. Use `feat` for new features and `fix` for bug fixes. Other common types include `docs`, `test`, `refactor`, `perf`, `ci` and `chore`. Mark breaking changes with `!` before the colon or a `BREAKING CHANGE:` footer. Separate the optional body and footers with blank lines.

- `feat(metrics): report token usage per editorial stage`
- `fix(research): reject citations without retrieved evidence`
- `chore(brief): publish AI Daily Brief 2026-12-20`
