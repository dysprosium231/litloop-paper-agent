---
title: Models and built-in agent
description: Configure provider presets, split planning and rating models, reasoning effort controls, and token cost estimation.
order: 2
lang: en
slugName: models-and-agent
---

## Hybrid built-in agent architecture

LitLoop uses its built-in agent by default so you can run the workflow without installing an external CLI harness:

- **Conversational planner (`Ctrl+L`)**: discusses criteria, plans queries, answers questions about focused papers, and proposes editable confirmation cards for state-changing actions.
- **Concurrent scoring pipeline**: scores abstracts in chunks of 5 papers (3 workers for cloud APIs, 1 worker for local Ollama), saves each chunk immediately, and retries missing items.

## 9 provider presets

Configure presets under **Settings → Built-in Agent**. Presets fill in the endpoint URL and recommended models without overwriting a saved API key:

| Provider | Protocol | Notes |
|---|---|---|
| DeepSeek | OpenAI-compatible | Supports separate planning (`deepseek-reasoner`, `deepseek-v4-pro`) and rating (`deepseek-chat`, `deepseek-flash`) models |
| Qwen (DashScope) | OpenAI-compatible | `qwen-max` for planning, `qwen-turbo` or `qwen-plus` for rating |
| Kimi (Moonshot) | OpenAI-compatible | Long-context support for large abstract batches |
| Zhipu GLM | OpenAI-compatible | Low-cost `glm-4-flash` for bulk scoring |
| SiliconFlow | OpenAI-compatible | Hosted open-weight models such as DeepSeek-V3 and R1 |
| OpenAI | OpenAI-compatible | `gpt-4.1` and `gpt-4.1-mini` |
| Anthropic (Claude) | Native Messages API | `claude-sonnet-4-5` and `claude-haiku-4-5` |
| OpenRouter | OpenAI-compatible | Single key across multiple model families |
| Local Ollama | OpenAI-compatible | Runs locally without an API key; data stays on your machine |

## Single-paper PDF Q&A and literature synthesis

- **In-drawer full-text grounding (`read_paper_pdf`)**: query any PDF downloaded for the active session (via the desktop app, MCP, or CLI into your save folder) directly in the `Ctrl+L` drawer. The built-in agent locates the most relevant pages and cites `[p.N]` page anchors.
- **Comparison matrix and citation auditing**: the Stage 3 **Synthesis** table extractor (including Supporting Information and figure or table captions) and Layer 2 **Citation checker** claim-support auditor reuse your primary model (`plan_model` or `model`).

## Reasoning controls and cost transparency

Switch active chat models and reasoning effort (`off`, `low`, `medium`, or `high`) directly inside the `Ctrl+L` drawer. Batch abstract scoring forces reasoning off for higher throughput and lower cost. LitLoop tracks input tokens, output tokens, and estimated reference costs for each run.
