[简体中文](README.md) · English

<div align="center">
  <img src="assets/brand/litloop-icon.png" width="80" alt="LitLoop" />
  <h1>LitLoop</h1>
  <p><strong>A standalone desktop literature workbench with a built-in AI agent</strong><br />Search, screen, download, file into Zotero, synthesize and verify citations in one place (optional external agent / MCP support)</p>

  <a href="https://pypi.org/project/litloop/"><img alt="PyPI" src="https://img.shields.io/pypi/v/litloop?style=flat-square" /></a>
  <a href="./LICENSE"><img alt="License" src="https://img.shields.io/badge/license-Apache--2.0-0F766E?style=flat-square" /></a>
  <a href="https://modelcontextprotocol.io"><img alt="MCP" src="https://img.shields.io/badge/MCP-22%20tools-111827?style=flat-square" /></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square" />

  <br />
  <br />

  [Website](https://litloop.net/en/) · [Download](https://litloop.net/en/download/) · [Docs](https://litloop.net/en/docs/getting-started/) · [Screenshots](#screenshots) · [Quick Start](#quick-start) · [MCP & CLI](#python--mcp--external-agents) · [Documentation](#documentation) · [Changelog](CHANGELOG.md)
</div>

> **In development · Standalone desktop app.** The built-in agent connects to Anthropic or OpenAI-compatible endpoints (DeepSeek, Qwen, Claude, Ollama, etc.) with no external CLI required. An optional MCP server (22 tools) and CLI remain available for external agents.
>
> LitLoop is an independent derivative of [Rimagination/scansci-pdf](https://github.com/Rimagination/scansci-pdf) (Apache-2.0), maintained by [dysprosium231](https://github.com/dysprosium231) and not affiliated with the original author. Changes are listed in [NOTICE](NOTICE).

## Screenshots

| Screening: agent score & reason, your call | Downloads: queue with per-paper status |
|:---:|:---:|
| ![Screening](assets/screenshots/screening.png) | ![Downloads](assets/screenshots/downloads.png) |
| **Zotero: push download batches to collections** | **Settings: test button for every group** |
| ![Zotero](assets/screenshots/zotero.png) | ![Settings](assets/screenshots/settings.png) |

## Core Capabilities

| Stage | What it does |
|---|---|
| **Quick & Deep Search** | Searches OpenAlex, Crossref and Semantic Scholar; protects slash compounds (e.g. `SiC/Al`) and expands abbreviations, UK/US spellings and element symbols via the glossary. Deep search combines keyword and co-citation pools, folds duplicate preprints, re-ranks with continuous active learning, reserves multi-branch exploration slots, and supports watched queries |
| **AI-Assisted Screening** | Scores papers `high / medium / low / irrelevant` with one-sentence reasoning, plus Chinese abstract translation, keyboard batch actions, `Ctrl+Z` undo, exclusion reasons (PRISMA flow), blind review packs and Cohen's κ arbitration |
| **Multi-Route PDF Download** | Tries Open Access → publisher sites (~30 dedicated strategies) → campus routes (100+ universities via WebVPN / CARSI / EZProxy). Files are named `author-year_title_DOI.pdf` and checked; preprints are tagged `_preprint` |
| **Zotero Filing** | Local writing to Zotero 7 with no API key required, pushing download batches into collections, reusing existing items, and checking for missing/empty PDF attachments |
| **Synthesis & Citation Check** | Extracts custom JSON Schema comparison matrices across full-text PDFs, Supporting Information (`.xlsx`/`.docx`/`.pdf`) and figure/table captions with click-cell PDF page highlighting; audits Markdown / LaTeX / Word `.docx` drafts in two layers (metadata truth + claim support) |

Press `Ctrl+L` on any screen to toggle the floating built-in AI assistant drawer for streaming Q&A, action confirmation cards and single-paper PDF lookups (`read_paper_pdf`).

- **You decide.** The agent only scores and explains; your rating always overrides it.
- **Logins stay in your browser.** Campus credentials and captchas are handled by you directly; LitLoop stores no passwords and does not bypass verification.
- **Data stays local.** Records, settings and PDFs live in `~/.litloop/` and your chosen folder with no telemetry; see [PRIVACY.md](PRIVACY.md).

## Quick Start

### Desktop Installer (Recommended)

Download a Windows installer from [GitHub Releases](https://github.com/dysprosium231/litloop-paper-agent/releases/latest) (**NSIS** `*-setup.exe` or **MSI** `*.msi`, both bundle their own Python runtime):

- The 8-step first-run guide walks you through setting up a model endpoint, OpenAlex key and contact email (quick search also works keyless via Crossref);
- **Note**: installers are currently unsigned (see [docs/SIGNING.md](docs/dev/release/SIGNING.md)) — on first launch click **More info → Run anyway** on SmartScreen. In-app updates are Ed25519-signed.

### Python / MCP / External Agents

Published on PyPI (Python 3.11+):

```bash
pip install litloop
```

Configure in Claude Desktop, Cursor, Codex or other MCP clients (22 tools via `uvx`):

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

CLI quick reference:

```bash
litloop search "SiC/Al composite" --year-from 2022 --sort cited   # quick search
litloop get 10.1038/nature12373                                   # download one paper
litloop batch queue.txt --lanes                                   # batch download (lane scheduler)
litloop synthesize --dir ./papers -q "SiOC aerogels" -o table.md  # traceable comparison table
litloop check-citations draft.docx --strict                       # two-layer citation check
litloop check                                                     # inspect dependencies & environment
```

> Inside the desktop app, **Settings → External Agents** can also sync MCP config and skill files in one click.

<details>
<summary><strong>Run from source or build an installer</strong></summary>

Requires Python 3.11+, Git, Node.js and Rust (MSVC toolchain on Windows).

```bash
cd app
npm install
npm run tauri dev
```

Build Windows NSIS / MSI installers locally:

```bash
python scripts/build_release.py --bundle
```

See [app/README.md](app/README.md) for desktop app development notes.

</details>

## Documentation

Step-by-step user guides live on [litloop.net/en/docs](https://litloop.net/en/docs/getting-started/). See [docs/README.md](docs/README.md) for the complete four-layer documentation map and `scripts/` index.

| Document | Contents |
|---|---|
| [docs/DOWNLOAD.md](docs/reference/download-routes.md) | Download layers, campus routes, TUN proxy direct rules, publisher table & troubleshooting |
| [docs/AGENT.md](docs/reference/mcp-cli.md) | External agent / MCP setup, 22-tool reference, async batch polling & CLI reference |
| [docs/CONFIG.md](docs/reference/config.md) | Full `~/.litloop/config.json` key reference and defaults |
| [docs/API_LIMITS.md](docs/reference/api-limits.md) | Official external API limits (with check dates) and pacing rules |
| [PRIVACY.md](PRIVACY.md) | Local storage, outbound request boundaries and log/diagnostic redaction |
| [CHARTER.md](docs/dev/CHARTER.md) · [TODO.md](docs/dev/TODO.md) · [docs/DECISIONS.md](docs/dev/decisions/2027.md) | Goals & acceptance criteria · active roadmap & to-dos · decisions & experiment log |
| [CHANGELOG.md](CHANGELOG.md) | Release notes per version |

## Credits & License

- Built on [Rimagination/scansci-pdf](https://github.com/Rimagination/scansci-pdf) (Apache-2.0). The original project drew on [FlareSolverr](https://github.com/FlareSolverr/FlareSolverr), [ref-downloader](https://github.com/ltczding-gif/ref-downloader), [paper-fetch-skill](https://github.com/Dictation354/paper-fetch-skill), [paper-fetcher](https://github.com/fermionoid/paper-fetcher) and [cloakbrowser](https://github.com/CloakHQ/CloakBrowser); contributor [annsyun](https://github.com/annsyun) implemented the SAGE China institutional route ([#58](https://github.com/Rimagination/scansci-pdf/pull/58)).
- Search and retraction data come from [OpenAlex](https://openalex.org), [Semantic Scholar](https://www.semanticscholar.org), [Crossref](https://www.crossref.org) and [Retraction Watch](https://retractionwatch.com).
- Licensed under [Apache License 2.0](LICENSE). Original copyright notices are preserved in `LICENSE` and [NOTICE](NOTICE); this repository is pure Python (no prebuilt upstream extensions).
