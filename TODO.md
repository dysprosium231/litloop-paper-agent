# 进度与待办

> 这是项目唯一的进度表，只留没做完的事。每完成一步就更新，并和对应代码放在同一个提交里；做完的事、实验结论和用户做的决定写进 [docs/DECISIONS.md](docs/DECISIONS.md)，这里只留一句和链接。日期一律写绝对日期。
> 设计与验收标准见 [CHARTER.md](CHARTER.md)，代码布局见 [docs/LAYOUT.md](docs/LAYOUT.md)。2026-10-19 重构前的 TODO 原文归档在 DECISIONS 末尾。
>
> 分六块：**路线图**（CHARTER 各部分的状态）、**正在做**（Agent 在推进）、**待用户决定**、**待实测**（代码已改，要用户配合在真实环境里验）、**待办池**（还没开始）、**推广**（让需要的人找到它；用户 2026-11-04 要求记下）。CHARTER 里还没达到验收标准的部分，路线图里都要有一行。

## 路线图

排期（2026-10-16 定）：先做 app，检索阶段 2 的优化穿插进行。状态：✅ 达标 · 🔶 做了，未达标或待实测 · ⬜ 没开始。

| CHARTER 的部分 | 状态 | 还差什么 |
|---|---|---|
| 检索 A 快速查找 | 🔶 | 速度：每组 5–30 秒，标准是 15 秒内（待办池「快速检索提速」） |
| 检索 B 深度检索 | 🔶 | 稀土药物载体测试集只找到 9 篇中的 2 篇（待办池「类别多、彼此引用少的课题」） |
| 检索 C 系统综述 | 🔶 | 流程统计、导出、中断后续跑、检索式与复现存档（`reproducibility/export`）及双人筛选一致性（盲评包 + Cohen's κ + 分歧仲裁，2026-11-27）已做；还差按需定更细验收标准 |
| 检索 D 定期追踪 | ✅ | 保存检索式、检查、历史页「追踪」卡片（检查后列出新文献、支持一键加入下载或并回原筛选会话并评分，2026-11-27）、app 打开时自动检查并通知新文献（2026-11-05） |
| 中文文献 | ⬜ | 待办池 |
| 下载 | 🔶 | 待实测 1–4、8–11 |
| Zotero | 🔶 | 支持在「设置 → 可选组件 / Zotero」一键安装隔离版 `zotero-mcp`（2026-11-26，免外部 MCP 依赖）；仍待实测 5（真实环境写入） |
| 分析归纳 | 🔶 | 自定义 JSON Schema、单元格级逐字溯源、SI 与 PDF 图注/表注联合抽取、单篇 PDF 问答工具与桌面端「分析归纳」溯源查看器已落地（2026-12-07 / 2026-12-16，见 DECISIONS）；待真机实测与按需接入 ChemDataExtractor2 |
| 引用核查（手稿审计） | 🔶 | 两层引用核查引擎（Markdown / LaTeX / BibTeX / Word `.docx` 导入 + Crossref/OpenAlex 题录校验 + 本地 PDF 论断支撑度审查）与桌面端「分析归纳 → 引用核查」界面已落地（2026-12-07 / 2026-12-16，见 DECISIONS）；待真机实测 |
| app：地基 | ✅ | |
| app：筛选页 | 🔶 | 深度链接 2026-11-05 做了（`litloop://session/<id>`，待实测）；完成通知 2026-11-04 做了（待实测 12） |
| app：内置 Agent（主路径，多家模型） | 🔶 | 阶段 1、阶段 2、2026-11-26 主链路优化及阶段 3（单篇 PDF 全文问答与「分析归纳」对比表，2026-12-07）已完成（见 DECISIONS）；待真机实测与测试集评分质量对比（待办池「app」） |
| app：外部 Agent 与 MCP 联动（可选） | 🔶 | 6 种 Harness（Claude Code / WorkBuddy / DeepSeek Harness / Codex CLI / 内置 Agent / 自定义命令）自动探测、运行时 MCP/模型配置注入与一键全局同步、`--resume`/`--session-id`/`exec resume` 原对话续接与外部对话粘贴指令区分、以及桌面端对话详情展示已做（2026-11-23，见 DECISIONS）；还差待实测 5（真实检索） |
| app：初次引导与设置 | 🔶 | 「内置 Agent」模型配置与 9 家服务商一键预设已前置进首次引导及设置页首位（2026-11-24），网络设置与首次引导已加入学术站点分流测速与 `host_proxy_hosts` 动态推荐（2026-11-27）；待真机顺带走一遍新引导与测速推荐 |
| app：术语表 | 🔶 | 待实测 7 |
| app：下载队列与 Zotero | 🔶 | 待实测 1–5 |
| 发布：标准 Windows 程序（安装包与自动更新） | 🔶 | `v1.18.4` 双安装包已在干净 Windows 虚拟机通过验收（2026-11-23）；Tauri v2 自动更新插件（`plugin-updater` / `plugin-process`）、Ed25519 公钥、`TAURI_SIGNING_PRIVATE_KEY` Secret 与应用内下载重启更新界面已接通（2026-11-27）；待发新版实测端到端自动更新升级与按需组件版面分析点击安装 |
| 完整流程（真实课题从检索到 Zotero 不用手动补救） | 🔶 | 待办池「阶段 2 剩余」：深度检索 → 批量下载 → 推送 Zotero 连起来走一遍 |

## 正在做

（2026-11-26：已完成 **内置 Agent 主链路优化（包 A/B/C）**——检索期刊过滤与无种子智能精选、多 query 交错去重、思考标签剥离与本地/云端自适应并发、无摘要保守评分、内置模型摘要翻译、`batch_screen` 批量改判卡、`[#n]` 引用跳转及 `download`/`retry_download`/Zotero 上下文闭环，详见 DECISIONS。下一步：后续集中开发阶段 3——PDF 全文问答与「分析归纳」对比表，同时等待用户配合「待实测 1–12」及「待用户决定」中的停止规则结项与「分析归纳」验收标准。）

- **2026-11-27 发版前真机实测与分块修复**：已完成阶段 0–3 主体真机实测并整理出 42 项问题（`B-01`–`B-42`），块 1–6 及第 1 批复测新增 11 项（`B-01`/`B-02`/`B-03`/`B-43`–`B-51`，提交 `debb540`）已落入代码，`litloop.net` V1 官网与双语文档站已上线（`10ddaaf`/`f9cd475`）；当前剩余第 1 批复验与第 2–4 批真机复测，通过后发 `v1.19.0`。

## 待用户决定

（停止规则结项已于 2026-11-27 记入 DECISIONS；「分析归纳」验收标准已于 2026-12-07 吸收可溯源抽取与引用核查设计后正式定稿写入 [CHARTER.md](CHARTER.md) 与 [docs/DECISIONS.md](docs/DECISIONS.md)，当前无阻塞待决定项。）

## 待实测（要用户配合）

代码都已改完，测试只验证过逻辑；要在真实网络、真实账号下各验一次。

1. [ ] **重测「下载测试 · 新文献（2024–2026，20 篇）」剩下的 17 篇**，按 `[timing]` 日志给出每段、每篇用时表，再定下一步优化。一起验收：
   - 出版商官网先看页面再决定等不等（`_wait_for_pdf_link`；Springer 那篇原来白等约 80 秒）；
   - 出版商官网只用专用窗口（见 DECISIONS「出版商官网只用专用窗口」）：最小化的窗口里人机验证能否自己通过、需要操作时窗口有没有弹到前台；连续下几篇同一出版商，专用窗口能否留住验证记录；
   - 选择机构页结果一出来就点、`fill` 短超时（看日志里每个输入框的耗时）；
   - 跳过 / 取消立即有反馈，跳过后只关这一篇的浏览器（原来要等 101 秒）；
   - SAGE 等网站直连超时一次后 30 分钟内不再直连；
   - Sci-Hub 一轮不先等镜像探测，新文献按年份跳过 Sci-Hub；
   - 失败原因：真实遇到“学校没有订阅”“超时”“人机验证”时，app 里显示的原因和「尝试经过」对不对（评审 4）。
   - 细节和各家用时见 DECISIONS「第二轮重测发现的问题（细节从 TODO 移来）」。
2. [ ] **需要用户操作时发系统通知**（见 DECISIONS「需要用户操作时发系统通知」）：新的登录 / 人机验证提示、整批完成各发一次。点通知切到前面没做，插件在桌面上没有点击回调。
3. [ ] **大清单（>30 篇）分队列**（见 DECISIONS「大清单分队列」）：开放获取和 Sci-Hub 两轮自动跑完，剩下的按出版商分队列。
4. [ ] **MCP 真实批量下载几篇**（含一篇 Elsevier 订阅论文；验收「去掉 publisher_batch」），要用户登录。
5. [ ] **app 里的其余功能**：发起检索（已走通“发起 → 失败提示”，真实检索要用户先重新登录 `claude` 命令行）；Zotero 写入；摘要翻译。
6. [ ] **学校认证引导**：在 app 里选学校、弹窗登录、试下载一篇订阅论文。
7. [ ] **术语表**：真实检索后看自动建议条目的质量（功能已做完，见 DECISIONS「术语表」及之后几条）。
8. [ ] **预印本**：拿 `10.1038/s41598-024-67653-y` 重下一次，看是否先拿到 Scientific Reports 的 12 页正式版；只给预印本来源时看文件名有没有 `_preprint`、下载任务里有没有「预印本，不是正式发表版」（见 DECISIONS「预印本另存，正式版优先」）。
9. [ ] **车道晚到落盘**：真实批量里看日志有没有「N 篇的 PDF 在超时之后才落盘」，确认同一篇没有被重下（见 DECISIONS「车道里晚到落盘的文件按成功收下」）。
10. [ ] **Sci-Hub 慢速镜像**：遇到「找到 PDF 但传得慢」的镜像时看是否多等并成功、单篇最坏多久（见 DECISIONS「Sci-Hub 慢速镜像多等一会儿」）。
11. [ ] **arXiv 任务行**：在 app 里粘贴一条 arXiv 编号，看下载任务的进度、来源、结果是否都正常显示（见 DECISIONS「arXiv 编号与 DOI 对不上时也能更新任务」）。
12. [ ] **深度检索完成通知**：app 开着、人在别的页面时，让 Agent 跑完一轮，看是否弹「深度检索有新的一批」、同一轮只弹一次（见 DECISIONS「深度检索一轮跑完发通知」）。
13. [x] **`v1.18.4` 双安装包与发布功能真机验收**（2026-11-23 已在 GitHub Actions `windows-latest` 干净 Windows 虚拟机完成，见 DECISIONS）：Defender 扫描通过；MSI 中文蓝色品牌向导与 NSIS 向导 GUI 截图已归档核验；MSI 装入 `D:\LitLoopCustom` 10.1s、`1.18.3 -> 1.18.4` 覆盖升级 23.3s（ARP 只剩 1 份 `1.18.4`）、嵌入式 Python `smoke_app.py` 与 `diagnostics.write_bundle()` 正常、开着 `litloop-app.exe` 卸载 17.2s 自动关进程且保留 `~/.litloop`；NSIS 15.9s 安装并注册 `HKCR\litloop` 深度链接，静默卸载（`/SD IDNO`）保留 `~/.litloop`。还剩：在界面点一次「可选组件 → 版面分析」安装与点击 `litloop://` 唤起窗口的交互可随日常使用顺带看一眼。
14. [x] **OpenAlex 无 Key 的首次引导**（2026-11-23 已实测，见 DECISIONS）：空配置下检测 0.6s 显示黄色提示「无法连接 OpenAlex：这个网络出口的匿名额度已经用完。填一个免费 Key 就能用，或换个网络再试」；填 Key 后 2.6s 变绿显示「可用，今日剩余 9535 / 10000 积分」。
15. [x] **内置 Agent（后端 B）真 Key 实测**（2026-11-23 已用 `deepseek-v4-pro` + `deepseek-v4.1-flash` 实测通过并顺手修复 3 项连接/配置问题，见 DECISIONS）：`test_model` 工具调用（3.8s / 10.2s）、`POST /api/searches/plan` 检索方案生成（6.85s）、快速查找（116.25s，24 篇评分）与深度检索首批（208.14s，30 篇评分）均跑通。
16. [ ] **阶段 3「分析归纳」与「引用核查」桌面端真机实测**（2026-12-07 / 2026-12-16 已合入，见 DECISIONS）：自定义 JSON Schema 抽取、SI（`.xlsx`/`.docx`/`.pdf`）与 PDF 图注/表注联合抽取、点单元格高亮原 PDF 页码、对话栏 `read_paper_pdf` 单篇原文问答、以及 Markdown / LaTeX / BibTeX / Word `.docx` 两层引用核查（含绑定当前会话本地 PDF）。
17. [ ] **MCP 22 工具与 42 篇高压反馈项回归**（2026-12-20 / 2026-12-25 已合入，见 DECISIONS）：`litloop_batch_download(async_mode=true)` + `litloop_batch_status` 异步轮询、`download_results.json` 增量合并与 `in_progress` 委托、WebVPN 失效启动前预警（`auth_warning`）、浏览器槽位 210s 看门狗自动回收、Elsevier Gold OA（JMRT / Materials & Design）`/pdfft` 直链命中率、历史 OA PDF 经 `.doi_index.json` / `file_path` 推 Zotero、`SiC/Al` 斜杠复合词检索精度、英文 `relevance` 映射、`time_budget_s=90` 限流早停与 `compact`/`abstract_chars` 输出裁剪。

## 待办池

### 下载
- [~] 车道不必等整批走完：短清单流水线 `run_scihub_then_single` 已改为按篇推进（2026-11-27：`too_new` 文献与 Sci-Hub 失败文献立即进入逐篇通道，不再等整轮 Sci-Hub 结束，单浏览器 worker 串行不争用）；超长清单 `run_lanes` 仍保持分阶段调度（待用户决定是否进一步合并）。

### 检索
- [ ] 阶段 2 剩余：速度（下次真实检索看 `rounds` 里的 `abstracts_wait_seconds`，再定要不要做 OpenAlex 按参考文献缓存）；深度检索 → 批量下载 → 按分类推送 Zotero 走通一次。
- [~] 类别多、彼此引用少的课题（评审 5）：建池时稀土测试集漏的 7 篇里 3 篇不在候选池；排序在这类综述上也弱（SYNERGY 的 Moran_2021 读 200 篇只找到 8%）。离线对比“每个子方向单写检索词”和“按类别配额出批”，看读到第 60 篇找到几篇目标。SYNERGY（`scripts/eval_synergy.py`）评不了建候选池和材料领域，这两项仍靠 `tests/acceptance/`。**按类别配额出批已排除**（2026-11-03，`scripts/replay_batching.py` 在 PDC 池上对比，现行 rank 全面更好，见 DECISIONS「离线回放分批策略」）；还剩“每个子方向单写检索词”，等稀土测试集跑完再看。**2026-11-07 新证据**：漏掉的 2 篇用标题原文能查到、用会话里的长检索词在前 100 条里查不到；用 AND 语义（`title_and_abstract.search` 2–3 个词）能让它们回到前 50。已实现 `_exact_terms`/`_exact_candidates` 但默认关着（`deep_exact_queries`）：开了以后候选池 7/9→8/9，排名却把它们压到 97–3726 名，读 120 篇只找到 1 篇（关着是 2 篇）。下一步：给「标题/摘要里整短语命中」单独加分，再在三个材料集上重放。**已做（2026-11-07）**：标题命中整短语加 5 分后，PDC 30:13 60:20 90:23（原 10/17/22）、SiC/Al 90:14 120:17（原 13/16）、稀土池回放 90:15 120:18（原 10/14），默认打开（`deep_exact_queries`），代价是多花 5–25% 积分。见 DECISIONS「精确命中的短语进了标题就加分」。
- [ ] 停止规则校准（评审 8）：每轮已记下规则和估计（`stop_checks`），`scripts/stop_calibration.py` 汇总；SYNERGY 上可离线试（`eval_synergy.py run --knee/--patience`），攒够数据再改。
- [x] 阶段 3（系统综述支持，2026-11-27 已补齐核心闭环）：`screening.prisma()` 流程统计、Markdown 导出、排除理由、中断后续跑、检索式与复现存档（`reproducibility_export`），以及双人筛选一致性（盲评包导出 `blind_review_export` + Cohen's κ 与分歧清单 `compare_reviewers` + 历史页仲裁）。
- [x] 阶段 4 定期追踪闭环（2026-11-27 已完成）：追踪检查抓到的新文献支持一键「并回筛选并评分」（`watches.merge_into_session`，复用原会话标准与纠偏样本），自动检查仍保留在打开 app 时触发。
- [ ] 中文文献（知网、万方、维普，以及各校学位论文库）：现在只有 OpenAlex/Crossref 等英文源的覆盖，国内学位论文和中文期刊完全不在候选池，中文课题只能靠英文源的少量覆盖。要先解决「从哪拿、能不能拿」（大多没有开放 API，或要机构订阅），再谈取舍与去重。
- [~] 快速检索提速：扩大候选池后单组 5–30 秒，目标 15 秒以内（用户 2026-10-15：不急）。**结果缓存已落地（2026-11-21）**：`quick.search_papers_v2` 新增默认 **7 天（168 小时）**结果缓存（配置项 `search_cache_ttl_hours`，设 `0` 关闭，接入 `litloop_cache_clear`），含完整检索参数/数据源 Key/术语表指纹，`sort="date"`、定期追踪（`use_cache=False`）、空结果与出错均不入缓存。后续如仍需提速再考虑并发或缓存外部检索源。

### app
- [~] 内置 Agent 主路径升级（基础已完成：`agents/client.py`、`agents/runner.py`、`agents/tools.py`、`agents/system.py`、步数、分任务模型 `builtin_agent_plan_model`/`rate_model`、`POST /api/searches/plan` 检索方案预览，以及 `deepseek-v4-pro` + `deepseek-v4.1-flash` 真 Key 实测，见 DECISIONS）。按已对齐的三期架构路线，待做：
  - **阶段 1（地基与开箱体验，2026-11-24 已完成）**：
    - [x] 默认后端改为 `builtin`（已有外部 Agent 配置的老用户保持不覆盖），并将内置 Agent 模型配置前置到首次使用引导；外部 Agent / MCP 联动收进可选设置。
    - [x] 常见模型服务商一键预设（DeepSeek、通义千问、Kimi、智谱 GLM、硅基流动、OpenAI、Anthropic、OpenRouter、本地 Ollama），一键填充地址与推荐规划/评分模型。
    - [x] 并发评分子流水线（每片 5 篇 × 3 路并发、每片完成即落盘刷新、缺项自动重试）、注入用户最近修正评分作 Few-shot 纠偏样本，并修复快速查找未传摘要给模型的缺陷。
    - [x] 累计 Token 消耗并在已知单价模型上展示参考估算费用。
  - **阶段 2（常驻对话栏与交互闭环，2026-11-24 已完成；2026-11-26 完成主链路优化）**：
    - [x] SQLite 按检索会话持久化 `agent_messages` 与纠偏备注，发消息自动感知当前会话进度与右侧当前文献。
    - [x] `agents/client.py` 支持 SSE 流式输出（兼容 `curl` 回退）及桌面后台流式对话接口。
    - [x] 前端右侧可折叠 `Ctrl+L` Agent 对话抽屉（宽屏记忆开关状态）与分级权限可编辑动作确认卡（启动检索、修改标准续跑、批量改判 `batch_screen`、发起/重试下载、推送 Zotero、写术语表）。
    - [x] 主链路优化（2026-11-26）：期刊过滤与无种子智能精选、思考标签剥离与自适应并发、内置模型按需摘要翻译、`[#n]` 定位芯片及下载/Zotero 上下文闭环。
  - **阶段 3（PDF 全文问答与分析归纳，2026-12-07 已完成核心开发）**：
    - [x] 接入已下载 PDF → Markdown（带页码）的只读阅读（`read_paper_pdf`）与并发抽取工具，支持对话追问单篇全文与「分析归纳」对比表。
    - [ ] 用测试集存档比较各模型评分质量。
- [~] 安装包与自动更新（`v1.18.4` 双安装包已在云端干净 Windows 虚拟机完成验收，`v1.18.5` 已优化 MSI 向导背景图，2026-11-27 已接通 Tauri v2 自动更新插件、签名公钥与 `TAURI_SIGNING_PRIVATE_KEY` Secret，见 DECISIONS）。还差：
  - [ ] 发布下一版签名安装包并实测一次端到端自动更新升级。

### 测试
- [x] 补测试空洞（评审 14）：已补 `schools`、`resolver`、`session_broker`、PDF 归属校验、`publisher_pdf_router`、`session_store`、`publisher_access`、`bib_import`、`bibtex_crossref`、`http_utils`、`europepmc`、`oa_discovery`、`models`、`pdf_extractor`、`profile_health`、`remote_assist`、`camofox_api`、`cloakbrowser_compat`、`cli/commands`、`extractors` HTML 路由与 `publisher_adapters/generic.py`；2026-12-26 补齐 `tests/test_desktop_round3_edges.py`（11 条覆盖 `settings.py`、`translate.py`、`download_jobs.py` 边界分支）。

### 分析归纳与引用核查
- [x] **后端抽取协议升级（2026-12-07）**：[src/litloop/extractors/synthesis.py](src/litloop/extractors/synthesis.py) 支持抽取前自定义 JSON Schema（保留 6 列材料/化学默认模板）、单元格级原文逐字摘录（`quote`）与精确坐标（页码/SI 单元格）及逐字核验（`verify_quote_in_pages` / `verify_quote_in_si_chunks`）。
- [x] **补充材料（SI）与图注联合抽取（2026-12-16 完成核心链路）**：[src/litloop/extractors/si_parser.py](src/litloop/extractors/si_parser.py)（`.xlsx`/`.docx`/`.pdf`/`.csv`/`.tsv` 坐标锚点解析与自动发现）与 [src/litloop/extractors/figure_captions.py](src/litloop/extractors/figure_captions.py)（PDF 中英文图注/表注精确抽取）均已接入 [synthesis.py](src/litloop/extractors/synthesis.py)；后续如针对材料/化学需要专门化学实体抽取，可按需用隔离环境子进程接入 [ChemDataExtractor2](https://github.com/CambridgeMolecularEngineering/ChemDataExtractor2)（Python ≤ 3.12、numpy < 2）。
- [x] **桌面端「分析归纳」页与交互式溯源查看器（2026-12-07）**：[app/src/components/synthesis-view.tsx](app/src/components/synthesis-view.tsx) 支持点击任意单元格在右侧抽屉高亮原 PDF 对应页、自定义列与待抽文献、Markdown / CSV / JSON 导出，[src/litloop/agents/chat_agent.py](src/litloop/agents/chat_agent.py) 接入 `read_paper_pdf` 单篇原文页定位问答。
- [x] **引用核查（Citation Checker，2026-12-16 完成 Markdown / LaTeX / BibTeX / Word `.docx` 全流程）**：[src/litloop/citations/checker.py](src/litloop/citations/checker.py)、[src/litloop/desktop/server.py](src/litloop/desktop/server.py)（`/api/citations/check` & `/api/citations/check-docx`）与 [app/src/components/citation-checker-panel.tsx](app/src/components/citation-checker-panel.tsx) 支持粘贴文本或导入 `.docx` 手稿、Crossref/OpenAlex 题录真伪校验与绑定当前会话 PDF 的论断支撑度审计（待真机实测）。

### 工程债（2026-11-05 盘点，用户认可，先记账不动手）
- [~] **三个巨型文件**：`src/litloop/publishers/strategies/_core.py`（2873 → **2340** 行，2026-11-05 抽出 `_elsevier_api.py`，见 DECISIONS）、`src/litloop/sources/__init__.py`（2214 → **1339** 行，2026-11-20 抽出 `_index.py`、`_batch.py`、`_routes.py` 并回导全部名字，见 DECISIONS；竞速核心 `_race.py` 阶段 3 待真机实测 8–10 稳定后再定）、`src/litloop/server.py` 1731 行。「不拆」是继承来的约定，其余保持。（SQLite 迁移、HTTP 回放回归、筛选批量与撤销、错误提示下一步、体积与冷启动已全部于 2026-11-21 完成并随 `v1.18.4` 发布，详见 DECISIONS 与 CHANGELOG。）

### 不做
- 不重写下载引擎；不把排序换成大模型打分；没有测试集不调排序参数（2026-10-18 评审）。
- 不拆分 `server.py`、`_publisher_strategies_core.py` 两个大文件（继承自原项目，风险大、收益不直接）。2026-10-25 的模块整理只把后者原样挪到 `publishers/strategies/_core.py`，不拆。**例外（2026-11-05）**：把其中与浏览器无关的 ScienceDirect 文章 API 一段抽成了 `strategies/_elsevier_api.py`，`_core.py` 回导名字、调用处不变（2873 → 2340 行）；**同类例外（2026-11-20）**：把 `sources/__init__.py` 中的阶段 1+2 外围段落抽成 `sources/_index.py`、`_batch.py`、`_routes.py`（2214 → **1339** 行），`sources/__init__.py` 回导全部名字、调用处与测试不变；竞速核心（阶段 3 `_race.py` 待真机实测 8–10 稳定后再定）及上述其余部分仍暂不拆。
- 不给 `publisher-batch` 补导入登录状态，整条路去掉（2026-10-19）。
- 不接回 FlareSolverr（要另跑服务；人机验证交给用户，2026-10-19）。

### 期刊分区插件
见 [litloop-journal-rank 的 TODO](https://github.com/dysprosium231/litloop-journal-rank/blob/main/TODO.md)（机构数据、公开发布前移除分区数据等）。

## 推广

对这类工具，曝光度等于被搜到：GitHub 搜索、PyPI、MCP 目录、小红书/知乎/公众号的搜索结果，以及别人写方法部分时的引用。仓库元信息、双语 README、PyPI（`1.18.4`）、`v1.18.4` NSIS+MSI 双安装包、空配置可用、`server.json` / `smithery.yaml` 与 [docs/DIRECTORIES.md](docs/DIRECTORIES.md) 均已就绪（2026-11-22）；`2026-12-02` 已上线 `https://litloop.net` V1（中英双语官网/文档/144 所高校查询 + Cloudflare 加速镜像与 `www` 301 重定向），并已接入 GitHub About / README / PyPI 主页与 Google Search Console / Bing Webmaster Tools。

**现在卡在用户这边的两件事**：① Smithery / Glama / mcp.so / PulseMCP 账号（提交目录用）；② 录屏用的真机运行（90 秒 GIF，或由我起草分镜你来录）。

### 1. 能被搜到
- [ ] 90 秒演示 GIF 放 README 顶部（分镜脚本已于 2026-12-26 写入 [docs/DIRECTORIES.md](docs/DIRECTORIES.md)，待真机录屏；另：GitHub 社交预览图待补）。

### 2. MCP 生态（当下最大的杠杆）
- [ ] 提交到 Smithery、Glama、mcp.so、PulseMCP、awesome-mcp-servers（素材见 [docs/DIRECTORIES.md](docs/DIRECTORIES.md)，定位一句话：「Search, screen, download, synthesize, verify citations, and file papers into Zotero — 22 MCP tools」）。

### 3. 中文社区种草（决定早期用户量）
- [ ] 小红书：「一句话查全一个课题」录屏 + 前后对比，标题打痛点（读不完 300 篇摘要）。
- [ ] B 站：5–8 分钟完整流程（检索 → 筛选 → 下载 → Zotero）。
- [ ] 知乎：回答「如何高效做文献调研/系统综述」并附工具对比。
- [ ] 少数派 / 科研公众号投稿：一篇「我用它做了什么课题」的实测文，要有数字（SiC/Al 150 篇找到 17/19 这类）。
- [ ] V2EX「分享创造」、即刻：一句话 + 截图。
- 素材原则：讲一个真实课题的结果，不讲功能列表；数字从 `docs/DECISIONS.md` 里挑三个做成图。

### 4. 先修掉会劝退新用户的硬门槛
- [ ] 安装包没签名，SmartScreen 会拦（README 已写怎么继续，但多数人到这里就走了）：评估买代码签名证书（个人开发者约 ¥1000+/年）。
- [ ] 宣传里主动写清楚 Sci-Hub、LibGen 默认关闭、只用合法途径，避免被平台判违规限流。

### 5. 长期：可被引用
- [ ] 工具论文或预印本（ChemRxiv / Zenodo + DOI），别人写方法部分时会引；成本高，但比任何平台都持久。
