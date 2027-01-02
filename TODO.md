# 进度与待办

> 这是项目**唯一的活跃进度表，只留没做完的事**。每完成一步就更新，并与对应代码放在同一个提交里；做完的事、实验结论和用户决定全部归档在 [docs/DECISIONS.md](docs/DECISIONS.md)，本文件不保留已完成功能的细节流水账。日期一律写绝对日期。
> 目标与验收标准见 [CHARTER.md](CHARTER.md)，全仓文档分工见 [docs/README.md](docs/README.md)。

## 路线图

状态：✅ 达标 · 🔶 已实现，待实测或待进一步提效 · ⬜ 尚未开始。

| CHARTER 的部分 | 状态 | 还差什么 |
|---|---|---|
| 检索 A 快速查找 | 🔶 | 7 天结果缓存已落地；首次无缓存请求 5–30 秒，目标是稳定 15 秒内（待办池「快速检索提速」） |
| 检索 B 深度检索 | 🔶 | 材料测试集达标；多分支弱互引课题（稀土药物载体测试集 2/9）仍待优化（待办池「多分支少互引课题」） |
| 检索 C 系统综述 | 🔶 | PRISMA 统计、排除理由、断点续跑、复现存档与双人盲评 Cohen's κ 仲裁已就绪；待按需定更细验收标准 |
| 检索 D 定期追踪 | ✅ | 保存检索式、自动检查通知、一键加入下载与并回原会话评分均已闭环 |
| 中文文献 | ⬜ | 底层标识与 OA 探测辅助（`sources/chinese.py`）已就绪；待接入下载路由与调研知网、万方合规获取 |
| 下载 | 🔶 | 待实测 1–4、8–11、17 |
| Zotero | 🔶 | 一键隔离安装 `zotero-mcp`、免 Key 本地授权、三级兜底推送与附件体检已就绪；待实测 5 |
| 分析归纳 | 🔶 | 自定义 Schema、单元格逐字溯源、SI 与图注联合抽取、`read_paper_pdf` 与 `litloop synthesize` CLI 已就绪；待实测 16 |
| 引用核查 | 🔶 | 两层引用核查（Markdown / LaTeX / BibTeX / `.docx` + 示例草稿 + `litloop check-citations` CLI）已就绪；待实测 16 |
| app：地基 | ✅ | SQLite 存储与 `store.py` 跨进程加锁原子读写已稳定运行 |
| app：筛选页 | 🔶 | 待实测 `litloop://session/<id>` 深度链接唤起与本轮完成系统通知（待实测 12） |
| app：内置 Agent（主路径） | 🔶 | 9 家服务商预设、5×3 并发评分、`Ctrl+L` 对话抽屉、动作确认卡与单篇 PDF 问答已就绪；待实测与多模型基准对比 |
| app：外部 Agent 与 MCP 联动 | 🔶 | 6 种 Harness 自动探测、一键同步、原对话续接与 22 个 MCP 工具（含异步批量轮询）已就绪；待实测 5、17 |
| app：初次引导与设置 | 🔶 | 内置 Agent 前置引导与 15 站学术分流测速推荐已就绪；待真机完整走一遍新引导 |
| app：术语表 | 🔶 | 待实测 7（真实检索自动建议词条质量） |
| app：下载队列与 Zotero | 🔶 | 待实测 1–5 |
| 发布：Windows 安装包与自动更新 | 🔶 | `v1.18.4` 双安装包已通过干净虚拟机验收，Tauri v2 签名自动更新已接通；待发 `v1.19.0` 实测端到端升级 |
| 完整流程（真实课题零手动补救） | 🔶 | 待真实课题从深度检索 → 批量下载 → Zotero → 分析归纳连跑一遍 |

## 正在做

- **2026-12-27 `v1.19.0` 发版前统一真机实测准备就绪**：全部离线开发、42 篇高压反馈修复、阶段 3 桌面端与 CLI 双闭环、ZIP/DOCX/代理凭据安全加固、CI 矩阵与 `website` 门禁、`litloop.net` 全站视觉重构以及全仓四层文档边界梳理均已完成（详见 [docs/DECISIONS.md](docs/DECISIONS.md)）；接下来集中执行下方「待实测」，通过后发布 `v1.19.0`。

## 待用户决定

（当前无阻塞待决定项。停止规则结项与「分析归纳 / 引用核查」验收标准均已归档至 [docs/DECISIONS.md](docs/DECISIONS.md)。）

## 待实测（需真实网络、学校账号与桌面环境配合）

1. [ ] **重测「下载测试 · 新文献（2024–2026，20 篇）」剩余 17 篇**，按 `[timing]` 日志核对各段用时：出版商官网先判页再等待、最小化专用窗口遇验证弹前台与会话保持、机构选择页快填、跳过/取消即时响应、SAGE 超时避让、新文献跳过 Sci-Hub、以及界面失败原因与「尝试经过」展示准确性。
2. [ ] **需要用户操作时的系统通知**：新的登录/人机验证提示与整批完成各通知一次。
3. [ ] **大清单（>30 篇）分队列**：开放获取和 Sci-Hub 轮自动跑完后，剩余篇目按出版商分队列启动。
4. [ ] **MCP 真实批量下载**：含 Elsevier 订阅文献，验证无 `publisher_batch` 后的真实表现。
5. [ ] **桌面端外部 Harness 真实检索、Zotero 写入与摘要翻译**。
6. [ ] **学校认证引导**：在 app 里选学校、弹窗登录并试下一篇订阅文献。
7. [ ] **术语表自动建议**：真实深度检索后检查 Schwartz–Hearst 自动建议词条质量。
8. [ ] **预印本与正式版优先级**：用 `10.1038/s41598-024-67653-y` 验证优先拿正式版，仅给预印本来源时验证 `_preprint` 后缀与提示文案。
9. [ ] **车道晚到落盘**：真实批量中检查超时后落盘的 PDF 是否按成功收下且不重复下载。
10. [ ] **Sci-Hub 慢速镜像续等**：遇到正在写 `.part` 的慢速镜像时验证续等逻辑与单篇最坏耗时。
11. [ ] **arXiv 编号任务行**：在 app 粘贴裸 arXiv 编号，核对下载任务进度、来源与完成状态更新。
12. [ ] **深度检索单轮完成系统通知**：app 处于后台或其他页面时跑完一轮，验证只弹一次通知。
13. [x] `v1.18.4` Windows NSIS/MSI 双安装包干净虚拟机验收（2026-11-23 通过，见 DECISIONS；日常顺带看一眼「可选组件 → 版面分析」点击安装与 `litloop://` 唤起即可）。
14. [x] OpenAlex 无 Key 首次引导提示与填 Key 检测（2026-11-23 通过，见 DECISIONS）。
15. [x] 内置 Agent 真 Key 规划、快查与深度检索首批评分实测（2026-11-23 通过，见 DECISIONS）。
16. [ ] **阶段 3「分析归纳」与「引用核查」真机实测**：自定义 JSON Schema 抽取、SI（`.xlsx`/`.docx`/`.pdf`）与 PDF 图注/表注联合抽取、点单元格高亮原 PDF 页码、`Ctrl+L` 对话栏 `read_paper_pdf` 单篇问答、Word `.docx` 导入与示例草稿两层引用核查，以及 CLI `litloop synthesize` / `litloop check-citations`。
17. [ ] **22 工具 MCP 高压回归**：`litloop_batch_download(async_mode=true)` + `litloop_batch_status`（含重启 `interrupted` 修正）、`download_results.json` 增量合并、WebVPN 失效 `auth_warning`、210s 浏览器槽位看门狗、Elsevier Gold OA `/pdfft` 命中率、历史 PDF 经 `.doi_index.json` / `file_path` 推 Zotero、`SiC/Al` 斜杠复合词检索、英文 `relevance` 别名、`time_budget_s=90` 早停与 `compact`/`abstract_chars` 裁剪。

## 待办池

### 检索
- [ ] **阶段 2 速度评估与端到端串联**：下次真实深度检索查看 `abstracts_wait_seconds`，决定是否加 OpenAlex 按参考文献缓存；走通一次「深度检索 → 批量下载 → 按分类推 Zotero」。
- [~] **多分支少互引课题召回（如稀土药物载体）**：标题精确短语加分（`deep_exact_queries`）已在三个材料集提效并默认开启（2026-11-07，见 DECISIONS）；待稀土测试集重跑后评估“按子方向单写检索词”。
- [ ] **停止规则持续校准**：攒够真实会话 `stop_checks` 数据后用 `scripts/stop_calibration.py` 与 `eval_synergy.py` 复核阈值。
- [~] **快速检索提速**：7 天结果缓存已落地（2026-11-21，见 DECISIONS）；后续若首次无缓存仍嫌慢，再评估外部源并发裁剪。
- [~] **中文文献数据源**：底层标识解析与 OA 页面探测辅助 `sources/chinese.py` 已落地（2027-01-02，见 DECISIONS）；待接入下载源路由并调研知网、万方、维普与学位论文合规元数据获取方式。

### 下载
- [~] **超长清单车道流水线**：≤30 篇短清单 `run_scihub_then_single` 已改为按篇推进（2026-11-27，见 DECISIONS）；>30 篇 `run_lanes` 仍保持分阶段调度，视实测 3 体验再定是否合并。

### app 与模型评估
- [ ] **内置模型评分质量基准对比**：用 `tests/acceptance/` 存档人工判定对比常见内置模型的评分一致率与召回曲线，供设置页参考。
- [ ] **端到端签名自动更新实测**：发布 `v1.19.0` 后验证从上一版在应用内下载签名更新并自动重启升级（代码与公钥已于 2026-11-27 接通）。
- [ ] **可选化学/材料实体抽取**：视材料/化学深度需求，评估通过独立子进程按需接入 `ChemDataExtractor2`（Python ≤ 3.12）。

### 工程债与不做边界
- [~] **三个历史大文件控制只减不增**：`publishers/strategies/_core.py`（已抽 `_elsevier_api.py` 至 2340 行）、`sources/__init__.py`（已抽 `_index.py`/`_batch.py`/`_routes.py` 至 1339 行；竞速核心待实测 8–10 稳定后再议）、`server.py`（约 1730 行）。其余历史已完成项（SQLite 迁移、筛选批量撤销、冷启动精简、全模块离线边界单测等）均已归档至 [docs/DECISIONS.md](docs/DECISIONS.md)。
- **明确不做**：不重写下载引擎；不把候选池内部排序换成大模型全量打分；没有测试集对比不盲调排序参数；不恢复 `publisher-batch`；不接回需额外部署的 FlareSolverr。
- **期刊分区插件**：独立维护于 `litloop-journal-rank`，公开发布前需先剥离有版权分区数据并改为用户自备导入。

## 推广

`litloop.net` 双语官网、PyPI（`litloop`）、`server.json` / `smithery.yaml`、搜索引擎收录接入、品牌配色社交预览图与 90 秒 GIF 分镜脚本（见 [docs/DIRECTORIES.md](docs/DIRECTORIES.md)）均已就绪。当前待推进：

1. [ ] **README 顶部 90 秒真机演示 GIF**（按 [docs/DIRECTORIES.md](docs/DIRECTORIES.md) 分镜实机录制）并在 GitHub 仓库 Settings 上传社交预览图。
2. [ ] **提交 MCP 目录**：Smithery、Glama、mcp.so、PulseMCP、`awesome-mcp-servers`（文案见 [docs/DIRECTORIES.md](docs/DIRECTORIES.md)）。
3. [ ] **中文科研社区实测内容**：小红书、B 站、知乎、少数派/科研公众号（用一个真实课题的数据说话，主动说明灰色源默认关闭、仅走合规途径）。
4. [ ] **安装包代码签名**：待仓库公开关注度积累后重申 SignPath Foundation 或评估商业签名方案（备忘见 [docs/SIGNING.md](docs/SIGNING.md)）。
5. [ ] **长期可引用性**：发布 Zenodo DOI 或工具预印本，方便研究者在论文方法部分正式引用。
