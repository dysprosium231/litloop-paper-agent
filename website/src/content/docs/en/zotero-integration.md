---
title: Zotero 7 Integration
description: One-click isolated zotero-mcp setup, keyless local write authorization, batch filing, and attachment health checks.
order: 5
lang: en
slugName: zotero-integration
---

## One-Click Isolated `zotero-mcp` Setup

LitLoop files PDFs into Zotero 7 through `zotero-mcp`. Under **Settings → Optional Components** (or the banner on the **Zotero** screen), click **Install Zotero Bridge (`zotero-mcp`)**. LitLoop installs `zotero-mcp-server` into an isolated folder (`<data_dir>/components/zotero_mcp`) without touching your system Python environment.

## Local Write Authorization (No API Key Needed)

1. Open Zotero 7 on your machine.
2. On LitLoop's **Zotero** screen, click **Authorize local writes**.
3. Approve the permission dialog shown inside Zotero 7.

## Batch Filing & Attachment Repair

- **Push Queue**: select any completed download job and target collection (missing collections are created automatically). Existing DOIs in your library are reused without duplicates.
- **Attachment Health Check**: scan any Zotero collection for missing or empty PDF attachments, re-attach local PDFs in one click, or queue missing papers for download.
