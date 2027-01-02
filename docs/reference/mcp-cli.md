# 外部 Agent、MCP 与命令行参考

> LitLoop 桌面端默认使用**内置 Agent** 独立完成全流程，无需安装外部 CLI。本文件面向习惯在 **Claude Code、Codex CLI、WorkBuddy、DeepSeek Harness、Cursor** 等外部客户端或终端脚本中调用 LitLoop 的用户，汇总 MCP（22 个工具）与 CLI 的接入方式及关键参数。
> 项目设计原则见 [CHARTER.md](../dev/CHARTER.md)；配置键全表见 [CONFIG.md](config.md)；下载与机构通道细节见 [DOWNLOAD.md](download-routes.md)。

## 接入 MCP Server

### 方式一：桌面端一键同步（推荐）

装有桌面 app 时，打开 **「设置 → 外部 Agent（可选）」**，程序会自动探测本机已安装的 **Antigravity、Codex（桌面端 / CLI）、Claude Desktop、Cursor、WorkBuddy、DeepSeek Harness、Claude Code**，选择 **「一键配置 MCP 与技能」**（Claude Desktop 为 **「一键配置 MCP」**）即可把 `litloop` MCP 服务与技能同步写入对应客户端的全局配置。

- **仅一键同步 MCP 与技能**：Antigravity、Claude Desktop（同时兼容标准版与 Windows MSIX 商店版）、Cursor，以及无 CLI 的 Codex 桌面端。
- **可同步并作为桌面后台执行器**：Claude Code、WorkBuddy（兼容 `~/.workbuddy-ai` 与 `~/.codebuddy`）、DeepSeek Harness（同步 `desktop` / `headless` 及存在的 `web` profile，重装换路径自动刷新）、Codex CLI。
- **Cherry Studio**：配置存在应用内部数据库里，请在 Cherry Studio 选择 **「设置 → MCP → + 添加 → 从 JSON 导入」**，粘贴下方标准 JSON 片段（桌面端设置页也提供一键复制）。

### 方式二：`uvx` / `pip` 标准接入

已发布在 PyPI（`pip install -U litloop` 或免安装 `uvx litloop run`），在任意 MCP 客户端中添加：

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

### 方式三：从源码部署（`scripts/deploy.py`）

需要跟进开发分支或加装可选依赖时，用 Python 3.11+ 运行标准库部署脚本：

```bash
git clone https://github.com/dysprosium231/litloop-paper-agent.git ~/plugins/litloop-paper-agent
python ~/plugins/litloop-paper-agent/scripts/deploy.py
```

常用参数：`--extras fast,vpnsci,patchright,zotero`（加装可选依赖）、`--with-find`（加装 `scansci-find`）、`--dry-run`（仅预览不修改）、`--clients none`（仅建 `~/.litloop/venv` 不改客户端配置）。仓库同时自带 Codex 插件清单（`.codex-plugin/`）。

### 其他服务模式（HTTP / 轻量 Web 下载页）

```bash
litloop run --mode streamable_http --host 127.0.0.1 --port 8000   # Streamable HTTP MCP，默认仅监听本机
litloop web --port 8080                                           # 浏览器轻量下载界面（127.0.0.1）
```

---

## 22 个 MCP 工具全表

<!-- mcp-tools:start -->
<details open>
<summary><strong>按职责分组的 22 个 MCP 工具</strong></summary>

| 职责分类 | 工具名称（共 22 个） | 说明 |
|---|---|---|
| **检索与深度发现** | `litloop_search` · `litloop_deep_search` · `litloop_find` | 关键词快查、关键词+引用耦合多轮主动学习深度检索、多源系统检索与标识符校验 |
| **筛选与术语表** | `litloop_screening` · `litloop_glossary` | 保存四档相关度与理由、记录纳排决定、中文摘要回填；缩写与同义词全局术语表 |
| **清单解析与队列** | `litloop_parse_list` · `litloop_prepare_queue` | 解析 `.xlsx` / `.csv` / `.bib` / 文本引用清单；校验标识符、嗅探 OA 直链与生成分流队列 |
| **单篇与批量下载** | `litloop_download` · `litloop_batch_download` · `litloop_batch_status` · `litloop_cancel` | 单篇多源竞速、车道调度批量下载（支持 `async_mode=true` 后台异步防超时与进度轮询）、即时取消 |
| **高校与出版商通道** | `litloop_login` · `litloop_channel_status` · `litloop_schools` · `litloop_elsevier_setup` · `litloop_springer_setup` | 144 所内置高校查询、WebVPN / CARSI / EZProxy 登录与测活、Elsevier / Springer TDM API Key 配置 |
| **归档与引文** | `litloop_zotero_push` · `litloop_citation` | 免 API Key 本地写入 Zotero 7（支持缓存 / `file_path` / `.doi_index.json` 三级兜底）；导出 BibTeX / RIS / EndNote / APA |
| **配置、缓存与诊断** | `litloop_config` · `litloop_diagnostics` · `litloop_cache_clear` · `litloop_tor` | 读写 `config.json`、健康/网络/通道自检、清理检索或下载缓存、可选 Tor 代理控制 |

每个工具的详细参数签名由 MCP `tools/list` 自带，完整工作流规范见 [skills/litloop/reference.md](../../skills/litloop/reference.md)。

</details>
<!-- mcp-tools:end -->

---

## 检索、异步批量与防超时要点

### 1. 异步批量下载（避免 MCP 3 分钟硬超时）
外部 Agent 客户端对单次 MCP 工具调用通常有 2–3 分钟超时限制。批量下载 **超过 4 篇**（尤其含需浏览器或学校认证的订阅文献）时：
1. 调用 `litloop_batch_download(identifiers=[...], async_mode=True)`，立即取得 `batch_id`（若 WebVPN 会话已过期会同时返回 `auth_warning`）；
2. 间隔轮询 `litloop_batch_status(batch_id=...)` 查看 `state`（`running` / `done` / `failed` / `interrupted`），每下完一篇都会即时写入本地缓存与 `.doi_index.json`。

### 2. 输出裁剪与时间预算
- **上下文裁剪**：`litloop_search` 与 `litloop_deep_search` 均支持 `compact=True`（剔除 `referenced_works` 等大体积内部字段）和 `abstract_chars=250`（按字符数截断摘要），防止大批量检索撑爆 Agent 上下文窗口。
- **过滤参数**（`litloop_search`，默认均不过滤，被过滤篇数在 `filtered` 字段如实报告）：`year_from` / `year_to`、`max_cas_zone`、`max_cas_sub_zone`、`max_jcr_quartile`、`exclude_warning`、`exclude_retracted`。
- **深度检索兼容与软预算**：`litloop_deep_search(action="rate")` 同时接受中文（`高` / `中` / `低` / `不相关`）与英文别名（`high` / `medium` / `low` / `irrelevant`）；`action="start"` 默认启用 `time_budget_s=90.0` 软时间预算守卫；开放获取配额保护上限集中记录于 [API_LIMITS.md](api-limits.md)。
- **与桌面端共享会话**：外部对话保存的筛选会话会返回 `litloop://session/<session>` 深度链接，点击即可直接唤起桌面 app 查看同一份记录（共享格式见 [APP_DATA.md](../dev/APP_DATA.md)）。

---

## 常用命令行（CLI）速查

```bash
# 检索与下载
litloop search "SiC/Al composite" --year-from 2022 --sort cited
litloop search "carbon cycle" --out queue.txt
litloop get 10.1038/nature12373 --si --md
litloop batch queue.txt --lanes

# 阶段 3：结构化可溯源对比表（自动联合同目录 SI 表格与 PDF 图注，排除伴随 *_SI.pdf）
litloop synthesize --dir ./papers -q "SiOC 陶瓷气凝胶热导率" --format markdown --out table.md
litloop synthesize --session <session_id> --schema schema.json --format json --out table.json

# 阶段 3：两层引用核查（支持 .md / .tex / .txt / .docx；--strict 遇疑似幻觉或不支持论断返回退出码 2）
litloop check-citations draft.docx --pdf-dir ./papers --strict --out citation-report.md

# 环境检查、学校配置与脱敏诊断包
litloop schools 北航
litloop setup 北京航空航天大学
litloop login --login-type webvpn
litloop check
litloop diagnose
```

### 检索离线评测脚本（开发者用）

修改检索或排序逻辑前后，使用 `tests/acceptance/` 测试集对比召回曲线（历史评测数据见 [DECISIONS.md](../dev/decisions/2027.md)）：

```bash
python scripts/eval_deep_search.py <测试集>
python scripts/replay_batching.py ~/.litloop/screening/<会话>.pool.json --judgments tests/acceptance/<测试集>.judgments.json
python scripts/eval_synergy.py
```
