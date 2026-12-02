---
title: Privacy, API Limits & Changelog
description: Local data storage, outbound network requests, documented API rate limits, and recent release highlights.
order: 7
lang: en
slugName: privacy-limits-changelog
---

## Privacy & Local-First Storage

LitLoop runs locally on your computer with **no user accounts, no telemetry, and no usage tracking**.

- **Local Data**: settings (`config.json`), SQLite screening/chat databases, download history, glossary, logs, and caches live in `~/.litloop/`. Deleting that folder removes all local data.
- **Outbound Requests**: network calls go directly from your machine to the academic APIs, publishers, or model endpoints you choose — there is no relay server.
- **Disabled by Default**: Sci-Hub, LibGen, and Tor remain off unless you explicitly enable them.

## Key External API Limits

| Service | Documented Limit | Config Key |
|---|---|---|
| OpenAlex | ~1,000 credits/day keyless; 10,000 credits/day with free key (UTC midnight reset) | `openalex_api_key` |
| Elsevier (Scopus / ScienceDirect) | 10,000 abstracts/wk (9 req/s); 50,000 full-text/wk (10 req/s) | `elsevier_api_key` |
| Crossref | Free; polite pool with contact email | `email` |
| Semantic Scholar | Shared keyless rate limit; optional personal key | `SEMANTIC_SCHOLAR_API_KEY` env |

Full verified references are maintained in [docs/API_LIMITS.md](https://github.com/dysprosium231/litloop-paper-agent/blob/main/docs/API_LIMITS.md).

## Recent Highlights

- **v1.18.5 (2026-11-23)**: multi-harness auto-detection & MCP sync, session resume for external harnesses, 50%–67% fewer deep-search pool queries, high-contrast MSI wizard, TUN proxy `curl` fallback.
- **Post-v1.18.5 (main)**: built-in Agent default with 9 provider presets, 5×3 concurrent scoring, `Ctrl+L` floating drawer with model/thinking controls, 15-site route benchmark, OS root cert trust (`truststore`), one-click isolated `zotero-mcp`, PRISMA reproducibility & dual-reviewer Cohen's κ, and Tauri v2 signed auto-updater integration.
