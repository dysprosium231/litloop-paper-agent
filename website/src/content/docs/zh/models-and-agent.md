---
title: 模型与内置 Agent
description: 配置内置 Agent 的多服务商预设、分任务选模、思考等级调节与 Token 费用透明估算。
order: 2
lang: zh
slugName: models-and-agent
---

## 为什么默认使用内置 Agent

LitLoop 是独立桌面文献研究工作台，新用户默认启用内置 Agent，无需预装外部命令行工具或手动维护 `mcp.json`。内置 Agent 采用混合架构：

- **主对话与检索规划**：负责与你沟通课题、拆解英文检索词、解释单篇文献与生成动作确认卡。
- **批量并发评分流水线**：采用确定性分片并发（默认每片 5 篇，云端 3 路并发、本地 Ollama 1 路并发），每完成一片立即落盘刷新界面，并对漏评条目自动重试。

## 支持的服务商与一键预设

在「设置 → 内置 Agent」中，提供 9 家常见服务商的一键预设（一键填入接口地址与推荐模型，不会覆盖已保存的 API Key）：

| 服务商 | 协议 | 说明 |
|---|---|---|
| DeepSeek | OpenAI 兼容 | 国内直连稳定，支持规划模型（如 `deepseek-reasoner` / `deepseek-v4-pro`）与打分模型（如 `deepseek-chat` / `deepseek-flash`）分模 |
| 通义千问 | OpenAI 兼容 | 阿里云百炼兼容接口，规划推荐 `qwen-max`，评分推荐 `qwen-turbo` / `qwen-plus` |
| Kimi (Moonshot) | OpenAI 兼容 | 长文本上下文支持良好 |
| 智谱 GLM | OpenAI 兼容 | `glm-4-flash` 成本极低，适合大批量摘要评分 |
| 硅基流动 | OpenAI 兼容 | 聚合 DeepSeek-V3/R1 等开源模型 |
| OpenAI | OpenAI 兼容 | `gpt-4.1` / `gpt-4.1-mini` |
| Anthropic (Claude) | Anthropic 原生 | `claude-sonnet-4-5` / `claude-haiku-4-5` |
| OpenRouter | OpenAI 兼容 | 单一 Key 切换多家模型 |
| 本地 Ollama | OpenAI 兼容 | 本机运行，无需 API Key，数据不出本机 |

## 分任务选模与思考等级

- **规划模型（`plan_model`）**：用于拆解检索词、挑选种子文献与复杂问答，可使用推理能力更强的模型。
- **评分模型（`rate_model`）**：用于批量阅读摘要并输出四档评分与一句话理由，强制关闭思考模式以提高吞吐并降低开销。
- **对话思考等级**：在 `Ctrl+L` 对话抽屉顶部可随时切换模型与思考深度（关闭 / 低 / 中 / 高），并在助手气泡上方可折叠查看思考过程。

## 单篇 PDF 原文问答与分析归纳

- **对话栏单篇原文定位（`read_paper_pdf`）**：当前检索会话下已下载到本地保存位置的 PDF（无论由桌面端、MCP 还是 CLI 下载），均可在 `Ctrl+L` 对话抽屉直接追问实验细节或特定数值，内置 Agent 会自动定位最相关页并附带 `[p.N]` 页码锚点作答。
- **对比表抽取与引用核查**：桌面端「分析归纳」页的自定义 Schema 对比表抽取（含补充材料与图注联合抽取）及「引用核查」第 2 层论断支撑度审查，统一复用此处配置的主模型（`plan_model` / `model`）。

## Token 消耗与参考费用

每次规划、检索评分与对话都会累计输入/输出 Token，并在已收录参考单价的模型上展示估算费用（单位为人民币或美元），方便在研究过程中掌握成本。
