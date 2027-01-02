简体中文 · [English](README.en.md)

<div align="center">
  <img src="assets/brand/litloop-icon.png" width="80" alt="LitLoop" />
  <h1>LitLoop</h1>
  <p><strong>内置 AI Agent 的独立桌面文献工作台</strong><br />检索、筛选、下载、Zotero 归档、分析归纳与引用核查一体完成（可选联动外部 Agent / MCP）</p>

  <a href="https://pypi.org/project/litloop/"><img alt="PyPI" src="https://img.shields.io/pypi/v/litloop?style=flat-square" /></a>
  <a href="./LICENSE"><img alt="License" src="https://img.shields.io/badge/license-Apache--2.0-0F766E?style=flat-square" /></a>
  <a href="https://modelcontextprotocol.io"><img alt="MCP" src="https://img.shields.io/badge/MCP-22%20tools-111827?style=flat-square" /></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square" />

  <br />
  <br />

  [官网](https://litloop.net/) · [下载](https://litloop.net/download/) · [在线文档](https://litloop.net/docs/getting-started/) · [界面预览](#界面预览) · [快速开始](#快速开始) · [MCP 与 CLI](#python--mcp--外部-agent) · [文档导航](#文档导航) · [更新日志](CHANGELOG.md)
</div>

> **开发中 · 独立工具。** 桌面端内置 Agent 支持 Anthropic / OpenAI 兼容接口（DeepSeek、通义千问、Claude、Ollama 等），无需安装外部 CLI 即可走完文献研究全流程；同时保留 22 个 MCP 工具与 CLI 供外部 Agent 联动。
>
> LitLoop 是 [Rimagination/scansci-pdf](https://github.com/Rimagination/scansci-pdf)（Apache-2.0）的独立衍生项目，由 [dysprosium231](https://github.com/dysprosium231) 维护，与原作者无隶属关系；主要改动见 [NOTICE](NOTICE)。

## 界面预览

| 筛选：Agent 评分与理由，你来拍板 | 下载：待下载队列，逐篇显示进度 |
|:---:|:---:|
| ![筛选](assets/screenshots/screening.png) | ![下载](assets/screenshots/downloads.png) |
| **Zotero：按批次推送到分类** | **设置：每组配置均可检测** |
| ![Zotero](assets/screenshots/zotero.png) | ![设置](assets/screenshots/settings.png) |

## 核心能力

| 环节 | 说明 |
|---|---|
| **快速与深度检索** | 对接 OpenAlex、Crossref、Semantic Scholar；保护斜杠复合词（如 `SiC/Al`），按术语表自动展开缩写、英美拼写与元素符号；深度检索结合关键词与共同引用建池、跨预印本去重、持续主动学习重排与多分支探索槽位，并支持定期追踪 |
| **AI 辅助筛选** | 逐篇给出 `高 / 中 / 低 / 不相关` 评分与理由，支持中文摘要翻译、快捷键批量操作、`Ctrl+Z` 撤销、排除理由统计（PRISMA 流程）、双人盲评与 Cohen's κ 仲裁 |
| **多通道全文下载** | 按「开放获取 → 出版商官网（约 30 家专用策略）→ 学校认证（100+ 所高校 WebVPN / CARSI / EZProxy）」依次尝试；文件统一命名 `作者年份_标题_DOI.pdf` 并校验真伪，预印本标注 `_preprint` |
| **Zotero 归档** | 免 API Key 本地写入 Zotero 7，按下载批次推送到分类、自动复用已有条目，并支持空附件检查与补挂 |
| **分析归纳与引用核查** | 按自定义 JSON Schema 联合正文 PDF、补充材料（`.xlsx`/`.docx`/`.pdf`）与图表题注生成可溯源对比表（点单元格高亮原 PDF 页码）；对 Markdown / LaTeX / Word `.docx` 草稿执行题录真伪与论断支撑度两层核查 |

在任意页面按 `Ctrl+L` 可呼出内置 AI 助手悬浮窗，支持流式对话、动作确认卡与单篇 PDF 定位问答（`read_paper_pdf`）。

- **你来拍板。** Agent 只提供评分与理由，你的判断始终覆盖 Agent；
- **登录在你自己的浏览器。** 学校账号与人机验证均由你亲自操作，LitLoop 不保存密码、不绕过验证；
- **数据留在本机。** 记录、设置与 PDF 均保存在 `~/.litloop/` 与自选目录，无遥测；边界详见 [PRIVACY.md](PRIVACY.md)。

## 快速开始

### 桌面安装包（推荐）

前往 [GitHub Releases](https://github.com/dysprosium231/litloop-paper-agent/releases/latest) 下载 Windows 安装包（**NSIS** `*-setup.exe` 或 **MSI** `*.msi`，均内置 Python 运行时，开箱即用）：

- 首次打开会进入 8 步引导，填入模型接口、OpenAlex Key 与联系邮箱即可开始（不填也可先用 Crossref 试跑快速检索）；
- **提示**：当前安装包未做代码签名（原因与计划见 [docs/SIGNING.md](docs/dev/release/SIGNING.md)），首次启动若出现 SmartScreen 拦截，选择「更多信息 → 仍要运行」；应用内更新已启用 Ed25519 签名校验。

### Python / MCP / 外部 Agent

已发布至 PyPI（需要 Python 3.11+）：

```bash
pip install litloop
```

在 Claude Desktop、Cursor、Codex 等 MCP 客户端中配置（`uvx` 免安装运行，共 22 个工具）：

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

常用命令行速查：

```bash
litloop search "SiC/Al composite" --year-from 2022 --sort cited   # 快速检索
litloop get 10.1038/nature12373                                   # 下载单篇
litloop batch queue.txt --lanes                                   # 批量下载（车道调度）
litloop synthesize --dir ./papers -q "SiOC aerogels" -o table.md  # 可溯源对比表
litloop check-citations draft.docx --strict                       # 两层引用核查
litloop check                                                     # 检查依赖与运行环境
```

> 使用桌面端时，也可在「设置 → 外部 Agent」中一键同步 MCP 配置与技能文档。

<details>
<summary><strong>从源码运行或本地打包</strong></summary>

依赖：Python 3.11+、Git、Node.js、Rust（Windows 需 MSVC 工具链）。

```bash
cd app
npm install
npm run tauri dev
```

本地生成 Windows NSIS / MSI 安装包：

```bash
python scripts/build_release.py --bundle
```

桌面端开发说明与调试细节见 [app/README.md](app/README.md)。

</details>

## 文档导航

普通用户的分步教程见 [在线文档（litloop.net/docs）](https://litloop.net/docs/getting-started/)；仓库内完整四层文档边界与脚本索引见 [docs/README.md](docs/README.md)。

| 文档 | 内容 |
|---|---|
| [docs/DOWNLOAD.md](docs/reference/download-routes.md) | 下载分层、高校认证、TUN 代理直连规则、出版商路由表与排障 |
| [docs/AGENT.md](docs/reference/mcp-cli.md) | 外部 Agent / MCP 接入、22 个工具全表、异步批量防超时与 CLI 速查 |
| [docs/CONFIG.md](docs/reference/config.md) | `~/.litloop/config.json` 配置键全表与默认值 |
| [docs/API_LIMITS.md](docs/reference/api-limits.md) | 各外部接口官方限额（含核对日期）与节奏控制 |
| [PRIVACY.md](PRIVACY.md) | 本地存储、联网触发边界与日志/诊断包脱敏说明 |
| [CHARTER.md](docs/dev/CHARTER.md) · [TODO.md](docs/dev/TODO.md) · [docs/DECISIONS.md](docs/dev/decisions/2027.md) | 目标与验收标准 · 活跃进度与待办 · 决策与实验记录 |
| [CHANGELOG.md](CHANGELOG.md) | 各版本更新日志 |

## 致谢与许可证

- 基于 [Rimagination/scansci-pdf](https://github.com/Rimagination/scansci-pdf)（Apache-2.0）开发；原项目参考过 [FlareSolverr](https://github.com/FlareSolverr/FlareSolverr)、[ref-downloader](https://github.com/ltczding-gif/ref-downloader)、[paper-fetch-skill](https://github.com/Dictation354/paper-fetch-skill)、[paper-fetcher](https://github.com/fermionoid/paper-fetcher) 与 [cloakbrowser](https://github.com/CloakHQ/CloakBrowser)，原项目贡献者 [annsyun](https://github.com/annsyun) 实现了 SAGE 中国站机构通道（[#58](https://github.com/Rimagination/scansci-pdf/pull/58)）。
- 检索与撤稿数据来自 [OpenAlex](https://openalex.org)、[Semantic Scholar](https://www.semanticscholar.org)、[Crossref](https://www.crossref.org) 与 [Retraction Watch](https://retractionwatch.com)。
- 采用 [Apache License 2.0](LICENSE) 开源；原项目版权声明保留在 `LICENSE` 与 [NOTICE](NOTICE) 中，仓库内为纯 Python 实现（不含原项目预编译扩展）。
