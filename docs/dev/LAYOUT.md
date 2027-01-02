# 代码布局

`src/litloop/` 按领域分子包（2026-10-25 整理，见 DECISIONS「模块按领域分子包」）。新模块放进对应的子包；几个子包都要用的基础模块留在顶层。

2026-10-25～26 分 4 批搬完（7249a9a、a35f89b、afc3849、15c08b2）。表里括号中是搬之前的名字，查旧提交、旧文档时对照用。`scripts/check_release_consistency.py` 会报出没写进这份文件的模块：新增模块时在对应子包那一行写上它。

| 子包 | 管什么 | 模块（括号里是 2026-10-25 之前的名字） |
|---|---|---|
| `terms/` | 检索用词：归一化、英美拼写、术语表 | `text.py`、`spelling.py`、`glossary.py` |
| `search/` | 检索与筛选 | `quick.py`（search.py）、`deep.py`（deep_search.py）、`scansci_find.py`（discovery.py）、`abstracts.py`、`title_to_doi.py`（resolver.py）、`screening.py`、`watches.py`（定期追踪） |
| `download/` | 下载流程 | `fetcher.py`、`pipeline.py`、`verify.py`（下载后离线 PDF 校验与 MDPI slug 映射）、`mcp_batches.py`（MCP 异步批量下载后台任务与状态持久化）、`pdf.py`（pdf_utils.py）、`rename.py`、`doi_check.py`、`progress.py`（progress_reporter.py）、`markdown.py`（md_export.py） |
| `publishers/` | 出版商 | `profiles.py`（publisher_profiles.py）、`access.py`（publisher_access.py）、`pdf_router.py`（publisher_pdf_router.py）、`supplementary.py`、`strategies/`（publisher_strategies/，其中 `_core.py` 原为 _publisher_strategies_core.py；`_elsevier_api.py` 是 2026-11-05 从 `_core.py` 抽出的 ScienceDirect 文章 API 一段，`_core.py` 仍回导它的名字，调用处不用改） |
| `browser/` | 浏览器 | `backend.py`、`ego_lite.py`（EGO Lite CDP 浏览器后端）、`engine.py`、`login.py`、`cookies.py`、`pdf.py`、`runtime.py`（browser_discovery.py）、`chrome_copy.py`、`profile_health.py`、`camofox_api.py`（camofox.py，云端 API 客户端）、`cloakbrowser_compat.py`（合并了顶层和 institutional/ 下的两份） |
| `institutional/` | 学校认证 | `auth.py`、`schools.py`、`session_heal.py`、`session_store.py`、`remote_assist.py`、`proxy_check.py`、`carsi_login.py`（sources/carsi.py）、`config_adapter.py` |
| `sources/` | 下载来源 | 各来源；`chinese.py`（中文文献标识解析与 OA 页面探测辅助）、`carsi.py`（原 carsi_source.py）、`elsevier_check.py`、`scihub_domains.py`（domain_db.py）；`_index.py`、`_batch.py`、`_routes.py`（2026-11-20 从 `__init__.py` 抽出的本地 DOI 索引与重命名、批量下载与进度、来源组装与机构顺序路由三段，`__init__.py` 仍回导全部名字，调用处与测试不变） |
| `citations/` | 引用格式与文献列表 | `formats.py`（citation.py）、`bibtex_crossref.py`（bibtex.py）、`bib_import.py`（bibparser.py）、`paper_list.py`（paperlist.py）、`session_export.py`（export.py）、`checker.py`（阶段 3 两层引用核查引擎：手稿解析、题录真伪校验、论断支撑度审查与报告导出） |
| `desktop/` | 桌面 app 的后台 | `server.py`（app_server.py）、`settings.py`（app_settings.py）、`agent_runner.py`、`harnesses.py`、`download_jobs.py`、`synthesis_jobs.py`（阶段 3 对比表后台任务与页码溯源）、`error_text.py`、`translate.py` |
| `cli/` | 命令行 | `main.py`、`commands.py`（_cli_core.py）、`doctor.py`（setup.py，环境诊断）、`web.py`、`_utils.py` |
| `tor/` | Tor | `proxy.py`（tor.py）、`embedded.py`（embedded_tor.py） |
| `zotero/` | Zotero | `client.py`（zotero.py）、`bridge.py`（zotero_bridge.py，在 zotero-mcp 的 Python 里按文件路径运行，不能 import litloop） |
| `extractors/` | 从 HTML、PDF 抽内容与阶段 3 分析归纳底座 | `html_extractor.py`、`pdf_extractor.py`、`pdf_pages.py`（逐页 `[p.N]` 锚点提取与问题定位）、`figure_captions.py`（PDF 中英文图注与表注抽取、锚点格式化与相关性定位）、`si_parser.py`（`.xlsx`/`.docx`/`.pdf`/`.csv`/`.tsv` 补充材料坐标锚点解析与自动发现）、`synthesis.py`（自定义 JSON Schema 与单元格级溯源对比表抽取、校验与 Markdown/CSV/JSON 导出）、`publisher_adapters/` |
| `agents/` | 内置 Agent（后端 B）直接调模型接口 | `client.py`（Anthropic 原生与 OpenAI 兼容两种协议、流式 SSE、预设、费用统计、测试连通性、`escape_paper_data`）、`chat_agent.py`（分级权限主对话引擎、上下文注入与流式调度）、`_chat_tools.py`（对话只读工具 schema、标签与执行实现）、`_chat_actions.py`（对话确认卡构建与执行）、`runner.py`（问模型 → 跑工具 → 再问的循环，以及内置快查/深检/续跑流水线）、`scorer.py`（并发分片评分、缺漏重试与用户纠偏样本收集）、`tools.py`（检索、深度检索三步、保存评分的函数与 schema）、`system.py`（写给内置模型的规则：四档相关度、快速/深度检索的步骤，等同于外部 Agent 读的技能文档） |

顶层：`server.py`（MCP 服务）、`config.py`、`store.py`、`db.py`、`network.py`、`http_utils.py`、`identifiers.py`、`models.py`、`quota.py`、`updates.py`、`cache.py`、`deps.py`、`log.py`、`optional.py`（按需安装的组件：版面分析，装进 `<数据目录>/packages` 并加进 `sys.path`）、`diagnostics.py`（诊断包：版本、系统、脱敏后的设置与最近日志打成 zip）、`_source_hygiene.py`、`__init__.py`、`__main__.py`。

固定的入口：命令 `litloop`（`litloop.cli.main:main`）、`python -m litloop`、桌面壳启动的 `python -m litloop.desktop.server`（`app/src-tauri/src/lib.rs`）、`from litloop import search_papers`、`from litloop import batch_download`。`from litloop import download` 已去掉（2026-10-26，和子包 `download/` 重名），用 `from litloop.sources import download`。

## 新增或挪动模块时

- 放进管它的子包，在上表那一行写上；几个子包都要用的才放顶层，写进“顶层”那一行。
- 新子包不要和 `litloop/__init__.py` 导出的名字重名（`download/` 撞上过，见 DECISIONS「模块按领域分子包」）。
- 按文件位置找数据、模板的写法（`Path(__file__).parent / "data"`）挪了层级要跟着改；改完从干净副本打一次 wheel 看子包和数据都在。
- `app/package.json` 的 `lint:copy`、`app/src-tauri/src/lib.rs`、`.claude/launch.json` 里写着文件或模块路径，挪了要跟着改（`lint:copy` 的路径不存在时一致性检查会报出来）。
