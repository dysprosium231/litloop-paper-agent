# 更新日志

## [Unreleased]（v1.19.0 预备）

### 新增功能

- **阶段 3「分析归纳」与交互式溯源查看器（桌面端 + `litloop synthesize` CLI）**：新增桌面端「分析归纳」页与 CLI 命令 `litloop synthesize`（支持 `--session` / `--dir` / PDF 路径、自定义 `--schema`、自动排除伴随 SI PDF 防止重复抽取），支持单元格级逐字引文溯源（点击单元格在右侧抽屉高亮原 PDF 页码，展示补充材料与图表徽标）、Markdown / CSV / JSON 导出，以及对话栏只读工具 `read_paper_pdf` 单篇原文页定位问答；自动兼容由桌面端、MCP 或 CLI 下载至保存位置的本地 PDF（含 DOI 与 arXiv 编号双向映射）。
- **补充材料（SI）与 PDF 图注 / 表注联合抽取**：新增 `extractors/si_parser.py`（`.xlsx` / `.docx` / `.pdf` / `.csv` / `.tsv` 坐标锚点解析、自动发现与解压字节安全上限防护）与 `extractors/figure_captions.py`（中英文图注 / 表注抽取），自动并入对比表抽取上下文。
- **两层「引用核查」（Citation Checker，含 Word `.docx` 导入、示例草稿与 CLI）**：新增 `citations/checker.py`、桌面端「引用核查」面板及 CLI 命令 `litloop check-citations`（支持 `.md` / `.tex` / `.docx`、`--bib`、`--session`、`--pdf-dir`、`--format` 与 `--strict`），第 1 层校验 Crossref/OpenAlex 题录真伪与元数据偏差，第 2 层绑定本地 PDF 审查论断支撑度并做逐字摘录校验（含解压体积安全上限防护）。
- **第 22 个 MCP 工具 `litloop_batch_status` 与异步批量下载**：`litloop_batch_download` 支持 `async_mode=true` 后台执行并持久化进度至 `mcp_batches/<batch_id>.json`（进程重启后遗留 `running` 记录自动修正为 `interrupted`），配合 `litloop_batch_status(batch_id)` 轮询彻底规避 MCP 3 分钟同步超时。
- **Tauri v2 应用内自动更新与持久化轮转日志**：接入 `tauri-plugin-updater` / `tauri-plugin-process` 与 Ed25519 签名公钥；日志支持 5 MB × 5 轮转与凭据脱敏，诊断包自动包含持久化日志。
- **学术站点分流测速与一键隔离安装 `zotero-mcp`**：网络设置与首次引导内置 15 站直连/代理测速与 `host_proxy_hosts` 动态推荐；接入 `truststore` 信任操作系统根证书；支持在「可选组件 / Zotero」一键隔离安装 `zotero-mcp`。
- **定期追踪并回评分与系统综述双人盲评仲裁**：追踪检查抓到的新文献支持一键并回原筛选会话并评分；历史页支持复现存档、导出盲评包、导入双人对比计算 Cohen's κ 与分歧仲裁。

### 改进与修复

- **批量下载与高压稳定性（来自 42 篇实测反馈）**：快车道下载逐篇即时写入缓存与原子化 `.doi_index.json`；`litloop_zotero_push` 新增 `file_path` 与 `.doi_index.json` 兜底查找；`download_results.json` 改为按批次单独归档并按 DOI 增量合并（保留既有成功记录）；`in_progress` 附带 `delegated_to_active_task`；新增 210s 浏览器槽位单篇看门狗与 WebVPN 失效启动前预警（`auth_warning`）；OpenAIRE / DOAJ 探测超时收紧至 ≤5s；OpenAlex / Unpaywall 补充 Gold OA ScienceDirect `/pdfft` 直链推导。
- **检索精度、枚举兼容与防截断**：`quick.py` 自动对 `SiC/Al` 等未加引号斜杠复合词加双引号保护；`deep.py` 新增跨预印本二次去重、`rate()` 英文 `relevance` 别名映射（`high`/`medium`/`low`/`irrelevant`）及 `time_budget_s=90.0` 软时间预算守卫；`litloop_search` / `litloop_deep_search` 新增 `compact` / `abstract_chars` 输出裁剪参数。
- **桌面端引导与交互优化**：完成第 1–3 批实测发现的 50+ 项体验修复（宽屏布局、DeepSeek 新预设与思考等级切换、密钥直显输入框、悬浮 AI 助手窗、短清单按篇流水线推进、Windows `agent_runner._kill` 兜底回退）。

## v1.18.5 (2026-11-23)

### 新增功能

- **多 Harness 自动探测与主动选择**：桌面端「设置 → Agent」（及首次引导）自动探测本机安装的 **Claude Code**、**WorkBuddy**（内置 `@genie/agent-cli`，以 `ELECTRON_RUN_AS_NODE=1` 免外部 Node.js 驱动）、**DeepSeek Harness**（`dsh --profile headless --json`）、**Codex CLI** 与 **内置 Agent**，支持可视化卡片一键选用，普通用户无需手填长串命令行参数。
- **MCP 与技能自动注入及一键全局同步**：从桌面端后台启动外部 Harness 时自动注入 `litloop` MCP 配置（`--mcp-config` / `--patch`）；设置页提供「一键配置 MCP 与技能」，可将 `litloop` MCP 服务与 `SKILL.md` 同步写入对应 Harness 的全局配置，方便在外部对话窗口直接使用。
- **深度检索「继续」的原对话续接与外部对话区分**：
  - 桌面端发起的检索自动持久化 `agent_session` 与 `harness`，点击「由 Agent 继续（原对话）」时自动携带 `--resume`（Claude/WorkBuddy）、`--session-id`（DeepSeek Harness）或 `exec resume`（Codex）回到同一对话继续下一批，不新开对话、不丢前序上下文；
  - 外部交互窗口发起的会话诚实区分并提供「复制『继续』指令（回原对话粘贴）」「在 app 后台接手继续」与「仅取下一批」。
- **提示词与 Agent 对话详情透明可查**：在筛选页进度条与「新建检索 → 最近的检索」列表中新增「对话详情」展开面板，可随时查看执行 Harness、会话 ID、实际发送的完整 `prompt`（含一键复制）及 Agent 最终回复。

### 改进与修复

- **内置 Agent 启动与连接修复**：修复桌面端启动内置 Agent 时漏传配置导致报「还没有填模型名」的问题；兼容直接填写完整接口路径（如 `.../v1/chat/completions` 或 `.../v1/messages`）；检索方案预览改为生成纯英文短语检索词。
- **TUN 代理模式兼容与引导优化**：当 Windows 下代理软件（v2rayN / `sing-box` / Clash）开启 TUN 模式并将 `python.exe` 设为直连时，内置 Agent 与摘要翻译接口在连接超时后自动回退系统 `curl`；「设置 → 网络」补充海外模型接口与 Sci-Hub 代理规则的排序说明。
- **深度检索建池提速（消除双重展开）**：修复深度检索建池阶段对术语表变体与英美拼写的二次重复展开问题，在保持候选池召回结果完全不变的前提下将关键词检索请求次数减少 50%–67%。
- **MSI 安装向导高对比度背景**：将 MSI 安装向导背景图（`wix-dialog.bmp`）改为左蓝（164 px 品牌栏）右白布局，大幅提升右侧黑色中文向导文字的可读性。
- **代码清理**：移除已完成过渡的 `litloop.app_server` 转发模块。

### 安装与校验

- Windows 桌面端二选一：`LitLoop_1.18.5_x64-setup.exe`（NSIS，推荐个人使用）或 `LitLoop_1.18.5_x64_zh-CN.msi`（MSI，可选安装目录）。安装包未签名，首次运行 SmartScreen 点「更多信息 → 仍要运行」。
- 命令行 / MCP：`pip install -U litloop` 或 `uvx litloop run`。
- 校验文件见附件 `SHA256SUMS.txt`；使用说明与已知限制见 [README](https://github.com/dysprosium231/litloop-paper-agent#readme)。

**完整变更记录**：https://github.com/dysprosium231/litloop-paper-agent/compare/v1.18.4...v1.18.5

## v1.18.4 (2026-11-22)

### 新增功能

- **内置 Agent 分任务模型与检索计划预览**：支持为规划、打分等不同步骤分别指定模型，发起深度检索前可先预览并修改检索计划。
- **支持通过 PyPI 安装与 MCP 即装即用**：现已发布至 PyPI，可通过 `pip install litloop` 或 `uvx litloop run` 直接接入各类 MCP 客户端；新增 `smithery.yaml` 配置。
- **提供 Windows MSI 安装包**：除 NSIS（`*_x64-setup.exe`）外新增 MSI（`*_x64_zh-CN.msi`），支持自定义安装路径与覆盖安装时自动关闭旧进程。
- **筛选工作台增强**：新增批量操作、列表内筛选与多步撤销；支持通过 `litloop://` 协议链接直接唤起桌面端对应会话。
- **检索断点续跑与结果缓存**：深度检索中断后可继续执行；快速检索新增 7 天结果缓存（带安全绕过规则）。
- **一键导出诊断包**：桌面端、CLI 与 API 均支持导出排障诊断包，便于反馈问题。

### 改进与修复

- **冷启动与安装包体积优化**：后端懒加载、Tauri 并行启动以及精简打包运行时，缩短启动耗时并减小安装包体积。
- **底层存储迁移至 SQLite**：追踪主题、筛选会话、桌面端决策与深度检索候选池均迁移至 SQLite，支持自动迁移。
- **安装与卸载体验**：NSIS 卸载时新增弹窗询问是否保留 `~/.litloop` 用户数据（默认保留）；优化错误提示的下一步操作指引与可选组件安装进度。
- **空配置可用与空结果说明**：未填 Key 时也可先试跑快速检索；检索无结果时明确给出原因。
- **Windows 安装与打包兼容修复**：修复 Windows 下 npm `claude` shim 与新版 setuptools PEP 639 许可证分类器问题（感谢 [FSJDIFE](https://github.com/FSJDIFE) 在 #4 的贡献）。

### 安装与校验

- Windows 桌面端二选一：`LitLoop_1.18.4_x64-setup.exe`（NSIS，推荐个人使用）或 `LitLoop_1.18.4_x64_zh-CN.msi`（MSI，可选安装目录）。安装包未签名，首次运行 SmartScreen 点「更多信息 → 仍要运行」。
- 命令行 / MCP：`pip install litloop` 或 `uvx litloop run`。
- 校验文件见附件 `SHA256SUMS.txt`；使用说明与已知限制见 [README](https://github.com/dysprosium231/litloop-paper-agent#readme)。

**完整变更记录**：https://github.com/dysprosium231/litloop-paper-agent/compare/v1.18.2...v1.18.4
