---
title: Getting started
description: Install the Windows desktop app, complete first-run onboarding, and run your first search, screening, and download.
order: 1
lang: en
slugName: getting-started
---

## Install LitLoop

Download the Windows 10 and 11 (64-bit) desktop installer from the [Download page](/en/download):

- **NSIS installer (`*_x64-setup.exe`, recommended)**: installs with default settings for personal machines.
- **MSI installer (`*_x64_zh-CN.msi`)**: supports custom install directories and in-place upgrades.

> Installers are currently unsigned. If Windows SmartScreen warns on first launch, select **More info → Run anyway**.

On macOS and Linux, install the CLI and MCP server with Python 3.11 or newer:

```bash
pip install -U litloop
```

## First-run onboarding

When you open LitLoop for the first time, onboarding walks through each group. Every step has a **Test** button and can be skipped or updated later in **Settings**:

1. **Built-in agent model**: pick one of 9 provider presets (DeepSeek, Qwen, Kimi, Zhipu GLM, SiliconFlow, OpenAI, Anthropic, OpenRouter, or local Ollama), paste your API key, and verify tool calling.
2. **Search API keys**: add a free OpenAlex API key (raises the daily budget from about 1,000 to 10,000 credits) and contact email; optionally add Elsevier and Springer Nature keys for abstract enrichment.
3. **Translation and screening**: choose automatic abstract translation scope and provider.
4. **Downloads**: select your PDF output folder and file naming format.
5. **Network and routing**: toggle campus network mode and run the 15-site academic route benchmark to generate `host_proxy_hosts` recommendations.
6. **University auth**: pick your university WebVPN, or enable CARSI or EZProxy.
7. **Zotero 7**: install isolated `zotero-mcp` and authorize local writes.
8. **External agents (optional)**: sync MCP config to Claude Code, Codex CLI, WorkBuddy, or DeepSeek Harness.

## Run your first search

1. Open **Screening** and select **New search**.
2. Enter your research question and inclusion criteria, then preview and edit the generated English queries.
3. Review scored results with keyboard shortcuts: `↑`/`↓` to navigate, `1`–`4` to override relevance, and `Space` to queue for download.
4. Switch to **Downloads** and select **Download all**. Amber banners appear whenever campus login or captcha verification is needed.
5. Open **Zotero** to push completed batches into a local Zotero 7 collection.
