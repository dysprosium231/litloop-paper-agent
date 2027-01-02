---
title: 模型与内置 Agent
description: 配置内置 Agent 的多服务商预设、分任务选模、思考等级调节与 Token 费用估算。
order: 2
lang: zh
slugName: models-and-agent
---

## 为什么默认使用内置 Agent

LitLoop 是独立桌面文献工作台，新用户默认启用内置 Agent，无需预装外部命令行工具或手动维护 `mcp.json`。内置 Agent 采用混合架构：

- **主对话与检索规划**：与你讨论课题、拆解英文检索词、解释单篇文献，并生成可编辑的动作确认卡。
- **批量并发评分流水线**：按每批 5 篇分片并发（云端 3 路并发，本地 Ollama 1 路并发），每完成一片立即落盘刷新界面，并对漏评文献自动重试。

## 服务商预设

在「设置 → 内置 Agent」里可直接选用 10 家服务商的预设。预设只填入接口地址与推荐模型，不会覆盖已保存的 API Key：

| 服务商 | 协议 | 说明 |
|---|---|---|
| DeepSeek | OpenAI 兼容 | 国内直连稳定，可分开配置规划模型（如 `deepseek-reasoner`、`deepseek-v4-pro`）与评分模型（如 `deepseek-chat`、`deepseek-flash`） |
| 通义千问 | OpenAI 兼容 | 阿里云百炼兼容接口，规划推荐 `qwen-max`，评分推荐 `qwen-turbo`、`qwen-plus` |
| Kimi（Moonshot） | OpenAI 兼容 | 适合长上下文摘要批次 |
| 智谱 GLM | OpenAI 兼容 | `glm-4-flash` 单价低，适合大批量摘要评分 |
| 硅基流动 | OpenAI 兼容 | 聚合 DeepSeek-V3/R1 等开源模型 |
| OpenAI | OpenAI 兼容 | `gpt-4.1`、`gpt-4.1-mini` |
| Anthropic（Claude） | Anthropic 原生 | `claude-sonnet-4-5`、`claude-haiku-4-5` |
| Google Gemini | OpenAI 兼容 | `gemini-2.5-flash`、`gemini-2.5-pro`，支持免费额度，需代理或海外网络 |
| OpenRouter | OpenAI 兼容 | 单一 Key 切换多家模型 |
| 本地 Ollama | OpenAI 兼容 | 本机运行，无需 API Key，数据不出本机 |

## 分任务选模与思考等级

- **规划模型（`plan_model`）**：拆解检索词、挑选种子文献与复杂问答，可选推理能力更强的模型。
- **评分模型（`rate_model`）**：批量阅读摘要并输出四档评分与一句话理由，强制关闭思考模式以提升吞吐并降低开销。
- **对话思考等级**：在 `Ctrl+L` 对话抽屉顶部可随时切换模型与思考深度（关闭、低、中、高），在回复上方可折叠查看思考过程。

## 全文问答、分析归纳与综述草稿

- **单篇与跨篇全文查证**：在 `Ctrl+L` 对话抽屉可定位当前或指定文献的 PDF 原文、图注/表注与补充材料（`read_paper_pdf`），也支持跨篇全文检索（`search_session_pdfs`）与单篇施引/参考文献滚雪球（`find_related_papers`），所有结论均附 `[p.N]` 或 `[Author Year, p.N]` 锚点。
- **对比表抽取与一键引用核查**：桌面端「分析归纳」页支持自定义 Schema 对比表抽取，并可基于已核验表格一键生成带 `[N]` 与 `[p.N]` 坐标的对比小结或 Related Work 草稿，直接送入「引用核查」校验题录真伪与论断支撑度。

## Token 消耗、缓存与参考费用

规划与批量评分默认启用原生 JSON 模式（减少脏格式重试）与提示词前缀缓存。每次规划、评分与对话都会累计输入、输出与缓存命中 Token（`cache_read_tokens`），并在已收录参考单价的模型上展示估算费用（人民币或美元）。
