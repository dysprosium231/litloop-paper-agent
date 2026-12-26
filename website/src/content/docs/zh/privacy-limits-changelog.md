---
title: 隐私、接口额度与更新日志
description: 了解本地数据存储位置、外部请求清单、主要学术数据库官方限额与近期版本更新记录。
order: 7
lang: zh
slugName: privacy-limits-changelog
---

## 隐私与本地存储

LitLoop 是纯本地运行的软件，**没有账号系统，不上报遥测，不收集使用统计**。

- **本地数据目录**：所有配置（`config.json`）、SQLite 筛选与对话记录、下载历史、术语表、日志与缓存均保存在 `~/.litloop/`；删除该目录即可清除全部本地数据。
- **下载文件**：PDF 保存在你指定的输出目录。
- **网络请求边界**：仅在你主动发起检索、下载、翻译、对话或检查更新时，直接从你的本机向对应学术接口或你配置的模型接口发请求，不经过任何中转服务器。
- **默认关闭项**：Sci-Hub、LibGen 与 Tor 默认关闭，仅在用户主动开启时启用。

## 主要外部接口官方限额（节选）

| 服务 | 免费 / 默认限额 | 配置项与说明 |
|---|---|---|
| OpenAlex | 无 Key 约 1000 积分/日；免费 Key 10000 积分/日（UTC 零点重置） | `openalex_api_key`；列表/过滤 1 积分，关键词检索 10 积分，内容下载 100 积分 |
| Elsevier (Scopus / ScienceDirect) | 摘要 10,000 次/周（9 次/秒）；全文 50,000 次/周（10 次/秒） | `elsevier_api_key`；遇 403 无全文权限时自动避让 30 天（仅存 Key 哈希前缀） |
| Crossref | 免费开放；填写联系邮箱进入 Polite Pool（更高并发） | `email` |
| Semantic Scholar | 无 Key 共享限流；可配个人 Key 提升稳定性 | 环境变量 `SEMANTIC_SCHOLAR_API_KEY` |

完整核对记录与来源链接请参阅主仓库 [docs/API_LIMITS.md](https://github.com/dysprosium231/litloop-paper-agent/blob/main/docs/API_LIMITS.md)。

## 近期更新日志

### v1.19.0 预备（Unreleased）
- **阶段 3「分析归纳」与交互式溯源查看器**：支持自定义 JSON Schema 对比表抽取、单元格级逐字引文溯源（右侧抽屉定位高亮原 PDF 页码）、补充材料（SI：`.xlsx` / `.docx` / `.pdf` / `.csv` / `.tsv` 坐标锚点，带解压体积上限安全防护）与 PDF 图注 / 表注联合抽取，以及对话栏只读工具 `read_paper_pdf` 单篇原文页问答。
- **两层「引用核查」（含 Word `.docx` 导入）**：支持 Markdown / LaTeX / BibTeX / `.docx` 手稿导入，第 1 层核验 Crossref / OpenAlex 题录真伪与元数据偏差，第 2 层绑定当前会话本地 PDF 审查论断支撑度并做逐字摘录校验。
- **第 22 个 MCP 工具 `litloop_batch_status` 与异步批量下载**：`litloop_batch_download(async_mode=true)` 后台执行并持久化进度至 `mcp_batches/<batch_id>.json`（服务重启后遗留 `running` 状态自动修正为 `interrupted`），彻底规避 MCP 3 分钟同步超时。
- **批量下载与检索高压稳定性**：快车道逐篇即时落盘缓存与原子化 `.doi_index.json`、`litloop_zotero_push` 三级兜底查找、WebVPN 失效预警（`auth_warning`）、210s 浏览器槽位看门狗、OpenAIRE / DOAJ ≤5s 短超时、Elsevier Gold OA `/pdfft` 直链推导、`SiC/Al` 斜杠复合词短语保护、跨预印本二次去重、英文 `relevance` 枚举兼容、`time_budget_s=90` 软时间预算守卫以及 `compact` / `abstract_chars` 输出裁剪。

### v1.18.5（2026-11-23）
- 多 Harness（Claude Code / WorkBuddy / DeepSeek Harness / Codex CLI / 内置 Agent）自动探测与一键同步 MCP 配置。
- 深度检索支持原对话续接（`--resume` / `--session-id` / `exec resume`）与对话详情透明展开。
- 深度检索建池消除重复术语展开，关键词请求减少 50%–67%；优化 MSI 中文安装向导背景与 TUN 代理 `curl` 回退。

### 主干最新进展（v1.18.5 之后）
- 默认后端切换为内置 Agent，上线 9 家服务商一键预设、5×3 并发评分流水线、Token 费用估算与 `Ctrl+L` 悬浮对话抽屉（含模型与思考等级切换、动作确认卡）。
- 新增 15 站学术分流测速、系统根证书信任（`truststore`）、`zotero-mcp` 一键隔离安装、系统综述复现存档与双人盲评（Cohen's κ）、定期追踪并回评分，以及 Tauri v2 签名自动更新框架。

完整变更请查阅主仓库 [CHANGELOG.md](https://github.com/dysprosium231/litloop-paper-agent/blob/main/CHANGELOG.md)。
