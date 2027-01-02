---
title: 外部 Agent 与 MCP 联动
description: 在 Claude Code、Codex CLI、WorkBuddy 或 DeepSeek Harness 中接入 LitLoop 的 22 个 MCP 工具。
order: 6
lang: zh
slugName: external-agents-mcp
---

## 自动探测与同步配置

除内置 Agent 外，LitLoop 保留完整的 MCP Server（22 个工具）与 CLI 接口，适合习惯在终端 Agent 中工作的用户。

在桌面端「设置 → 外部 Agent（可选）」中，LitLoop 会自动探测本机已安装的以下客户端：

- **Antigravity**（`~/.gemini/config/mcp_config.json` 与 `skills/litloop/`，仅一键同步）
- **Codex（桌面端与 CLI）**（`~/.codex/config.toml`、`~/.agents/skills/litloop/` 与 `~/.codex/skills/litloop/`，默认写 `tool_timeout_sec = 300`）
- **Claude Desktop**（`claude_desktop_config.json`，含 Windows MSIX 商店版路径，仅一键同步）
- **Cursor**（`~/.cursor/mcp.json` 与 `~/.cursor/skills/litloop/`，仅一键同步）
- **WorkBuddy**（兼容 `~/.workbuddy-ai/` 与 `~/.codebuddy/`）
- **DeepSeek Harness**（`desktop`、`headless` 及已存在的 `web` profile）
- **Claude Code**（`~/.claude.json` 与 `~/.claude/skills/litloop/`）
- **自定义命令行**

选择「一键配置 MCP 与技能」，即可将 `litloop` MCP 配置与技能说明同步写入对应客户端的全局配置。Cherry Studio 用户在「设置 → MCP → + 添加 → 从 JSON 导入」中粘贴下方标准 JSON 即可。

## 手动接入 MCP Server

通过 `uvx` 或已安装的 `litloop` 命令启动 stdio MCP Server：

```json
{
  "mcpServers": {
    "litloop": {
      "command": "uvx",
      "args": ["litloop", "run"]
    }
  }
}
```

## 22 个 MCP 工具概览

| 分类 | 工具 |
|---|---|
| 检索与筛选 | `litloop_search`、`litloop_deep_search`、`litloop_screening`、`litloop_find`、`litloop_glossary` |
| 下载与队列 | `litloop_download`、`litloop_batch_download`、`litloop_batch_status`、`litloop_prepare_queue`、`litloop_parse_list`、`litloop_cancel`、`litloop_cache_clear` |
| 学校认证与通道 | `litloop_login`、`litloop_channel_status`、`litloop_schools`、`litloop_elsevier_setup`、`litloop_springer_setup`、`litloop_tor` |
| 归档、引用与诊断 | `litloop_zotero_push`、`litloop_citation`、`litloop_config`、`litloop_diagnostics` |

## 防超时与输出裁剪参数

- **异步批量下载**：批量下载需要浏览器或学校认证的文献时，调用 `litloop_batch_download(async_mode=true)` 立即返回 `batch_id`，再轮询 `litloop_batch_status(batch_id)` 查看实时进度与完成结果，避免外部 Agent 客户端触发 MCP 调用超时。
- **输出裁剪与时间预算**：`litloop_search` 与 `litloop_deep_search` 可用 `compact`（精简返回字段）和 `abstract_chars`（按字符数截断摘要）控制上下文开销；`litloop_deep_search` 默认内置 `time_budget_s=90` 软时间预算，防止长耗时检索阻塞调用。

## 命令行（CLI）分析归纳与引用核查

在 macOS、Linux 或自动化脚本中，也可直接通过命令行运行阶段 3 的结构化对比表抽取与两层引用核查：

```bash
# 从本地 PDF 目录（自动联合抽取同目录 SI 表格与图注）生成可溯源对比表
litloop synthesize --dir ./papers -q "SiOC 陶瓷气凝胶热导率" --format markdown --out synthesis.md

# 基于已有筛选会话与自定义列定义抽取 JSON（含逐字原文摘录与页码校验）
litloop synthesize --session your_session_id --schema schema.json --format json --out synthesis.json

# 核查 Markdown、LaTeX 与 Word（.docx）手稿引用（--strict 在发现疑似幻觉或不支持论断时返回退出码 2）
litloop check-citations draft.docx --pdf-dir ./papers --strict --out citation-report.md
```
