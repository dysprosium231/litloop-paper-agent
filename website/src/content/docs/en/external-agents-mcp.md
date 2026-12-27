---
title: External Agents & MCP
description: Connect LitLoop's 22 MCP tools to Claude Code, Codex CLI, WorkBuddy, or DeepSeek Harness.
order: 6
lang: en
slugName: external-agents-mcp
---

## Auto-Detection & One-Click Sync

While the built-in Agent is the default path, LitLoop keeps full MCP (22 tools) and CLI support. Under **Settings → External Agent (Optional)**, LitLoop detects installed installations of:

- **Claude Code**
- **WorkBuddy**
- **DeepSeek Harness**
- **Codex CLI**
- **Custom CLI command**

Use **Sync MCP & Skills** to register LitLoop and its workflow instructions globally in one click.

## Manual MCP Configuration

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

## 22 MCP Tools

- **Search & Screening**: `litloop_search`, `litloop_deep_search`, `litloop_screening`, `litloop_find`, `litloop_glossary`
- **Downloads & Queues**: `litloop_download`, `litloop_batch_download`, `litloop_batch_status`, `litloop_prepare_queue`, `litloop_parse_list`, `litloop_cancel`, `litloop_cache_clear`
- **Institutional & Channels**: `litloop_login`, `litloop_channel_status`, `litloop_schools`, `litloop_elsevier_setup`, `litloop_springer_setup`, `litloop_tor`
- **Filing, Citations & Diagnostics**: `litloop_zotero_push`, `litloop_citation`, `litloop_config`, `litloop_diagnostics`

## Timeout Protection & Output Trimming

- **Async Batch Downloads**: For batches that require browser or institutional routes, call `litloop_batch_download(async_mode=true)` to return a `batch_id` immediately, then poll `litloop_batch_status(batch_id)` for live progress and final results without hitting MCP client timeouts.
- **Compact Output & Time Budget**: `litloop_search` and `litloop_deep_search` support `compact` (trimmed fields) and `abstract_chars` (abstract length cap) to keep context lean. `litloop_deep_search` also applies a default `time_budget_s=90` soft time budget to prevent long runs from blocking.

## Stage 3 CLI Commands (macOS / Linux / CI)

Researchers on macOS, Linux, or automated writing pipelines can run Stage 3 literature synthesis and two-layer citation auditing directly from the terminal:

```bash
# Extract a traceable comparison matrix from a PDF folder (auto-includes SI files & captions)
litloop synthesize --dir ./papers -q "SiOC aerogel thermal conductivity" --format markdown --out synthesis.md

# Run directly from an existing screening session with a custom JSON schema
litloop synthesize --session <session_id> --schema schema.json --format json --out synthesis.json

# Audit Markdown, LaTeX, or Word (.docx) citations (--strict exits with code 2 on unverified/unsupported items)
litloop check-citations draft.docx --pdf-dir ./papers --strict --out citation-report.md
```
