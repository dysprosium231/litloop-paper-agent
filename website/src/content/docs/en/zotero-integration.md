---
title: Zotero 7 integration
description: Isolated zotero-mcp setup, keyless local write authorization, batch filing, and attachment health checks.
order: 5
lang: en
slugName: zotero-integration
---

## Isolated `zotero-mcp` setup

LitLoop files PDFs into Zotero 7 through `zotero-mcp`. Under **Settings → Optional Components** (or the banner on the **Zotero** screen), select **Install Zotero Bridge (`zotero-mcp`)**. LitLoop installs `zotero-mcp-server` into an isolated folder (`data_dir/components/zotero_mcp`) without touching your system Python environment.

## Local write authorization without an API key

1. Open Zotero 7 on your machine.
2. On LitLoop's **Zotero** screen, select **Authorize local writes**.
3. Approve the permission dialog shown inside Zotero 7.

## Batch filing and attachment repair

- **Push queue**: select a completed download job and target collection (LitLoop creates missing collections automatically). LitLoop reuses existing DOIs in your library without creating duplicates.
- **Attachment health check**: scan any Zotero collection for missing or empty PDF attachments, re-attach local PDFs, or queue missing papers for download.
