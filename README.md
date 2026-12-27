[English](README.md) · [简体中文](README.zh-CN.md)

<div align="center">
  <img src="assets/brand/litloop-icon.png" width="88" alt="LitLoop" />
  <h1>LitLoop</h1>
  <p><strong>A standalone desktop literature workbench with a built-in AI agent</strong> · search, screen, download, file into Zotero, synthesize and verify citations end to end (optional external agent / MCP support)</p>

  <a href="https://pypi.org/project/litloop/"><img alt="PyPI" src="https://img.shields.io/pypi/v/litloop?style=flat-square" /></a>
  <a href="./LICENSE"><img alt="License" src="https://img.shields.io/badge/license-Apache--2.0-0F766E?style=flat-square" /></a>
  <a href="https://modelcontextprotocol.io"><img alt="MCP" src="https://img.shields.io/badge/MCP-22%20tools-111827?style=flat-square" /></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square" />
  <img alt="Status" src="https://img.shields.io/badge/status-in%20development-F59E0B?style=flat-square" />

  [Website](https://litloop.net/en/) · [Download](https://litloop.net/en/download/) · [Docs](https://litloop.net/en/docs/getting-started/) · [Screenshots](#screenshots) · [Why](#why-litloop) · [One full run](#one-full-run) · [The five screens](#the-five-screens) · [Deep search](#deep-search-how-it-gets-the-whole-topic) · [Downloading](#downloading-how-it-gets-the-pdf) · [Install](#install-and-run) · [Optional: external agents & MCP](#optional-using-with-external-agents--mcp) · [Status](#project-status) · [Changelog](CHANGELOG.md)
</div>

> **Still in development.** LitLoop is a **standalone desktop literature tool**: search → screening → download → Zotero → analysis & synthesis (provenance comparison matrix, SI & figure captions, PDF Q&A) and two-layer citation verification (incl. Word `.docx`) all live inside the app. Its built-in agent supports Anthropic / OpenAI-compatible APIs with per-task models, and Windows installers ship with auto-update. Optional MCP (22 tools, including async batch polling) and CLI integration remain available for Claude Code, WorkBuddy, DeepSeek Harness and Codex. See [Project status](#project-status).
>
> LitLoop is an independent derivative of [Rimagination/scansci-pdf](https://github.com/Rimagination/scansci-pdf) (Apache-2.0), maintained by [dysprosium231](https://github.com/dysprosium231); it is not affiliated with the original author. Most of the download and institutional-access machinery comes from that project; LitLoop's changes are listed in [NOTICE](NOTICE).

## Screenshots

| Screening: the agent's score and reason, your call | Downloads: the queue, one paper at a time |
|:---:|:---:|
| ![Screening](assets/screenshots/screening.png) | ![Downloads](assets/screenshots/downloads.png) |
| **Zotero: push a download batch into a collection** | **Settings: every group has a test button** |
| ![Zotero](assets/screenshots/zotero.png) | ![Settings](assets/screenshots/settings.png) |

## Why LitLoop

Literature work on a new topic usually gets stuck in five places. LitLoop handles each of them:

| Where it sticks | What LitLoop does |
|---|---|
| **Results are noisy** — half of the first pages are off-topic | Deduplicates, drops off-topic titles and junk records, folds preprints into the published version; every hit carries a cleaned abstract, the real citation count, and retraction or expression-of-concern flags |
| **Too much to read** — hundreds of abstracts, no idea where to start | An agent reads the abstracts and scores each paper high / medium / low / irrelevant with one sentence of reasoning; deep search keeps re-ranking from your scores so the likeliest papers come first |
| **Downloading is a chore** — open access, publisher site, campus WebVPN, CARSI, one after another | One click: open access first, then the publisher's own site, then each campus route in turn; when you need to log in or solve a captcha the app tells you and waits |
| **Filing is tedious** — dragging papers into Zotero and renaming files | Files are named `author-year_title-words_DOI.pdf`, pushed into a Zotero collection by download batch, reused when the item already exists, and checked for empty attachments |
| **Synthesis & citation checks are error-prone** — copying numbers from tables/SI by hand and auditing draft references | Extracts custom-Schema comparison matrices across PDFs, SI files and figure/table captions with cell-level verbatim quotes and page highlights, and runs two-layer citation verification on Markdown / LaTeX / Word `.docx` drafts |

A few rules it follows:

- **You decide.** The agent only scores and explains; which paper to keep and which to download is your call, and your score overrides the agent's.
- **Logins happen in your own browser.** Campus account, password and captcha are all yours to handle. LitLoop stores no passwords and does not bypass verification.
- **Data stays on your machine.** Screening records, download history and PDFs live in `~/.litloop/` and the folder you pick; Zotero writes go through the local interface.
- **API quota is visible.** Official limits are collected in [docs/API_LIMITS.md](docs/API_LIMITS.md), and the settings screen shows today's usage.

## One full run

Take "rare-earth-doped amorphous nanomaterials as drug carriers" as an example:

1. **Ask the question.** Configure a model endpoint (such as DeepSeek, Qwen, Claude or local Ollama) under Settings → Built-in agent and select it as the backend, then click "New search" in Screening to enter your question and criteria, preview the search plan and launch — no external CLI required. If you prefer an external agent (Claude Code, WorkBuddy, DeepSeek Harness, Codex, etc.), you can also tell it in chat: "find as much of the literature on rare-earth-doped amorphous nanocarriers for drug delivery as you can, and hand it to me in batches".
2. **The agent searches and scores.** Quick search answers in seconds; deep search first builds a candidate pool (a few thousand papers) and then hands you 30 at a time, already scored.
3. **You screen in the app.** The batch list is on the left, the abstract (translatable to Chinese), journal quartile, citation count and the agent's reason on the right. `↑`/`↓` moves, `1`–`4` scores, `space` adds to downloads. Click "Continue search" for the next batch without going back to the chat.
4. **Download.** The Downloads screen collects everything you picked across searches that has not been downloaded yet; click "Download all". Each paper shows what it is doing and where it finally came from; when it needs your campus login or a captcha, an amber banner appears at the top.
5. **Into Zotero.** The Zotero screen lists downloaded papers by batch; pick a collection and push.
6. **Synthesize, verify and look back.** In "Analysis & Synthesis", extract a traceable comparison table across the downloaded PDFs and companion SI files, or verify citations in your `.docx` / `.md` / `.tex` draft. "History" in Screening groups every search by topic with review-flow counts (exportable as Markdown / BibTeX / RIS / DOI list), and "Watched" checks saved queries for new papers on launch.

## The five screens

Across every screen, pressing `Ctrl+L` (or clicking the bottom-right button) opens the floating built-in AI assistant drawer for conversational Q&A, single-paper PDF lookups (`read_paper_pdf`), and search-plan confirmation cards.

### Screening

- **Batch list**: title, journal, year, the agent's score and one sentence of reasoning; filter to this batch, filter within the list, search titles and journals, run batch actions, and use multi-step undo (`Ctrl+Z`).
- **Search plan & resume**: quick searches are cached for 7 days (with safe bypass rules); before starting a deep search you can preview and edit the generated search plan, and interrupted deep searches can be resumed later.
- **Excluding**: when you exclude a paper you can pick a reason (off topic, not a research paper, wrong material or system, unreliable data, duplicate) or skip it; a reason you give shows up in the review flow's exclusion reasons and in the export.
- **Details**: full abstract, journal quartile (CAS and JCR, needs the companion plugin), citation count, DOI; the abstract can be translated automatically.
- **Translation**: under Settings → Screening choose the scope (high only, high and medium, everything, or off) and the service (`builtin` reuses your configured built-in agent model on demand; DeepSeek and DeepL use dedicated keys; `agent` translates alongside scoring).
- **Continue search**: after the agent stops, build the next batch from all scores so far; you score it first and the agent fills in its own scores once you return to the chat.
- **Deep-search progress**: papers scored / pool size, a small bar chart of the high-relevance share per batch, stage progress and an estimate of the time left; when it looks like a good place to stop, it says so.
- **History**: grouped by topic, how many papers each search read and which ones you kept. Expanding a topic shows one line of review flow — identified, after deduplication, screened, included, excluded, low-relevance undecided — exportable as Markdown for the methods section. The list can be exported or added to downloads in one click, and the search's query can be added to "Watched".
- **Watched**: saves a query; each time the app opens it checks (default every 7 days, configurable) and sends a system notification when there is something new, with a per-topic count of new papers.
- **Glossary**: several spellings of the same thing (e.g. `PDC = polymer-derived ceramic`) are searched together, and every search reports what it expanded. Deep search suggests abbreviations that recur in the abstracts it has read, and nothing takes effect until you confirm it. British/American spellings (aluminium / aluminum) and element symbols versus names (Al / aluminum) are built in; a bad expansion can be switched off individually.

### Downloads

- **Queue**: collected across searches, deduplicated and numbered; start one search's papers or all of them.
- **Per-paper state**: what it is doing right now (e.g. "opening Elsevier", "campus route: WebVPN browser"), the final source and file; failures say why and what to do next (e.g. "the institution does not subscribe: logged in through the institution and there is still no full text").
- **When it needs you**: campus login or captcha puts an amber banner at the top and the program waits; skip that one paper, or cancel the whole task.
- **Results**: open the PDF, open its folder, retry what failed.

### Zotero

- Shows whether Zotero and zotero-mcp are ready and how writing is done; if it is not local writing, authorise in one click (local writing takes a few seconds per paper).
- **Push queue**: downloaded papers not yet in Zotero, grouped by download batch; pick a collection and push — a missing collection is created.
- **Attachment check**: finds missing or empty PDF attachments in a collection, then re-attaches them from the local PDF or adds the papers to downloads.
- **Push history**: per-paper results (created, already in the library, PDF not attached, failed).

### Analysis & Synthesis

- **Literature comparison matrix**: align on a custom JSON Schema (columns, units, experimental conditions) or use the default 6-column materials/chemistry template, then extract across full-text PDFs (`[p.N]`), companion Supporting Information (`.xlsx`, `.docx`, `.pdf`, `.csv`, `.tsv`) and PDF figure/table captions; missing fields strictly report "not found in text".
- **Cell-level provenance**: every cell stores the normalized value, verbatim quote and exact coordinate (page, figure/table or SI sheet/cell); clicking a cell opens the side drawer and highlights the original PDF page; tables export as Markdown, CSV or JSON.
- **Citation Checker**: switch the top tab to audit Markdown, LaTeX / BibTeX or imported Word (`.docx`) manuscripts in two layers — Layer 1 checks bibliographic existence and metadata drift against Crossref / OpenAlex, and Layer 2 binds local PDFs to verify whether cited passages genuinely support each claim.

### Settings

- Search API keys, screening and translation, API quota, downloads, network, campus login, agent, Zotero — every group has a "Test" button.
- **Built-in agent (core path)**: works standalone without any external agent command installed. Fill in an Anthropic or OpenAI-compatible endpoint (DeepSeek, Qwen, Kimi, GLM, OpenRouter, Ollama, vLLM …) with its key and model name, plus optional separate models for planning and scoring; "Test" checks on the spot that the model actually issues tool calls — a model that does not cannot run tasks. Once switched to the built-in agent, searches started in the app run directly on it with search plan preview/editing before launch.
- **External agent integration (optional)**: Settings → Agent automatically detects installed Claude Code, WorkBuddy, DeepSeek Harness and Codex CLI on your machine, with one-click MCP & skill sync, background runs and same-conversation resume.
- **Optional components**: layout analysis (about 65 MB, only affects how PDFs are converted to Markdown) is not installed by default; click "Install" in the same group when needed, and set a mirror if the download is slow.
- **API quota**: today's usage and the official limit for each API.
- **Diagnostic bundle**: one-click export of a redacted diagnostic zip for troubleshooting (also available from the CLI and API).
- **Network**: detects whether v2rayN, Clash and friends are in TUN mode and shows how to set direct rules; "this computer is on campus" makes downloads go straight out through the campus IP.
- **First-run guide**: on first launch it walks through search APIs, translation, downloads, network, campus login and Zotero; every step can be tested or skipped, and it can be re-run from settings later.
- Light and dark themes follow the system; the sidebar collapses to icons.

## Deep search: how it gets the whole topic

Deep search is for covering a topic properly. The agent produces the question, 4–8 English query variants, core terms and a few seed papers; if you already have a Zotero collection for the topic, the whole collection can serve as seeds.

1. **Build the pool**: take 100 hits per query variant, plus papers that share many references with the seeds and mention a core term in title or abstract. Several core terms can be required and all of them must appear; different spellings of one concept are joined with `|`, e.g. `Al|aluminum|aluminium`.
2. **Batch screening**: 30 papers per batch. The first batch is ranked by co-citation plus query match; afterwards a lightweight model re-ranks by all of your and the agent's scores (continuous active learning, as used in systematic-review screening).
3. **Snowballing**: papers scored "high" become new seeds and expand outwards; your own seeds carry the highest weight so the drift does not run away.
4. **Abstracts**: candidates without one are looked up in Semantic Scholar, Scopus and Crossref simultaneously, first answer wins, so a paper is not buried just because it arrived without an abstract.
5. **Suggesting a stop**: when the high-relevance share of the last batch falls below 1/6 of the best batch, or 200 papers have been screened, it suggests stopping and estimates how many relevant papers are still unread.

**Self-test results** (test sets and criteria in `tests/acceptance/`, replayable with `scripts/eval_deep_search.py`). There are only three test sets, 9–26 target papers each, drawn from the author's own Zotero collections and one review, with scores from the agent: they say something about these topics, not about the general case.

| Test set | Papers read | Targets found |
|---|---|---|
| SiC/Al pressureless infiltration | 150 | 17 of 19 |
| PDC ceramic aerogels | 120 | 24 of 26 |
| Rare-earth drug carriers | 150 | 2 of 9 (many branches, little cross-citation; still being improved) |

Parameters and quota control are documented in [docs/AGENT.md](docs/AGENT.md#检索异步批量与防超时要点).

## Downloading: how it gets the PDF

After "Download all", a list of up to 30 papers goes through these steps in order (longer lists go through the batch lanes):

```
1  Open access     direct OA links, DOI-built URLs for MDPI / SciOpen and similar, several at once
2  Sci-Hub         only when you turn it on; papers from 2024 on are skipped (barely indexed);
                   when the route is "fastest wins" it first measures speed
3  One by one      free sources and the publisher site in parallel -> then each campus route
                   campus routes: WebVPN direct download -> WebVPN browser -> CARSI -> EZProxy
```

- **Publisher sites**: about 30 publishers get dedicated handling (Elsevier, Wiley, Springer, ACS, RSC, T&F, SAGE, IOP, IEEE …), the rest go through a generic browser. If the campus IP already has access, this step alone gets the PDF.
- **Campus routes**: WebVPN at 100+ universities, CARSI federation login, EZProxy. Only one window opens at a time and waits for you; each step gets at most 4 minutes (extended while you are actually logging in) and then hands over to the next.
- **No wasted work**: if a publisher site still shows nothing after logging in through the institution, it is recorded as "not subscribed" and the campus routes are skipped; when Sci-Hub says it does not have a paper, it is not asked again for an hour.
- **Files**: named `author-year_first-title-words_DOI.pdf`, one file per paper; before accepting a PDF it checks that the paper is the right one. When only a preprint is available it first waits for the published version from the publisher and campus routes, and only then keeps the preprint, with `_preprint` in the file name and a note in the download record.
- **Logs**: every stage records its duration (`[timing]`), so a slow step is easy to find.

Measured on 2026-10-18 with a list of 14 new papers from 2024–2026, off campus, through WebVPN/CARSI: 11 succeeded. Publisher sites for Elsevier, T&F and ACS generally take 20–70 seconds per paper, open access 10–25 seconds. Of the three failures, one was a conference chapter the institution does not subscribe to and one was an SSRN preprint.

Publisher and institutional configuration, proxy setup and troubleshooting are in [docs/DOWNLOAD.md](docs/DOWNLOAD.md). Sci-Hub and LibGen are off by default; whether to use them is your decision. When using institutional routes, respect your university's and the publishers' terms.

## Install and run

You can install the desktop app from a download, run it from source, or build your own installer. **Latest installers: [Releases](https://github.com/dysprosium231/litloop-paper-agent/releases/latest)** (`v1.18.4`: NSIS `LitLoop_1.18.4_x64-setup.exe`, about 96 MiB; or MSI `LitLoop_1.18.4_x64_zh-CN.msi`, about 121 MiB; both ship their own Python runtime and are unsigned, so the first run has to get past SmartScreen via "More info → Run anyway").

The installers are not signed: the [SignPath Foundation](https://signpath.org/) open-source programme declined the application on 2026-11-07, because it asks for a level of public visibility (stars, forks, outside references and discussion) that this repository does not have yet. Reapplying later is an option, and a paid certificate is the alternative for now (see [docs/SIGNING.md](docs/SIGNING.md)). See [PRIVACY.md](PRIVACY.md): the program runs on your machine, has no telemetry, and only contacts a literature database or a publisher when you ask it to.

Running from source needs Python 3.11+, Git, Node.js and Rust (the MSVC toolchain on Windows).

1. **Install the Python side & MCP server.** Published on PyPI — install with `pip` or run directly via `uvx`:

   ```bash
   pip install litloop
   ```

   MCP client config for Claude Desktop, Cursor or Codex (`uvx`):

   ```json
   {
     "mcpServers": {
       "litloop": {
         "command": "uvx",
         "args": ["litloop", "run"]
       }
     }
   }
   ```

   Or tell an agent in Claude Code, Codex or ZCode:

   ```text
   Install or update this plugin for me: https://github.com/dysprosium231/litloop-paper-agent
   ```

   Manual source install steps are in [docs/AGENT.md](docs/AGENT.md#接入-mcp-server).

2. **Start the app.** In the repository's `app` directory:

   ```bash
   npm install
   npm run tauri dev
   ```

   The first Rust build takes a few minutes, later ones about half a minute before a window appears. The `LITLOOP_PYTHON` environment variable can point at a Python that has LitLoop installed. Development notes and restart scripts are in [app/README.md](app/README.md).

3. **Walk through the first-run guide.** At minimum fill in an OpenAlex key and a contact email; to download subscription papers, pick your university under "Campus login". Nothing has to be filled in to try it: with an empty config a quick search falls back to Crossref — a five-result query took five seconds when measured on 2026-11-05.

### Building an installer

```bash
python scripts/build_release.py --bundle
```

It first stages an embedded Python runtime in `build/runtime` (the official embeddable distribution, the core dependencies and `uv.exe`), then calls `npm run tauri build`. You get two packages, either one installs the app:

- **NSIS (`app/src-tauri/target/release/bundle/nsis/LitLoop_<version>_x64-setup.exe`)**, about 96 MiB (96.0 MiB for 1.18.4): double-click to install with support for per-user or per-machine mode (`installMode: both`). When uninstalling, a prompt asks whether to also delete `~/.litloop` (defaulting to **No**, so your screening records, downloaded PDFs and settings are kept).
- **MSI (`app/src-tauri/target/release/bundle/msi/LitLoop_<version>_x64_<language>.msi`)**, about 121 MiB (120.8 MiB for 1.18.4): Windows Installer package that lets you choose the install folder and installs per machine (requires administrator rights, suitable for bulk deployment). Uninstalling keeps `~/.litloop` by default.

Both ship Python and the dependencies inside — the target machine needs nothing installed.

- **Administrator rights**: per-machine installation (installing into `Program Files` or using the MSI) requires administrator rights (`installMode: both`).
- **SmartScreen prompt**: the installer is **unsigned**, so on first launch Windows shows "Windows protected your PC" / "unrecognised app" — click **More info** → **Run anyway**; if a managed/company PC blocks this by policy, ask your IT administrator or run from source.
- **Uninstalling and user data**: your data lives in `~/.litloop`; NSIS asks before deleting it (defaulting to keep), and MSI always leaves it intact.
- **Optional layout analysis** (about 65 MB, only affects how PDFs are converted to Markdown): not included in the installer; install it on demand under Settings → Optional components, with a mirror if the download is slow.

### Dependencies and keys

| Component | Needed? | What it does | Without it | How to get it |
|---|---|---|---|---|
| Python 3.11+, Git | Required | Running and updating LitLoop | Does not run | Windows: `winget install Python.Python.3.12 Git.Git` |
| OpenAlex API key | **Strongly recommended** | The main data source for quick and deep search | About 1000 credits a day, which one deep search can use up | Free at [openalex.org](https://openalex.org); put it in settings or `OPENALEX_API_KEY` |
| Elsevier API key | **Strongly recommended** | Abstracts from Scopus; ScienceDirect full text where you have access | Elsevier papers often lack abstracts and deep search can only rank by title | Free at [dev.elsevier.com](https://dev.elsevier.com); `ELSEVIER_API_KEY` |
| Springer Nature Meta API key | Recommended | Abstracts for Springer, Nature and BMC papers | Only Scopus and Crossref, so more misses | [dev.springernature.com](https://dev.springernature.com); `SPRINGER_META_API_KEY` |
| Contact email | Recommended | Sent to Crossref, OpenAlex and Unpaywall for contact and higher limits | Crossref rate-limits you in the public pool | Set it in the app |
| scansci-find (discovery engine) | Recommended | The keyword route for quick and deep search | Falls back to the built-in search, slower | Install with `--with-find` |
| Zotero 7+, zotero-mcp | Optional | Writes papers and PDFs into your local Zotero | Downloads only, no library updates | Authorise local writing on the Zotero screen |
| Local Chrome | Optional | Publisher pages and campus logins | Browser-dependent routes are unavailable; open access still works | Any normal Chrome; LitLoop makes its own isolated copy |
| Campus account | Optional | Subscription papers through WebVPN / CARSI / EZProxy | Only open-access and public versions | See [docs/DOWNLOAD.md](docs/DOWNLOAD.md) |
| Semantic Scholar API key | Optional | One more search source, faster abstract lookups | Core features are unaffected | [semanticscholar.org/product/api](https://www.semanticscholar.org/product/api); `SEMANTIC_SCHOLAR_API_KEY` |
| litloop-journal-rank | Optional (not public) | Journal quartiles, warning lists, local retraction data | No quartile information; retraction flags come from OpenAlex | Not released yet |

Every configuration key is in [docs/CONFIG.md](docs/CONFIG.md).

## Optional: using with external agents & MCP

For users who already rely on external AI coding assistants, LitLoop keeps a full MCP server (22 tools, including async batch download & `litloop_batch_status`) and CLI. After one-click sync in Settings → Agent (or manual setup) into Claude Code, WorkBuddy, DeepSeek Harness or Codex, the whole flow can also run from a single sentence:

```text
Find papers from the last five years on urban heat islands and green-space cooling, CAS zone 2 or better, no retractions
Screen these 30 by relevance to my topic, explain each choice, I will pick
Use these 3 as seeds and cover SiC/Al pressureless infiltration as fully as you can, hand it to me in batches
Download the ones I picked and push them into my Zotero "heat island" collection
This list has 3000 papers; split it into ones I can fetch directly and ones that need campus access, then download in batches
This download failed, help me diagnose it
```

The app and the agent share one store: scores the agent saved show up in the app, and changes you make in the app are visible to the agent (format in [docs/APP_DATA.md](docs/APP_DATA.md)).

The agent can also hand you a session link: `litloop://session/<session id>`. Opening it jumps straight to that screening — starting the app if needed, or handing the link to the window that is already open.

Command line:

```bash
litloop search "urban heat island" --year-from 2021 --sort cited   # search
litloop search "carbon cycle" --out q.txt                         # write hits to a download queue
litloop get 10.1038/nature12373                                   # download one paper
litloop batch q.txt --lanes                                       # batch download (xlsx/csv/bib/queue files)
litloop synthesize --dir ./papers -q "SiOC aerogels" -o table.md  # traceable comparison table (PDF + SI + captions)
litloop check-citations draft.docx --strict                       # verify citations (.md/.tex/.docx)
litloop check                                                     # check dependencies and environment
```

The full MCP tool list, manual MCP configuration (Claude Desktop, Cursor, Cline …) and search filters are in [docs/AGENT.md](docs/AGENT.md).

## More documentation

See [docs/README.md](docs/README.md) for the full four-layer documentation map and `scripts/` directory index.

| Document | Single responsibility |
|---|---|
| [docs/README.md](docs/README.md) | Four-layer documentation map and `scripts/` index |
| [PRIVACY.md](PRIVACY.md) | Local storage locations, outbound request triggers, and log/diagnostic redaction |
| [docs/DOWNLOAD.md](docs/DOWNLOAD.md) | Download layers, Elsevier API, WebVPN / CARSI / EZProxy, TUN proxy rules, publisher table, IP-block recovery |
| [docs/CONFIG.md](docs/CONFIG.md) | Complete `~/.litloop/config.json` key reference and defaults |
| [docs/AGENT.md](docs/AGENT.md) | External agent / MCP integration (22 tools), async batch polling, CLI quick reference |
| [docs/API_LIMITS.md](docs/API_LIMITS.md) | Official external API limits (with sources and verification dates) and LitLoop's pacing |
| [docs/APP_DATA.md](docs/APP_DATA.md) | Shared `~/.litloop/` file & SQLite schemas between desktop app and agents |
| [docs/UI_COPY.md](docs/UI_COPY.md) · [docs/PLAYBOOK.md](docs/PLAYBOOK.md) | Desktop UI copy rules (`npm run lint:copy`) · anti-bot, mirror `wall_state` & Elsevier troubleshooting notes |
| [docs/SIGNING.md](docs/SIGNING.md) · [docs/DIRECTORIES.md](docs/DIRECTORIES.md) | Windows code-signing options & CI notes · MCP directory metadata & demo storyboard |
| [app/README.md](app/README.md) · [CHANGELOG.md](CHANGELOG.md) | Desktop app development workflow · release notes per version |
| [AGENTS.md](AGENTS.md) · [docs/LAYOUT.md](docs/LAYOUT.md) | Repository engineering conventions · `src/litloop/` subpackage ownership contract |
| [CHARTER.md](CHARTER.md) · [TODO.md](TODO.md) · [docs/DECISIONS.md](docs/DECISIONS.md) | Goals, principles & acceptance criteria · single active roadmap & to-dos · append-only decisions & experiment log |

## Project status

December 2026: in development, used by the maintainer, feedback welcome. Every change runs the full test suite on Linux, Windows and macOS across Python 3.11–3.13.

### Working today

Run end to end on a real topic (precursor-derived SiBCN ceramics for insulation and microwave absorption) — search → screening → download → Zotero:

| Step | State |
|---|---|
| Search | OpenAlex (Crossref when there is no key, Semantic Scholar when a key is set); protects slash compounds (`SiC/Al`); searches glossary variants at once; filters off-topic and junk records; folds preprints into the published version; completes and cleans abstracts; flags retractions and expressions of concern; sorts by citations or date; caches quick-search hits for 7 days |
| Screening | The AI scores each paper and explains why, you choose, with batch actions, in-list filters, multi-step undo, blind review packs & Cohen's κ arbitration; records stay in SQLite and become a download queue |
| Deep search | Multiple query variants plus co-citation build the pool, cross-preprint dedupe, batch screening (Chinese or English relevance aliases), re-ranking from your scores, `time_budget_s` soft guard, search plan preview/editing, and resume after interruption |
| Download | Open access (incl. Gold OA `/pdfft` derivation), publisher sites, campus routes in turn; WebVPN, CARSI, EZProxy; DOI in the file name, one paper per file; preprints are marked `_preprint`; async MCP batch downloads with `litloop_batch_status`, incremental `download_results.json` merge, WebVPN expiry warning & 210s browser watchdog |
| Zotero | Local writing (plus one-click isolated `zotero-mcp` install), a few seconds per paper; checks for empty attachments; cache / `file_path` / `.doi_index.json` fallback push |
| Analysis & Citation Check | Custom JSON Schema comparison matrix with cell-level verbatim provenance, SI (`.xlsx`/`.docx`/`.pdf`/`.csv`/`.tsv`) & PDF figure/table caption extraction, click-cell PDF page highlighting, single-paper `read_paper_pdf` Q&A, and two-layer Citation Checker (Markdown / LaTeX / BibTeX / Word `.docx`) |
| Desktop app | Screening, downloads, Zotero, Analysis & Synthesis, watched searches (with one-click merge & score), academic route benchmark, persistent rotated logs, Tauri v2 auto-update, built-in agent (`Ctrl+L` floating chat + confirmation cards), and diagnostic bundle export; published on PyPI (`litloop`) and shipped as Windows NSIS (~96 MiB) and MSI (~121 MiB) installers |

### Known limits

- A quick search takes about 6–10 seconds and returns only the first 10–20 hits per query variant; use deep search to cover a topic.
- Deep search takes about a minute per batch (pool expansion plus abstracts).
- Topics with many branches and little cross-citation (rare-earth drug carriers, for instance) are still not covered fully.
- Journal quartiles and the local retraction database need the companion plugin litloop-journal-rank, which is not public yet.
- Chinese-language databases (CNKI, Wanfang) are not supported yet.

### Next up

Active tasks, live-verification checklists and backlog items are tracked exclusively in [TODO.md](TODO.md) (historical milestones and experiments are recorded in [docs/DECISIONS.md](docs/DECISIONS.md)):

- **Live `v1.19.0` verification & release**: complete real-environment checks across onboarding, Stage 3 synthesis/citation checker, and the 22-tool MCP async batch pipeline, then publish `v1.19.0` and verify in-app auto-update.
- **Model & recall calibration**: benchmark built-in scoring models on the acceptance test sets and continue calibrating deep-search stopping rules.
- **Longer-term backlog**: optional isolated `ChemDataExtractor2` entity extraction, Chinese literature databases (CNKI / Wanfang), and user-supplied data mode for `litloop-journal-rank`.

## Credits

LitLoop is built on **[scansci-pdf](https://github.com/Rimagination/scansci-pdf)** by [Rimagination](https://github.com/Rimagination) (Apache-2.0). The original project drew on [FlareSolverr](https://github.com/FlareSolverr/FlareSolverr), [ref-downloader](https://github.com/ltczding-gif/ref-downloader), [paper-fetch-skill](https://github.com/Dictation354/paper-fetch-skill), [paper-fetcher](https://github.com/fermionoid/paper-fetcher) and [cloakbrowser](https://github.com/CloakHQ/CloakBrowser).

The original project's contributor [annsyun](https://github.com/annsyun) implemented the institutional download route for SAGE China ([Rimagination/scansci-pdf#58](https://github.com/Rimagination/scansci-pdf/pull/58)).

Search uses public data from [OpenAlex](https://openalex.org), [Semantic Scholar](https://www.semanticscholar.org) and [Crossref](https://www.crossref.org). Retraction data comes from [Retraction Watch](https://retractionwatch.com), published by Crossref.

## License

[Apache License 2.0](LICENSE). The original project's copyright notices are kept in LICENSE and [NOTICE](NOTICE). The prebuilt extensions the original project shipped through PyPI (`_core/*.pyd`, `*.so`) are not in this repository; LitLoop uses pure Python.
