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

## 10 provider presets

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
| Google Gemini | OpenAI-compatible | `gemini-2.5-flash` and `gemini-2.5-pro`; generous free tier (proxy or overseas network may be required) |
| OpenRouter | OpenAI-compatible | Single key across multiple model families |
| Local Ollama | OpenAI-compatible | Runs locally without an API key; data stays on your machine |

## Full-text Q&A, synthesis, and review drafting

- **Single- and cross-paper grounding**: query PDF text, figure/table captions, and Supporting Information (`read_paper_pdf`), search across downloaded PDFs in the active session (`search_session_pdfs`), or run single-paper citation snowballing (`find_related_papers`) directly inside the `Ctrl+L` drawer with `[p.N]` or `[Author Year, p.N]` anchors.
- **Comparison matrix to citation check**: generate a traceable comparison summary or Related Work draft (with `[N]` citations and `[p.N]` coordinates) from the Stage 3 **Synthesis** table and hand it off to the **Citation checker** in one click.

## Reasoning controls, caching, and cost transparency

Switch active chat models and reasoning effort (`off`, `low`, `medium`, or `high`) directly inside the `Ctrl+L` drawer. Planning and batch scoring use native JSON mode and prompt prefix caching (`cache_read_tokens`) to cut retries and token spend. LitLoop tracks input tokens, output tokens, cache hits, and estimated reference costs for each run.
