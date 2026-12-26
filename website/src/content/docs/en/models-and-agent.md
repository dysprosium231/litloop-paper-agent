---
title: Models & Built-in Agent
description: Configure provider presets, split planning/rating models, reasoning effort controls, and token cost estimation.
order: 2
lang: en
slugName: models-and-agent
---

## Hybrid Built-in Agent Architecture

LitLoop defaults to its built-in Agent so researchers can run the entire workflow without installing an external CLI harness:

- **Conversational Planner (`Ctrl+L`)**: discusses criteria, plans queries, answers questions on focused papers, and proposes editable confirmation cards for state-changing actions.
- **Concurrent Scoring Pipeline**: scores abstracts deterministically in chunks of 5 papers (3 workers for cloud APIs, 1 worker for local Ollama), persists each chunk immediately, and retries missing items.

## 9 One-Click Provider Presets

Configure under **Settings → Built-in Agent**:

| Provider | Protocol | Notes |
|---|---|---|
| DeepSeek | OpenAI-compatible | Supports separate planning (`deepseek-reasoner` / `deepseek-v4-pro`) and rating (`deepseek-chat` / `deepseek-flash`) models |
| Qwen (DashScope) | OpenAI-compatible | `qwen-max` for planning, `qwen-turbo` / `qwen-plus` for rating |
| Kimi (Moonshot) | OpenAI-compatible | Long-context support for large abstract batches |
| Zhipu GLM | OpenAI-compatible | Low-cost `glm-4-flash` for bulk scoring |
| SiliconFlow | OpenAI-compatible | Hosted open-weight models (DeepSeek-V3/R1, etc.) |
| OpenAI | OpenAI-compatible | `gpt-4.1` and `gpt-4.1-mini` |
| Anthropic (Claude) | Native Messages API | `claude-sonnet-4-5` and `claude-haiku-4-5` |
| OpenRouter | OpenAI-compatible | Single key across multiple model families |
| Local Ollama | OpenAI-compatible | Runs locally without an API key; data stays on your machine |

## Single-Paper PDF Q&A & Literature Synthesis

- **In-Drawer Full-Text Grounding (`read_paper_pdf`)**: any PDF downloaded for the active session (via the desktop app, MCP, or CLI into your save folder) can be queried directly in the `Ctrl+L` drawer; the built-in Agent locates the most relevant pages and answers with `[p.N]` page anchors.
- **Comparison Matrix & Citation Auditing**: the Stage 3 **Synthesis** table extractor (including Supporting Information and figure/table captions) and Layer 2 **Citation Checker** claim-support auditor reuse your configured primary model (`plan_model` / `model`).

## Reasoning Controls & Cost Transparency

You can switch active chat models and reasoning effort (`off` / `low` / `medium` / `high`) directly inside the `Ctrl+L` drawer. Batch abstract scoring forces reasoning off for speed and lower cost. Input/output tokens and estimated reference costs are tracked per run.
