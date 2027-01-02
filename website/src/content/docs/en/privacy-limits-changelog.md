---
title: Privacy, API limits, and changelog
description: Local data storage, outbound network requests, documented API rate limits, and recent release highlights.
order: 7
lang: en
slugName: privacy-limits-changelog
---

## Privacy and local-first storage

LitLoop runs locally on your computer with **no user accounts, no telemetry, and no usage tracking**.

- **Local data**: settings (`config.json`), SQLite screening and chat databases, download history, glossary, logs, and caches live in `~/.litloop/`. Deleting that folder removes all local data.
- **Outbound requests**: network calls go directly from your machine to the academic APIs, publishers, or model endpoints you choose. There is no relay server.
- **Disabled by default**: Sci-Hub, LibGen, and Tor remain off unless you explicitly enable them.

## Key external API limits

| Service | Documented limit | Config key |
|---|---|---|
| OpenAlex | ~1,000 credits/day keyless; 10,000 credits/day with free key (UTC midnight reset) | `openalex_api_key` |
| Elsevier (Scopus, ScienceDirect) | 10,000 abstracts/wk (9 req/s); 50,000 full-text/wk (10 req/s) | `elsevier_api_key` |
| Crossref | Free; polite pool with contact email | `email` |
| Semantic Scholar | Shared keyless rate limit; optional personal key | `SEMANTIC_SCHOLAR_API_KEY` env |

See the full verified list in [docs/reference/api-limits.md](https://github.com/dysprosium231/litloop-paper-agent/blob/main/docs/reference/api-limits.md).

## Recent highlights

- **v1.19.0 (unreleased)**:
  - **Stage 3 literature synthesis and provenance viewer**: custom JSON Schema comparison matrix, cell-level verbatim quote provenance with PDF page highlighting, joint extraction of Supporting Information (`.xlsx`, `.docx`, `.pdf`, `.csv`, `.tsv` with decompressed-size safety guards) and PDF figure or table captions, plus the read-only `read_paper_pdf` single-paper Q&A tool.
  - **Two-layer citation checker (incl. Word `.docx`)**: supports Markdown, LaTeX, BibTeX, and `.docx` manuscripts. Layer 1 verifies Crossref and OpenAlex bibliographic authenticity and metadata mismatches; Layer 2 audits claim support against local session PDFs with verbatim quote verification.
  - **22nd MCP tool (`litloop_batch_status`) and async batch downloads**: `litloop_batch_download(async_mode=true)` runs in the background with persistent `mcp_batches/<batch_id>.json` tracking (stale `running` batches reconcile to `interrupted` after server restart), avoiding 3-minute synchronous MCP timeouts.
  - **High-load download and search hardening**: immediate per-paper fast-lane cache and index persistence, 3-tier `litloop_zotero_push` fallback, WebVPN `auth_warning`, 210s browser slot watchdog, ≤5s OpenAIRE and DOAJ timeouts, Elsevier Gold OA `/pdfft` derivation, `SiC/Al` slash-compound phrase protection, cross-preprint deduplication, English `relevance` aliases, `time_budget_s=90` soft budget guard, and `compact` / `abstract_chars` payload trimming.
- **v1.18.5 (2026-11-23)**: multi-harness auto-detection and MCP sync, session resume for external harnesses, 50%–67% fewer deep-search pool queries, high-contrast MSI wizard, and TUN proxy `curl` fallback.
- **Post-v1.18.5 (main)**: built-in agent default with 9 provider presets, 5×3 concurrent scoring, `Ctrl+L` floating drawer with model and thinking controls, 15-site route benchmark, OS root cert trust (`truststore`), isolated `zotero-mcp` setup, PRISMA reproducibility and dual-reviewer Cohen's κ, and Tauri v2 signed auto-updater integration.
