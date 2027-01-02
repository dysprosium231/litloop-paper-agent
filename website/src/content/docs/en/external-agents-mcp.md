---
title: External agents and MCP
description: Connect LitLoop's 22 MCP tools to Claude Code, Codex CLI, WorkBuddy, or DeepSeek Harness.
order: 6
lang: en
slugName: external-agents-mcp
---

## Auto-detection and sync

While the built-in agent is the default path, LitLoop keeps full MCP (22 tools) and CLI support. Under **Settings → External Agent (Optional)**, LitLoop detects these installed clients:

- **Antigravity** (`~/.gemini/config/mcp_config.json` and `skills/litloop/`, sync only)
- **Codex (Desktop and CLI)** (`~/.codex/config.toml`, `~/.agents/skills/litloop/`, and `~/.codex/skills/litloop/`, with `tool_timeout_sec = 300`)
- **Claude Desktop** (`claude_desktop_config.json`, including Windows MSIX paths, sync MCP only)
- **Cursor** (`~/.cursor/mcp.json` and `~/.cursor/skills/litloop/`, sync only)
- **WorkBuddy** (supports both `~/.workbuddy-ai/` and `~/.codebuddy/`)
- **DeepSeek Harness** (`desktop`, `headless`, and `web` profiles when present)
- **Claude Code** (`~/.claude.json` and `~/.claude/skills/litloop/`)
- **Custom CLI command**

Select **Sync MCP & Skills** to register LitLoop and its workflow instructions globally. For Cherry Studio, open **Settings → MCP → + Add → Import from JSON** and paste the snippet below.

## Manual MCP configuration

Add LitLoop to your client's MCP configuration file:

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

## 22 MCP tools

- **Search and screening**: `litloop_search`, `litloop_deep_search`, `litloop_screening`, `litloop_find`, `litloop_glossary`
- **Downloads and queues**: `litloop_download`, `litloop_batch_download`, `litloop_batch_status`, `litloop_prepare_queue`, `litloop_parse_list`, `litloop_cancel`, `litloop_cache_clear`
- **Institutional and channels**: `litloop_login`, `litloop_channel_status`, `litloop_schools`, `litloop_elsevier_setup`, `litloop_springer_setup`, `litloop_tor`
- **Filing, citations, and diagnostics**: `litloop_zotero_push`, `litloop_citation`, `litloop_config`, `litloop_diagnostics`

## Timeout protection and output trimming

- **Async batch downloads**: for batches that require browser or institutional routes, call `litloop_batch_download(async_mode=true)` to return a `batch_id` immediately, then poll `litloop_batch_status(batch_id)` for live progress and final results without hitting MCP client timeouts.
- **Compact output and time budget**: `litloop_search` and `litloop_deep_search` support `compact` (trimmed fields) and `abstract_chars` (abstract length cap) to keep context lean. `litloop_deep_search` also applies a default `time_budget_s=90` soft budget so long runs don't block the caller.

## Stage 3 CLI commands for macOS, Linux, and CI

On macOS, Linux, or in automated pipelines, run Stage 3 synthesis and two-layer citation auditing directly from the terminal:

```bash
# Extract a traceable comparison matrix from a PDF folder (includes SI files and captions)
litloop synthesize --dir ./papers -q "SiOC aerogel thermal conductivity" --format markdown --out synthesis.md

# Run directly from an existing screening session with a custom JSON schema
litloop synthesize --session your_session_id --schema schema.json --format json --out synthesis.json

# Audit Markdown, LaTeX, or Word (.docx) citations (--strict exits with code 2 on unverified or unsupported items)
litloop check-citations draft.docx --pdf-dir ./papers --strict --out citation-report.md
```
