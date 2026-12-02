---
title: Getting Started
description: Install the Windows desktop app, walk through first-run onboarding, and complete your first search, screening, and download.
order: 1
lang: en
slugName: getting-started
---

## Install LitLoop

Download the Windows 10/11 (64-bit) desktop installer from the [Download page](/en/download):

- **NSIS Installer (`*_x64-setup.exe`, Recommended)**: straightforward setup for personal machines.
- **MSI Installer (`*_x64_zh-CN.msi`)**: supports custom install directories and in-place upgrades.

> Installers are currently unsigned. If Windows SmartScreen warns on first launch, choose **More info → Run anyway**.

On macOS and Linux, install the CLI and MCP server via Python 3.11+:

```bash
pip install -U litloop
```

## First-Run Onboarding

When you open LitLoop for the first time, the guided onboarding walks through each group (every step has a **Test** button and can be skipped or revisited later in **Settings**):

1. **Built-in Agent Model**: pick one of 9 provider presets (DeepSeek, Qwen, Kimi, Zhipu GLM, SiliconFlow, OpenAI, Anthropic, OpenRouter, or local Ollama), paste your API key, and verify tool calling.
2. **Search API Keys**: add a free OpenAlex API key (raises daily budget from ~1,000 to 10,000 credits) and contact email; optionally add Elsevier / Springer keys for abstract enrichment.
3. **Translation & Screening**: choose automatic abstract translation scope and provider.
4. **Downloads**: select your PDF output folder and file naming format.
5. **Network & Routing**: toggle campus network mode and run the 15-site academic route benchmark to generate `host_proxy_hosts` recommendations.
6. **University Auth**: pick your university WebVPN or enable CARSI / EZProxy.
7. **Zotero 7**: install isolated `zotero-mcp` in one click and authorize local writes.
8. **External Agents (Optional)**: sync MCP config to Claude Code, Codex CLI, WorkBuddy, or DeepSeek Harness.

## Your First Run

1. Open **Screening** and click **New search**.
2. Enter your research question and inclusion criteria, preview and edit the generated English queries.
3. Review scored results using keyboard shortcuts: `↑`/`↓` to navigate, `1`–`4` to override relevance, and `Space` to queue for download.
4. Switch to **Downloads** and click **Download all**. Amber banners alert you whenever campus login or captcha verification is needed.
5. Open **Zotero** to push completed batches into a local Zotero 7 collection.
