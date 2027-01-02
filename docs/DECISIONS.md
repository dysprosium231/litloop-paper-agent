# 决定与实验记录

## 2027-01-02：借鉴 `scansci-pdf` / `instsci` 合入 P0 安全/PDF 修复与 P1 性能/校验/中文底座/`ego-lite` 后端

- **背景**：对照上游 `scansci-pdf` 与 `instsci` 近期演进，筛选可安全回移的 P0 安全与准确度修复及 P1 新功能，按零冲突独立分支逐项开发、独立验收后顺序 cherry-pick 合入主干（保留 `__init__.py` 的 `NO_PROXY="*"` / `truststore` 注入及 `network.py` 的代理契约不变）。
- **合入明细（5 个 cherry-pick）**：
  1. **`p0-security-pdf`（原 `5f406b1` → 主干 `0c310c4`）**：`http_utils.py` 新增 `institutional_ssl_verify()`（默认严格 TLS 校验，仅在 `institutional_allow_self_signed=True` 或 `LITLOOP_ALLOW_SELF_SIGNED=1` 时显式放宽）；清理 `institutional/auth.py`、`institutional/carsi_login.py`、`sources/instsci.py` 残留的 `verify=False` / `disable_warnings`；收紧 `publishers/strategies/_core.py` 与 `sources/elsevier_api.py` 的 `%PDF-` 头部校验及 Elsevier `-main.pdf`/`-mainext.pdf` 优先与 `-am.pdf`/`accepted-manuscript` 降权评分；强化 `server.py` `FastMCP` `instructions` 中的不可信数据边界说明。主干接线同时将 `sources/instsci.py` `_fetch_via_webvpn()` 无 SOCKS5 分支改为统一调用 `institutional_ssl_verify(config, label="WebVPN gateway")`。
  2. **`p1-perf-schools`（原 `c22d2c1` → 主干 `cebfbea`）**：`network.py` 将 `_session_pool` 升级为 `threading.local()` 消除多线程会话竞争；`search/title_to_doi.py` 增加批量并发标题转 DOI；`data/webvpn.json` 与 `institutional/schools.py` 新增 BUCM / SISU 并支持用户本地 `schools.json` 覆盖；`publishers/profiles.py` 补充 Emerald / Taylor & Francis 画像。
  3. **`p1-verify-pdf`（原 `b5998fc` → 主干 `10b1e75`）**：新增 `download/verify.py`（复用 `terms/text.py` 的 `STOPWORDS`/`plain`/`title_key`），在 `download/pipeline.py` 中接入非破坏性下载后离线 PDF 核验告警（不删文件、不改 `success`），并补齐 MDPI slug 映射。
  4. **`p1-cn-sources`（原 `5b2bb04` → 主干 `9db263d`）**：新增 `sources/chinese.py` 中文文献标识解析与 OA 页面探测底座（自建会话 `trust_env=False`、`verify=True`，反爬/登录仅探测不绕过），暂未接入下载源总路由。
  5. **`p1-browser-egolite`（原 `e2b8cc6` → 主干 `e5df01f`）**：新增 `browser/ego_lite.py`（零新增 Python 依赖，通过 CDP 直连本地 EGO Lite 桌面浏览器，自动拉起严格限定 loopback，`close()` 仅 detach 不杀进程）；`browser/backend.py` 注册 `ego-lite` 后端并正式弃用 `cloakbrowser`（发出 `DeprecationWarning`，保留现有回退兼容逻辑）。
- **主干接线**：同步在 `docs/LAYOUT.md` 登记 3 个新增模块，在 `src/litloop/config.py` `DEFAULT_CONFIG` 与 `docs/CONFIG.md` 补充 `institutional_allow_self_signed` 与 5 个 `ego_lite_*` 默认键，并同步 `TODO.md` 对应条目。
- **验证**：合入与接线后运行 `scripts/check_release_consistency.py`、`git diff --check`、CRLF 检查与全量 `pytest`。

## 2027-01-02：官网文案精简与 `/tools` 聚合页及导航下拉接入

- **背景**：Cloudflare 实查显示 `litloop-fracture` Worker 已挂载在 `litloop.net/tools/fracture`（`www.` 同理），提供纯浏览器本地计算的「断裂韧性计算器」，但主站 `website/` 缺少 `工具` 导航入口与 `/tools` 聚合页（访问 `/tools` 返回 404）；同时首页存在“5-tab 说明 + 核心卡点 + 6 步闭环 + 重复声明”的多重冗余文案。
- **改动**：
  1. **共享工具目录与导航接入**：[website/src/lib/i18n.ts](../website/src/lib/i18n.ts) 新增 `TOOLS_CATALOG` 单一事实源与双语导航标签；[website/src/layouts/BaseLayout.astro](../website/src/layouts/BaseLayout.astro) 在桌面端导航新增与 `/tools/fracture` 对齐的 `工具` 下拉菜单（外置 Worker 链接统一加 `data-astro-reload` 与 `data-astro-prefetch="false"`），并在移动端导航与页脚补充 `/tools` 入口。
  2. **新增 `/tools` 与 `/en/tools` 聚合页**：新增 [website/src/components/ToolsView.astro](../website/src/components/ToolsView.astro)、[website/src/pages/tools.astro](../website/src/pages/tools.astro) 与 [website/src/pages/en/tools.astro](../website/src/pages/en/tools.astro)，无需修改任何 Cloudflare 路由或 DNS 配置。
  3. **官网文案大幅精简**：[website/src/components/HomeView.astro](../website/src/components/HomeView.astro) 合并原「核心卡点」与「6 步闭环」为紧凑 4 步网格，新增单条「在线工具」横条，压缩 5-tab 说明与 4 列本地原则并移除与页脚重复的许可段落；[website/src/components/DownloadView.astro](../website/src/components/DownloadView.astro) 与 [website/src/components/SchoolsView.astro](../website/src/components/SchoolsView.astro) 同步精简副标题、提示与校验说明。

## 2027-01-02：桌面端高频筛选与全局导航用户体验优化（侧栏角标、跨页 `Ctrl+L`、详情页微交互与键盘流）

- **背景**：实测搁置期间，围绕桌面端核心「筛选 → 下载 → Zotero」日常高频动线做一轮纯前端离线 UX 巡检与优化（零后端契约改动）。
- **改动**：
  1. **侧边栏实时角标与全局 AI 助手入口**：[app/src/components/app-sidebar.tsx](../app/src/components/app-sidebar.tsx) 在「下载」「Zotero」导航项上展示待处理数量角标及下载进行中呼吸圆点（兼容展开/收起两种侧栏形态），并在底部「设置」上方新增「AI 助手」按钮。
  2. **全局跨页 `Ctrl+L` 悬浮对话抽屉与可关闭错误条**：[app/src/App.tsx](../app/src/App.tsx) 将 `Ctrl+L` 与 `<AgentDrawer>` 提升至全局 `<SidebarInset>` 层级，在任意页面（下载 / Zotero / 分析归纳 / 设置）均可随时呼出；顶栏错误条新增关闭按钮；加入下载后的顶部通知条新增「前往下载」快捷跳转，并即时刷新侧栏角标。
  3. **筛选效率与细节微交互**：[app/src/components/detail-pane.tsx](../app/src/components/detail-pane.tsx) 新增 DOI 一键复制（含 1.8s 绿勾反馈）与原文外链按钮、顶部「第 N / M 篇」位置指示与上一篇/下一篇按钮、可操作空状态引导卡片（重置筛选 / 新建检索 / 打开 AI 助手）；[app/src/components/paper-list.tsx](../app/src/components/paper-list.tsx) 新增搜索框内嵌一键清空按钮及键盘切篇自动平滑滚入视口；[app/src/App.tsx](../app/src/App.tsx) 补充 `J`/`K` 上下切篇与 `X` 快速排除快捷键并同步更新底部快捷键提示。
  4. **短语与语言风格全仓审查精修**：对照 [docs/UI_COPY.md](UI_COPY.md) 扫描并统一桌面端 9 个 `.tsx` 文件及 [settings.py](../src/litloop/desktop/settings.py)、[server.py](../src/litloop/desktop/server.py) 的文案（「点击」→「选择」、「该」→「此」、「…中 / ...」→「正在… / …」、「论文 / 文章」→「文献」、「学校登录 / 学校通道」→「学校认证」、「登录 Cookie」→「学校登录状态」，去除语气词「吧」）。
  5. **GitHub README 精简化并切换中文为主版**：重写 [README.md](../README.md) 为简洁简体中文主版（约 126 行），新增对称英文版 [README.en.md](../README.en.md)，移除冗余的 `README.zh-CN.md`，并同步更新 [AGENTS.md](../AGENTS.md)、[docs/README.md](README.md) 与 [CHARTER.md](../CHARTER.md) 中的链接引用。
  6. **第二批桌面端交互体验优化（6 项全离线）**：新增 [app/src/lib/theme.ts](../app/src/lib/theme.ts)（跟随系统 / 浅色 / 深色三态主题切换并接入 [app/src/main.tsx](../app/src/main.tsx) 与 [app-sidebar.tsx](../app/src/components/app-sidebar.tsx)）；[citation-checker-panel.tsx](../app/src/components/citation-checker-panel.tsx) 支持拖入 `.docx`/`.md`/`.tex`/`.bib`、18 MB 体积预检与「全部 / 仅看异常项」过滤；[synthesis-view.tsx](../app/src/components/synthesis-view.tsx) 新增表内搜索、按列数值/中文排序、一键复制 Markdown 与溯源面板 `Esc`/`←`/`→` 键盘操作；[App.tsx](../app/src/App.tsx)、[paper-list.tsx](../app/src/components/paper-list.tsx)、[detail-pane.tsx](../app/src/components/detail-pane.tsx) 补充 `/` 聚焦搜索、按会话记忆上次阅读位置、`Alt+1–5` 切主页面与 `?` 快捷键速查浮层；[downloads-view.tsx](../app/src/components/downloads-view.tsx) 支持粘贴区拖入 `.txt`/`.csv`/`.bib`/`.ris` 清单与任务详情「复制失败 DOI」；[glossary-view.tsx](../app/src/components/glossary-view.tsx) 新增待确认术语「全部确认 / 全部忽略」。
- **验证**：`app/` 下 `npm run build`、`npm run lint:copy`、`scripts/check_release_consistency.py` 及 `git diff --check` 全部通过。

## 2026-12-30：深度检索离线消融实验与 4 项胜出改进落地（标题 2-gram、多分支探索槽位、连续 2 批拐点停止、DOI 摘要缓存）

- **背景**：围绕深度检索排序偏科、早期单批波动早停与跨会话重复补摘要问题，按「先建基线 → 逐项独立消融 → 只保留有净增益且无显著回退项」流程，在 4 组跨学科 SYNERGY 本地系统综述评测集（`Wassenaar_2017`、`Bos_2018`、`Radjenovic_2013`、`Smid_2020`，`seeds=2, repeats=3, batch=20, max=400`）与离线单测上逐项验证 5 项改进：
- **消融实验数据与结论**：
  1. **E0（基线）**：4 集 `recall@200` 分别为 `0.69 / 0.50 / 0.88 / 0.84`（均值 **`0.7275`**）；现行单批停止 `stop x1` 平均停止召回 **`0.475`**，连续 2 批 `stop x2` 平均停止召回 **`0.6225`**（+14.8%）。
  2. **E1（正例 `sqrt` 类别加权，否决并回退）**：`recall@200` 降至 `0.69 / 0.46 / 0.87 / 0.83`（均值 `0.7125`），在超稀疏集 `Bos_2018` 上放大早期小样本过拟合，直接否决回退。
  3. **E2 vs E2b（标题 2-gram 特征，采纳 E2b）**：E2（标题 IDF 缩放 + 2-gram）均值 `0.7450`（`Bos_2018` `0.58`、`Smid_2020` `0.88`），但 `Radjenovic_2013` 回退至 `0.83`；精修 **E2b（保留原标题权重 `0.3` + 叠加标题 2-gram `0.25 * idf/idf_scale`）** 4 集均值 **`0.7325`**（`0.68 / 0.54 / 0.88 / 0.83`），`Bos_2018` +0.04 且 `Radjenovic_2013` 稳守 `0.88`（`stop x2` 召回升至 `0.88`），稳健胜出予以采纳。
  4. **E3（多分支探索槽位，采纳）**：[src/litloop/search/deep.py](../src/litloop/search/deep.py) 新增 `_branch_label()` 与 `_pick_batch()`，在候选池存在 ≥2 个 `query:` / `exact:` 分支时预留少量探索槽位（每批约 20%，最少 2 席）按覆盖最少分支优先补位，打破多分支课题主分支“赢者通吃”；分支数 <2 时 100% 退化为原序（对单检索词与 SYNERGY 零副作用）。
  5. **E4（连续 2 批拐点停止确认，采纳）**：[src/litloop/search/deep.py](../src/litloop/search/deep.py) 将 `KNEE_PATIENCE = 2` 设为默认，`_stop()` 要求最近连续 2 批均满足低产才触发 `knee` / `few_useful`（`cap` 上限仍立即触发）；基于 E0 4 集 SYNERGY 实测，`Smid_2020` 停止召回 `0.44 → 0.80`、`Radjenovic_2013` `0.70 → 0.87`、`Wassenaar_2017` `0.68 → 0.74`。
  6. **E5（按 DOI 的跨会话本地摘要缓存，采纳）**：[src/litloop/cache.py](../src/litloop/cache.py) 新增 `abstract_cache_get()` / `abstract_cache_set()`（默认 TTL `abstract_cache_ttl_hours = 2160` 即 90 天，仅缓存非空摘要，同步登记于 [docs/CONFIG.md](CONFIG.md)）；[src/litloop/search/abstracts.py](../src/litloop/search/abstracts.py) `fill_abstracts()` 优先命中本地缓存，跳过外部 Scopus / S2 / Crossref 请求。
- **验证**：新增 [tests/test_deep_improvements.py](../tests/test_deep_improvements.py)，更新 [tests/test_deep_search.py](../tests/test_deep_search.py) 与 [tests/test_remaining_estimate.py](../tests/test_remaining_estimate.py)，全套检索回归、`scripts/check_release_consistency.py`、`scripts/import_smoke.py` 与 `git diff --check` 全部通过。

## 2026-12-29：完成第 5 轮离线检索与本地文件定位增强（`scansci-find` 探测缓存、深度检索斜杠复合词保护、PDF 页码 LRU 缓存与跨写法定位）

- **背景**：在统一真机实测前针对文献检索（`src/litloop/search/`）与本地论文/图注检索（`src/litloop/extractors/`）执行全离线优化（原规划由双 Agent 并行，因远端桥接离线改由主线合并独立完成）。
- **改动**：
  1. **快查探测提速与回退错误透传**：[src/litloop/search/scansci_find.py](../src/litloop/search/scansci_find.py) 为 `find_cli_available()` 新增线程安全的 `(executable_path, mtime_ns, size)` + 60s TTL 进程内缓存与 `reset_cli_available_cache()`，避免每次快查与术语表多变体并发重复冷启动 `scansci-find sources`；[src/litloop/search/quick.py](../src/litloop/search/quick.py) 修复 `_collect_one()` 在 `scansci-find` 异常回退内置 `search_papers()` 时漏传 `errors=errors` 的缺陷。
  2. **深度检索斜杠复合词保护**：[src/litloop/search/deep.py](../src/litloop/search/deep.py) 在 `_topic_search()`、`_exact_terms()` 与 `_exact_candidates()` 中统一复用 `quick.protect_slash_compounds()`，防止 `SiC/Al`、`Ti/Al` 等材料复合词在深度检索中被拆散；新增 [tests/test_search_round3.py](../tests/test_search_round3.py)。
  3. **本地 PDF 逐页解析 LRU 缓存与跨写法定位**：[src/litloop/extractors/pdf_pages.py](../src/litloop/extractors/pdf_pages.py) 为 `read_pdf_pages()` 新增线程安全有界 LRU 缓存（最大 32 篇，按 `(resolved_path, mtime_ns, size)` 索引，文件变更自动失效、支持 `max_pages` 切片复用、损坏/缺失文件不写入缓存，导出 `clear_pdf_pages_cache()`）；新增 `expand_query_terms()` 复用 `terms.spelling` 与 `terms.glossary` 展开英美拼写与术语同义词，并同步接入 `locate_relevant_pages()` 与 [src/litloop/extractors/figure_captions.py](../src/litloop/extractors/figure_captions.py) 的 `locate_relevant_captions()`。
  4. **离线单测与验收测试集审计**：新增 [tests/test_pdf_pages_cache.py](../tests/test_pdf_pages_cache.py) 与 [tests/test_acceptance_offline_audit.py](../tests/test_acceptance_offline_audit.py)（全离线校验 `tests/acceptance/` 4 组主测试集与人工判定完整性）。
- **验证**：定向与回归单测全绿、`scripts/check_release_consistency.py` 通过、`git diff --check` 与 UTF-8 + LF 检查通过。

## 2026-12-27：清理工作区残留产物并重构全仓「四层文档单一职责边界」

- **背景**：仓库在两个多月内从外部 Agent 插件演进为内置 AI Agent 桌面工作台（含阶段 3 分析归纳/引用核查、22 个 MCP 工具及 `litloop.net` 双语文档站），早期文档之间出现了职责重叠与状态漂移（如 `CHARTER.md` 混入修订日期标注、`TODO.md` 堆积大量已完成细节、`CONFIG.md` 与 `DOWNLOAD.md` 重复复制封 IP 排障段落、`PRIVACY.md` 仍写旧版“内置 Agent 默认不用”、`README*` 仍称“四个页面”漏掉「分析归纳」与 `Ctrl+L` 抽屉）；工作区根目录也残留了本地构建目录和历史调试日志。
- **改动**：
  1. **工作区清理与忽略规则加固**：更新 [.gitignore](../.gitignore) 忽略 `.agents/`、`.collab/`、`.dsh-progress/`、`.pytest_tmp*/` 与 `app/.dev.log*`；清理本地残留的 `.agents/`、`.dsh-progress/`、`build/`、`dist/` 及 `app/.dev.log*` 历史备份（保留本地 `.collab/` 协同看板与 `.claude/` 配置）。
  2. **建立四层文档总地图与规范对齐**：新增 [docs/README.md](README.md) 明确全仓四层文档（① 门面与在线教程、② 深水区用户参考、③ 工程契约与维护规范、④ 项目治理与发版备忘）的单一职责边界与 `scripts/` 24 个脚本分类索引，同步更新 [AGENTS.md](../AGENTS.md)。
  3. **治理三件套边界收敛（经用户确认更新 `CHARTER.md`）**：
     - [CHARTER.md](../CHARTER.md)：剥离文中穿插的历史修订日期括号，仅保留当前有效的设计与验收标准；将侧边栏导航表述对齐至当前五个页面（`筛选、下载、Zotero、分析归纳、设置` + `Ctrl+L` 悬浮对话抽屉），并明确 Tauri v2 应用内自动更新已启用 Ed25519 签名、Windows 安装包本身仍未作 Authenticode 代码签名。
     - [TODO.md](../TODO.md)：将已完成（`[x]`）的长段落压缩为指向 `DECISIONS.md` 的单行索引，保留全部 18 行路线图状态、未实测清单（`1`–`12`、`16`、`17`）、待办池、工程债红线与推广待办。
  4. **用户与工程参考文档去重校准**：
     - [PRIVACY.md](../PRIVACY.md)：修正内置 Agent 默认启用后的联网边界，补齐阶段 3 对比表/引用核查请求说明与代理 URL 内嵌账密脱敏范围。
     - [docs/AGENT.md](AGENT.md)：收敛为纯外部 Agent / MCP（补全全部 22 个工具，含此前漏列的 `litloop_parse_list` 与 `litloop_springer_setup`）、异步防超时与 CLI 速查。
     - [docs/CONFIG.md](CONFIG.md) 与 [docs/DOWNLOAD.md](DOWNLOAD.md)：修正 `translation_provider` 默认值为 `builtin`，补齐 `builtin_agent_*` / `springer_*` / `zotero_*` / `search_cache_ttl_hours` 等配置键，移除 `CONFIG.md` 中与 `DOWNLOAD.md` 重复的封 IP 排障章节（统一单点维护于 `DOWNLOAD.md`，保留 `<!-- publisher-table -->` 自动生成标记）。
     - [docs/PLAYBOOK.md](PLAYBOOK.md)：增加适用边界头注并移除写死的个人机器路径。
     - [README.md](../README.md) 与 [README.zh-CN.md](../README.zh-CN.md)：升级为「五个页面 + `Ctrl+L` 悬浮助手」（补齐「分析归纳」对比表与引用核查），更新完整文档职责导航表并将待办统一收口指向 `TODO.md`。
- **验证**：`scripts/check_release_consistency.py`、`scripts/gen_publisher_table.py` 校验、全仓 Markdown 相对路径与锚点检查、`git diff --check` 及全文件 UTF-8 + LF 检查通过。

## 2026-12-27：完成第 6–7 轮离线加固（`litloop synthesize` / `check-citations` CLI、桌面端输入校验、日志与诊断包凭据脱敏升级）

- **改动**：
  1. **阶段 3 CLI 命令双闭环**：[src/litloop/cli/main.py](../src/litloop/cli/main.py) 新增 `litloop check-citations`（支持 `.md` / `.txt` / `.tex` / `.docx`、`--bib`、`--session`、`--pdf-dir`、`--format`、`--out` 与 `--strict` 退出码 `2`）与 `litloop synthesize`（支持 `--session` / `--dir` / 显式 PDF 列表、`--schema` 自定义列、自动识别并剔除同目录伴随补充材料 PDF 避免重复成行、导出 Markdown / CSV / JSON）；新增 [tests/test_cli_check_citations.py](../tests/test_cli_check_citations.py) 与 [tests/test_cli_synthesize.py](../tests/test_cli_synthesize.py)，同步 [README.md](../README.md)、[README.zh-CN.md](../README.zh-CN.md) 与官网中英文 `external-agents-mcp.md`。
  2. **桌面端输入与路径边界加固**：[src/litloop/desktop/server.py](../src/litloop/desktop/server.py) 增强 `_record_path()`（拦截 `..`），新增 `_validate_session_id()` 与 `_parse_int()` 并接入全部 `/api/synthesis/*` 与 `/api/citations/*` 端点，防止非整数 `page` / `max_workers` 触发 500；[src/litloop/desktop/synthesis_jobs.py](../src/litloop/desktop/synthesis_jobs.py) `_synthesis_path()` 显式拒绝空串、`.` 与含 `..` 路径。
  3. **日志与诊断包凭据脱敏升级及目录统计补齐**：[src/litloop/log.py](../src/litloop/log.py) 与 [src/litloop/diagnostics.py](../src/litloop/diagnostics.py) 新增代理/HTTP URL 内嵌账密脱敏（`scheme://user:pass@host` → `scheme://***:***@host`），扩展 `apiKey=` / JSON `"api_key"` 脱敏并保留 URL `&` 后查询参数；`diagnostics._data_dir_summary()` 新增 `syntheses`、`mcp_batches`、`components` 与 `db_bytes`（`litloop.db` 体积）统计；新增 [tests/test_log.py](../tests/test_log.py) 并更新 [tests/test_diagnostics.py](../tests/test_diagnostics.py)。
- **验证**：`scripts/import_smoke.py`、定向与新增单测、`scripts/check_release_consistency.py`、`app/` `npm run lint:copy`、`website/` 测试与构建及 UTF-8 + LF 检查全部通过。

## 2026-12-26：完成第 4 轮离线收口（CI 矩阵优化与 `website` 门禁、ZIP 解压安全加固、`mcp_batches` 重启恢复、阶段 3 前端细节）

- **背景**：在统一真机实测前处理最后一批可离线验证的工程隐患：GitHub hosted `macos-latest` arm64 池 3 并发矩阵经常因排队超时假红、`website/` 缺少 CI 构建门禁、`.docx` / `.xlsx` 解析尚未限制解压后体积、`mcp_batches` 在服务重启后可能遗留永久 `running` 状态，以及桌面端对比表尚未展示已返回的 `si_files` / `captions_count` 字段。
- **改动**：
  1. **CI 假红消除 + `website` 门禁 + 基础安装冒烟扩展**：[.github/workflows/ci.yml](../.github/workflows/ci.yml) 通过 `matrix.exclude` 将 `macos-latest` 收敛至 Python `3.13`（保留 `ubuntu-latest` 与 `windows-latest` 的 `3.11`/`3.12`/`3.13`），并新增 `website` job（`npm ci`、`npm test`、`ASTRO_TELEMETRY_DISABLED=1 npm run build`）；[scripts/import_smoke.py](../scripts/import_smoke.py) 扩展至 43 个模块，覆盖阶段 3 与第 2 轮全部新增核心模块。
  2. **ZIP 解压安全上限与 `mcp_batches` 重启恢复**：[src/litloop/citations/checker.py](../src/litloop/citations/checker.py) 与 [src/litloop/extractors/si_parser.py](../src/litloop/extractors/si_parser.py) 对 `.docx` / `.xlsx` 归档同时执行 `ZipInfo.file_size` 预检与分块流式字节上限拦截（防伪造文件头的 Zip Bomb），新增 [tests/test_security_round4.py](../tests/test_security_round4.py)；[src/litloop/download/mcp_batches.py](../src/litloop/download/mcp_batches.py) 在 `get_batch_status()` 中将不在当前进程 `_BATCHES` 的持久化 `running` 记录自动修正并回写为 `interrupted`（同步更新 [docs/APP_DATA.md](APP_DATA.md)）。
  3. **阶段 3 前端细节、跨通道本地 PDF 发现与官网/技能文档同步**：[src/litloop/desktop/synthesis_jobs.py](../src/litloop/desktop/synthesis_jobs.py) 打通 `output_dir/.doi_index.json`（`download_jobs.local_files()`）与 `same_paper()` DOI/arXiv 双向别名，使经 MCP 或 CLI 下载的 PDF 在「分析归纳」「引用核查」与 `read_paper_pdf` 中同样立即可用，并纳入 [app/package.json](../app/package.json) `lint:copy`；[src/litloop/desktop/server.py](../src/litloop/desktop/server.py) `POST /api/citations/check-docx` 在 `b64decode` 前拦截超 25 MB 的 Base64 载荷；[app/src/lib/api.ts](../app/src/lib/api.ts) 与 [app/src/components/synthesis-view.tsx](../app/src/components/synthesis-view.tsx) 展示 `SI N` / `图表 N` 徽标与 `si_source` 补充材料溯源提示；[app/src/components/citation-checker-panel.tsx](../app/src/components/citation-checker-panel.tsx) 移除重复渲染的 Word 文件横幅并新增「填入示例草稿」按钮；更新 [skills-src/](../skills-src/) 模板（清理幽灵工具名 `litloop_verify_identifiers`，补充异步批量 `async_mode=True` + `litloop_batch_status`、`compact`/`abstract_chars`、英文 `relevance` 与 `zotero_push` 兜底）并由 `build_skills.py` 重新生成技能文档；同步中英文 [privacy-limits-changelog.md](../website/src/content/docs/zh/privacy-limits-changelog.md) 与 [models-and-agent.md](../website/src/content/docs/zh/models-and-agent.md)。
- **验证**：`scripts/import_smoke.py`（43/43）、定向与安全单测、`scripts/check_release_consistency.py`、`app/`（`npm run build` + `npm run lint:copy`）、`website/`（`npm test` + `npm run build`）及全文件 UTF-8 + LF 检查均通过。

## 2026-12-26：完成 `v1.19.0` 发版前全部离线文档、官网与桌面端边界单测收口

- **背景**：按 `TODO.md` 在统一真机实测前先收口所有离线工作，通过双 Agent Worktree（`main` + `collab/work` @ `c180318`）并行完成。
- **改动**：
  1. **仓库文档与 MCP 目录元数据对齐**：更新 [README.md](../README.md)、[README.zh-CN.md](../README.zh-CN.md)、[docs/AGENT.md](AGENT.md)、[docs/DIRECTORIES.md](DIRECTORIES.md) 与 [server.json](../server.json) 至 **22 个 MCP 工具**、异步批量与阶段 3「分析归纳 / 引用核查」；在 [CHANGELOG.md](../CHANGELOG.md) 顶部起草 `v1.19.0` 变更日志；在 `docs/DIRECTORIES.md` 追加 **90 秒演示 GIF 分镜脚本**。
  2. **`litloop.net` 官网与双语文档同步**（合入 `collab/work` @ `c180318`）：更新 `DownloadView.astro`、`HomeView.astro` 及中英文 `external-agents-mcp.md`、`search-and-screening.md`。
  3. **桌面端边界单测补齐与小修复**：合入 `c180318` 新增 [tests/test_desktop_round3_edges.py](../tests/test_desktop_round3_edges.py)（11 条全离线用例，覆盖 `settings.py`、`translate.py`、`download_jobs.py`）；顺手修复 [src/litloop/desktop/download_jobs.py](../src/litloop/desktop/download_jobs.py) `retry_failed()` 连续重试标题叠加 `（重试）（重试）` 的细节。
- **验证**：`tests/test_desktop_round3_edges.py` 及相关桌面/卫生测试全部通过；`website/` 构建与 `scripts/check_release_consistency.py` 通过；全文件 UTF-8 + LF 检查通过。

## 2026-12-25：完成第 2 轮并行修复（42 篇实测 8 项痛点，新增第 22 个 MCP 工具 `litloop_batch_status`）

- **背景**：基于 2026-12-20 42 篇 SiC/Al 文献真实高压测试反馈（`litloop_issues_log.md`），通过双 Agent Worktree（`main` + `collab/work` @ `a7e1a75`）并行修复全部 8 项问题。
- **改动**：
  1. **#1 异步批量下载 + 第 22 个 MCP 工具**：新增 [src/litloop/download/mcp_batches.py](../src/litloop/download/mcp_batches.py)（状态持久化于 `<DATA_DIR>/mcp_batches/<batch_id>.json`）；[src/litloop/server.py](../src/litloop/server.py) 中 `litloop_batch_download` 支持 `async_mode=True`，新增 `litloop_batch_status(batch_id)`；同步更新 [scripts/check_release_consistency.py](../scripts/check_release_consistency.py)、[tests/test_mcp_surface.py](../tests/test_mcp_surface.py)、[skills-src/reference.md](../skills-src/reference.md) 及生成产物、[docs/LAYOUT.md](LAYOUT.md) 与 [docs/APP_DATA.md](APP_DATA.md)。
  2. **#2 按批存档、增量合并与 `in_progress` 优化**：[src/litloop/sources/_batch.py](../src/litloop/sources/_batch.py) `_write_download_results` 新增线程锁、原子写入 `download_results_<batch_id>.json` 并按 DOI 增量合并至 `download_results.json`（保留既有 `success=True`）；[src/litloop/sources/__init__.py](../src/litloop/sources/__init__.py) 为 `in_progress` 附加 `delegated_to_active_task: true` 与 `active_elapsed_s`。
  3. **#3 看门狗回收 + WebVPN 失效预警 + 短超时**：`sources.download()` 增加默认 `210s` 单篇看门狗自动关闭挂起浏览器并回收超时槽位；`server.py` 启动前检测 `session_valid=False` 并附带 `auth_warning`；合入 `collab/work` @ `a7e1a75` 将 [openaire.py](../src/litloop/sources/openaire.py) 与 [oa_discovery.py](../src/litloop/sources/oa_discovery.py) 探测超时收紧至 ≤5s。
  4. **#4 Elsevier Gold OA 高速直链**（合入 `a7e1a75`）：[openalex.py](../src/litloop/sources/openalex.py) 与 [unpaywall.py](../src/litloop/sources/unpaywall.py) 扩展遍历全部 OA `locations` / `oa_locations` 并推导 ScienceDirect PII `/pdfft` 直链。
  5. **#5–#8 检索枚举、去重、时间预算与输出裁剪**（合入 `a7e1a75` + 主线接线）：[deep.py](../src/litloop/search/deep.py) `rate()` 兼容英文相关度映射、`start()` 增加 `time_budget_s=90.0` 软时间预算守卫（`server.py` 已透传）、排序前按 `title_key` + 第一作者 + 年份差 ≤1 做跨预印本二次去重；[quick.py](../src/litloop/search/quick.py) 自动保护 `SiC/Al` 等未加引号斜杠复合词；`litloop_search` / `litloop_deep_search` 新增 `compact` / `abstract_chars` 并完善 `litloop_deep_search` 描述（≤200 字符）。
- **验证**：`scripts/check_release_consistency.py` 通过（22 MCP tools, skills clean），全部联合回归单测与 UTF-8 + LF 检查通过。

## 2026-12-20：修复快车道批量下载即时落盘 DOI 索引/缓存与 `litloop_zotero_push` 兜底查找

- **背景**：通过 `oa_url` / `oa_browser` 等快车道批量下载完成的 PDF 此前缺少 `identifier` 且未逐篇写入 `cache_set`，导致随后调用 `litloop_zotero_push` 报 `Paper not found in cache. Download it first.`；同时 `run_scihub_then_single` 在整批快车道结束后才写 `.doi_index.json`（且早于 `_auto_rename`）。
- **改动**（合入 `collab/work` @ `9bb107f`）：
  1. [src/litloop/sources/_index.py](../src/litloop/sources/_index.py)：`_update_doi_index` 增加 `_DOI_INDEX_LOCK` 线程锁，并改为临时文件 + `os.replace` 原子替换。
  2. [src/litloop/download/pipeline.py](../src/litloop/download/pipeline.py)：新增 `_persist_fast_lane_result()`，在 `_run_fast_lane` 的 `as_completed` 循环中每成功一篇立刻补齐 `identifier`、执行 `_auto_rename`、更新目标目录及默认全局 `output_dir` 的 `.doi_index.json`，并写入 `cache_set`；移除 `run_scihub_then_single` 末尾重复逻辑。
  3. [src/litloop/server.py](../src/litloop/server.py)：`litloop_zotero_push` 新增可选 `file_path` 参数，查找顺序改为 `cache_get` → 显式 `file_path` → 全局 `output_dir/.doi_index.json`（docstring 保持 ≤200 字符）；`_batch_download_impl` 在 `len(entries) > 4` 时返回 `hint` 建议拆分以免触发 MCP 超时。
- **验证**：`tests/test_download_pipeline_edges.py`、`tests/test_doi_index.py`、`tests/test_zotero.py`、`tests/test_mcp_surface.py`、`tests/test_source_hygiene.py` 共 `47 passed`（11.88s）；`scripts/check_release_consistency.py` 与 LF 检查均通过。

## 2026-12-16：阶段 3 剩余能力收口（Word `.docx` 引用核查 + PDF 图注/表注联合抽取 + `agent_runner` 终止兜底）

- **背景**：通过双 Agent Git Worktree 协同模式（`main` + `collab/work` @ `799f308`）并行完成阶段 3 剩余后端与桌面端收口，并消除 Windows 下 `agent_runner` 空闲超时终止偶发卡死。
- **改动**：
  1. **Word（`.docx`）手稿引用核查**：[src/litloop/citations/checker.py](../src/litloop/citations/checker.py) 新增纯标准库零依赖 `extract_docx_manuscript()` 与 `check_docx_manuscript()`（提取正文段落、表格、内容控件与脚注/尾注）；[src/litloop/desktop/synthesis_jobs.py](../src/litloop/desktop/synthesis_jobs.py) 与 [src/litloop/desktop/server.py](../src/litloop/desktop/server.py) 新增 `POST /api/citations/check-docx`；[app/src/lib/api.ts](../app/src/lib/api.ts) 与 [app/src/components/citation-checker-panel.tsx](../app/src/components/citation-checker-panel.tsx) 新增桌面端「导入 Word（`.docx`）」流程。
  2. **PDF 图注/表注抽取与联合对比表**：新增 [src/litloop/extractors/figure_captions.py](../src/litloop/extractors/figure_captions.py)（`CaptionItem`、`extract_captions_from_pages`、`format_captions_anchored_text`、`locate_relevant_captions`），并在 [src/litloop/extractors/synthesis.py](../src/litloop/extractors/synthesis.py) `synthesize_papers()` 中自动将提取到的 `[p.N Fig./Table ...]` 锚点图注并入抽取上下文，记录 `captions_count`。
  3. **Windows 进程终止兜底**：[src/litloop/desktop/agent_runner.py](../src/litloop/desktop/agent_runner.py) `_kill()` 为 `taskkill` 增加 `timeout=5` 异常捕获并在进程仍存活时回退 `proc.kill()`。
- **验证**：`tests/test_citation_checker.py`、`tests/test_figure_captions.py`、`tests/test_pdf_synthesis.py`、`tests/test_synthesis_desktop.py`、`tests/test_si_parser.py`、`tests/test_agent_runner.py`、`tests/test_source_hygiene.py`、`tests/test_app_server.py` 全部通过；`app/` 下 `npm run build` 与 `npm run lint:copy` 通过；`scripts/check_release_consistency.py` 与全文件 LF 检查通过。

## 2026-12-07：完成阶段 3「分析归纳」（可溯源对比表 + SI 解析 + 单篇 PDF 问答）与两层「引用核查」

- **背景**：按同日定稿的 [CHARTER.md](../CHARTER.md)「分析归纳」与「引用核查」验收标准，独立并行开发并合入多格式补充材料解析与引用核查引擎，在不依赖真机人工操作的情况下完成端到端后端、桌面端 UI 与离线自动化测试。
- **改动**：
  1. **对比表与 SI 联合抽取**：
     - [src/litloop/extractors/synthesis.py](../src/litloop/extractors/synthesis.py)：支持自定义 JSON Schema（`normalize_schema`）、单元格级逐字引文溯源（`{value, quote, coord, pages, verified}`）、`verify_quote_in_pages` / `verify_quote_in_si_chunks` 逐字核验、进度回调 `on_progress` 与 JSON 导出 `to_json`。
     - [src/litloop/extractors/si_parser.py](../src/litloop/extractors/si_parser.py)（外部并行模块合入）：支持 `.xlsx` / `.docx` / `.pdf` / `.csv` / `.tsv` 补充材料解析、坐标锚点（`[SI:...]`）格式化与同目录/子目录自动发现；已接入 `synthesize_papers()` 自动联合抽取与溯源。
  2. **两层引用核查引擎**：
     - [src/litloop/citations/checker.py](../src/litloop/citations/checker.py)（外部并行模块合入）：解析 Markdown / LaTeX / BibTeX 手稿，第 1 层经 Crossref/OpenAlex 校验题录真伪与元数据偏差，第 2 层绑定本地 PDF 原文审查论断支撑度并做逐字摘录校验，支持 Markdown / JSON 报告导出。
  3. **桌面后台、单篇问答与前端工作台**：
     - [src/litloop/desktop/synthesis_jobs.py](../src/litloop/desktop/synthesis_jobs.py) 与 [src/litloop/desktop/server.py](../src/litloop/desktop/server.py)：新增会话 PDF 列表、并发抽取任务持久化（`<DATA_DIR>/syntheses/<session>.json`，同步记录于 [docs/APP_DATA.md](APP_DATA.md)）、带路径边界校验的 `/api/synthesis/page-evidence` 与 `/api/citations/check`。
     - [src/litloop/agents/chat_agent.py](../src/litloop/agents/chat_agent.py)：内置对话引擎新增只读工具 `read_paper_pdf`，支持按作者/年份/DOI/标题定位当前会话 PDF 的最相关原文页。
     - [app/src/components/synthesis-view.tsx](../app/src/components/synthesis-view.tsx) 与 [app/src/components/citation-checker-panel.tsx](../app/src/components/citation-checker-panel.tsx)：新增侧边栏「分析归纳」页，顶部切换「文献对比表」与「引用核查」；对比表支持点单元格在右侧抽屉高亮原文页并导出 Markdown / CSV / JSON。
- **验证**：`app/` 下 `npm run build` 与 `npm run lint:copy` 通过；`scripts/check_release_consistency.py` 通过；新增/改动文件全部为 UTF-8 + LF；阶段 3、SI 与引用核查定向测试（`test_si_parser.py`、`test_citation_checker.py`、`test_pdf_synthesis.py`、`test_synthesis_desktop.py`、`test_source_hygiene.py`、`test_agent_chat.py`、`test_app_server.py`）`78 passed`。

## 2026-12-07：吸收可溯源数据抽取与引用核查设计，定稿「分析归纳」纲领与验收标准

- **背景**：参考 Google DeepMind 为 Antigravity Scientific Literature 插件公布的 Dataset Curator / Curated Dataset Viewer / Citation Checker 实践，结合 LitLoop 独立桌面工作台与多通道订阅全文下载的差异化优势，将此前 [CHARTER.md](../CHARTER.md) 中长期悬空的「分析归纳」验收标准正式定稿，并明确写作阶段的引用核查路线。
- **原写法留档**：原 `CHARTER.md` 中「分析归纳」验收标准为「待定（开工前和用户确认）」，设计要点仅写「提供本地 PDF 转 Markdown、抽取要点生成结构化对比表并记录来源与页码定位」。
- **新设计决定（用户同意吸收写入纲领）**：
  1. **先对齐 Schema 再抽取**：在现有 6 列材料/化学对比表底座（[src/litloop/extractors/synthesis.py](../src/litloop/extractors/synthesis.py)）上升级为可自定义列、单位与实验条件的 JSON Schema，同时保留默认模板，以覆盖更广泛的理工科场景。
  2. **正文与补充材料（SI）联合抽取**：结合带 `[p.N]` 页码锚点的正文、图注与 Supporting Information（PDF / Excel / Word 表格），缺失字段严格填「文中未见」。
  3. **单元格级强溯源与交互查看器**：每格绑定「归一化值 + 原文逐字摘录（`quote`）+ 精确坐标（页码/表/图/SI 单元格）」，桌面端支持点单元格直接回跳并高亮原文片段。
  4. **新增 V2「引用核查」环节**：复用 LitLoop 现有的 Crossref/OpenAlex 校验与高校订阅全文下载底座，对论文草稿执行「文献真伪核对 + 被引全文论断支撑度审计」两层核查。

## 2026-11-27：完善桌面端持久化轮转日志、HTTP/前端错误遥测与诊断包串联

- **背景**：本地实测与用户排障此前仅靠内存最近 400 行日志与临时控制台输出，重启或前端异常后缺少跨会话记录。
- **改动**：
  1. [src/litloop/log.py](src/litloop/log.py)：内存环形缓冲扩至 1000 行，新增 `enable_file_logging()`（默认写入 `<DATA_DIR>/logs/litloop.log`，5 MB × 5 轮转，UTF-8）、`tail_file()`、`disable_file_logging()` 与凭据脱敏过滤器 `_RedactFilter`（自动遮蔽 `Bearer`、`sk-...`、`api_key=`、`X-LitLoop-Token`）。
  2. [src/litloop/desktop/server.py](src/litloop/desktop/server.py)：启动时开启文件日志并记录版本/PID/端口/数据目录；HTTP 中间件记录全部 `4xx/5xx`、`POST/DELETE` 与耗时 ≥500 ms 的慢请求（安静轮询 GET 不刷屏）；新增 `POST /api/client-log` 接收前端全局未捕获异常。
  3. [app/src/lib/api.ts](app/src/lib/api.ts) 与 [app/src/main.tsx](app/src/main.tsx)：新增 `reportClientError()` 并绑定 `window.error` / `unhandledrejection`。
  4. [src/litloop/diagnostics.py](src/litloop/diagnostics.py)：诊断包纳入 `logs` 目录统计与 `tail_file(1000)` 持久化日志。

## 2026-11-27：接通 Tauri v2 应用内自动更新与签名公钥配置

- **背景**：[.github/workflows/release.yml](.github/workflows/release.yml) 与 [scripts/prepare_release.py](scripts/prepare_release.py) 已支持在 `TAURI_SIGNING_PRIVATE_KEY` 存在时生成 `.exe.sig` 与 `latest.json`，但此前未生成密钥对，且桌面壳未接入 `tauri-plugin-updater` / `tauri-plugin-process`。
- **改动**：
  1. 生成 Ed25519 签名密钥对（私钥存本机 `~/.tauri/litloop.key` 并上传仓库 Secret `TAURI_SIGNING_PRIVATE_KEY`，公钥写入 [app/src-tauri/tauri.conf.json](app/src-tauri/tauri.conf.json) `plugins.updater.pubkey`，更新端点指向 GitHub Releases `latest.json`）。
  2. [app/src-tauri/Cargo.toml](app/src-tauri/Cargo.toml)、[app/src-tauri/src/lib.rs](app/src-tauri/src/lib.rs) 与 [app/src-tauri/capabilities/default.json](app/src-tauri/capabilities/default.json)：接入 `tauri-plugin-updater` 与 `tauri-plugin-process`（含 `updater:default` 与 `process:allow-restart` 权限）。
  3. [app/src-tauri/tauri.updater.json](app/src-tauri/tauri.updater.json) 与 [scripts/build_release.py](scripts/build_release.py)：仅在设置 `TAURI_SIGNING_PRIVATE_KEY` 时启用 `createUpdaterArtifacts: true`，保证本地无私钥开发打包不受阻。
  4. [app/src/components/settings-view.tsx](app/src/components/settings-view.tsx)：设置页「版本与更新」发现新版本时，在桌面端新增「下载并安装更新」按钮（实时显示下载进度并在完成后调用 `relaunch()` 重启安装），保留原浏览器下载链接兜底。

## 2026-11-27：路线 B 核心闭环（定期追踪并回评分 + 系统综述复现与双人一致性 + 短清单按篇流水线 + 停止规则结项）

- **用户决定（停止规则结项）**：确认维持现行停止规则不改（三个材料集重放「连续 2 批才停」均多读 0 篇有效文献），从 `TODO.md`「待用户决定」结项。
- **改动**：
  1. **定期追踪闭环（B1）**：[src/litloop/search/watches.py](src/litloop/search/watches.py) 新增 `merge_into_session()`，去重并复用原会话纳入标准、用户纠偏示例与 steering notes 调用 `scorer.score_papers()` 评分后并回原筛选会话（未配置内置模型时以「中」直接并入）；[src/litloop/desktop/server.py](src/litloop/desktop/server.py) 新增 `POST /api/watches/{wid}/merge`，[app/src/components/history-view.tsx](app/src/components/history-view.tsx)「追踪」卡片新增「并回筛选并评分」与直达筛选页按钮。
  2. **系统综述复现与双人筛选一致性（B2）**：[src/litloop/agents/runner.py](src/litloop/agents/runner.py) 与 [src/litloop/search/deep.py](src/litloop/search/deep.py) 完整记录检索参数、数据源与 `litloop_version`；[src/litloop/search/screening.py](src/litloop/search/screening.py) 扩展 `prisma()` / `prisma_markdown()` 复现存档段，并新增 `export_blind_review()` 与 `compare_reviewers()`（计算 Cohen's κ 与分歧清单）；[src/litloop/citations/session_export.py](src/litloop/citations/session_export.py) 新增 `reproducibility_export()` 与 `blind_review_export()`；[src/litloop/desktop/server.py](src/litloop/desktop/server.py) 与 [app/src/components/history-view.tsx](app/src/components/history-view.tsx) 接入复现存档、导出盲评包、导入双人对比与分歧一键仲裁。
  3. **短清单按篇流水线推进（B3）**：[src/litloop/download/pipeline.py](src/litloop/download/pipeline.py) 改造 `run_scihub_then_single()`（`rounds="all"`），跳过 Sci-Hub 的新文献与 Sci-Hub 失败文献立即入队逐篇通道，单浏览器 worker 串行推进不争用，取消信号安全中断未启动条目；顺手清理 [src/litloop/desktop/download_jobs.py](src/litloop/desktop/download_jobs.py) 中重复定义的 `retry_failed()`。

## 2026-11-27：首次引导与网络设置加入学术站点分流测速与动态 `host_proxy_hosts` 推荐

- **背景**：高校透明加速（如 `scholar.buaa.edu.cn`）与个人代理混用时，不同出版商的直连/代理连通性与延迟差异很大（例如实测中 SAGE 直连失败而代理 325 ms、arXiv 直连 11.8 s 而代理 787 ms，但 ScienceDirect/Springer/Wiley 在校园网下必须直连以保留机构 IP 权限）。手动维护 `host_proxy_hosts` 门槛过高。
- **改动**：
  1. [src/litloop/institutional/proxy_check.py](src/litloop/institutional/proxy_check.py)：新增 `ACADEMIC_PROBE_SITES`（15 个常用出版商/预印本站点，区分 `campus_sensitive`）、`detect_local_proxy()`（优先使用已配置的 `host_proxy_url`，其次系统代理，最后探测 `10808/7890/7897/10809/1080/10801`）、`_probe_one_url()`（`Session.trust_env = False` 隔离直连与代理探测）、`recommend_site_route()`（校园网下权限敏感站点只要直连可达就保留直连；直连失败或非权限敏感站点满足 `direct >= 2000 ms` 且 `direct >= 2 * proxy` 时推荐代理）与 `probe_academic_routes()`。
  2. [src/litloop/desktop/server.py](src/litloop/desktop/server.py) 与 [src/litloop/desktop/settings.py](src/litloop/desktop/settings.py)：新增 `POST /api/network/route-benchmark` 与 `POST /api/network/host-proxy`，并更新首次引导网络步骤提示。
  3. [app/src/lib/api.ts](app/src/lib/api.ts) 与 [app/src/components/settings-view.tsx](app/src/components/settings-view.tsx)：新增 `RouteBenchmarkCard` 挂载在 `network` 分组（同时覆盖首次引导与「设置 → 网络」），支持一键测速、勾选微调与一键写入 `host_proxy_hosts` / `host_proxy_url`。

## 2026-11-27：接入 `truststore` 自动信任操作系统根证书（兼容高校透明学术加速网关）

- **背景**：高校开通的国际学术资源透明加速服务（如北航 `scholar.buaa.edu.cn`，覆盖 ScienceDirect、Springer、Wiley、SAGE、Taylor & Francis 等主流出版商）通过下发校方中间 CA 证书实现免个人代理直达。其配套命令行工具不兼容 Python 3.13/3.14（而 LitLoop 安装包内置 Python 3.14），且 Python `requests` 默认只信任 `certifi`，会在透明网关下报 `CERTIFICATE_VERIFY_FAILED`。
- **改动**：
  1. [pyproject.toml](pyproject.toml) 新增核心依赖 `truststore>=0.10`；
  2. [src/litloop/__init__.py](src/litloop/__init__.py) 新增 `_enable_system_certs()`，在包初始化时自动调用 `truststore.inject_into_ssl()` 信任系统证书库（支持 `LITLOOP_SYSTEM_CERTS=0` 关闭，自动避让 ZCode 合并 CA，缺库或异常时静默降级）；
  3. [src/litloop/optional.py](src/litloop/optional.py) 在调用 `uv pip install` 时默认注入 `UV_NATIVE_TLS=true`，使安装可选组件同样信任系统根证书。

## 2026-11-26：Zotero 桥接（zotero-mcp）加入设置页「可选组件」一键隔离安装

- **背景**：内置 Agent 虽已摆脱对外部 AI 客户端的依赖，但推送 Zotero 仍需通过 [src/litloop/zotero/bridge.py](src/litloop/zotero/bridge.py) 调用 `zotero-mcp`。新安装桌面端的新用户本机若未装过 `zotero-mcp-server`，归档环节会被卡住。
- **方案**：在 [src/litloop/optional.py](src/litloop/optional.py) 新增 `"zotero_mcp"` 组件，并引入独立目录隔离（`isolated: True`，安装至 `<data dir>/components/zotero_mcp`），既复用内置 `uv` 且兼容 Windows 嵌入式 Python，又避免其依赖污染 LitLoop 主进程环境。
- **改动**：
  1. [src/litloop/optional.py](src/litloop/optional.py)：新增 `component_dir()`、`_verify_isolated()` 与 `"zotero_mcp"` 组件定义（`zotero-mcp-server`，约 20 MB）；安装成功后自动调用 `zotero.client.reset_discovery()` 清空缓存。
  2. [src/litloop/zotero/client.py](src/litloop/zotero/client.py) 与 [src/litloop/zotero/bridge.py](src/litloop/zotero/bridge.py)：`discover_zotero_mcp()` 支持探测隔离目录并在空缓存后免重启重新识别；`_run_bridge()` 透传 `sys_path`，`bridge._setup()` 在引入 `zotero_mcp` 前插入 `sys.path`。
  3. [src/litloop/desktop/settings.py](src/litloop/desktop/settings.py) 与 [app/src/components/zotero-view.tsx](app/src/components/zotero-view.tsx)：在「可选组件 → Zotero 桥接」与「Zotero → zotero-mcp」两处均提供状态检测与一键安装按钮，Zotero 页面顶部提示同步引导至设置页一键安装。

## 2026-11-26：内置 Agent 主链路优化（包 A 检索对齐与前置修复 + 包 B 筛选稳健性/内置摘要翻译/批量改判卡 + 包 C 下载与 Zotero 感知闭环）

- **背景**：在内置 Agent 阶段 1/2 落地后，补齐与 MCP 工具及桌面端的链路对齐，覆盖检索过滤、思考模型兼容、内置摘要翻译、批量改判交互及下载/Zotero 闭环。
- **改动**：
  1. **包 A（检索对齐与前置修复）**：
     - [src/litloop/agents/runner.py](src/litloop/agents/runner.py)：快速查找透传 `max_cas_zone`、`max_jcr_quartile`、`exclude_warning` 并修复多组检索词过早 `break` 缺陷（按 `per_query` 逐条执行后用 `quick._take_in_turns()` 交错去重截取）；深度检索将期刊过滤转为偏好标准追加去重到 `criteria`，支持 `seed_collection` 合并 Zotero 分类种子，无种子时由评分模型从前 3 组检索词交错候选中经 `_select_seeds()` 精选 1–3 篇代表作。
     - [app/src/lib/api.ts](app/src/lib/api.ts) 与 [app/src/components/agent-drawer.tsx](app/src/components/agent-drawer.tsx)：修正 `agentChatApi.stream()` 路径缺失 `/stream` 后缀的缺陷；流式生成期间临时动作卡（`messageId <= 0`）禁用确认/取消按钮。
  2. **包 B（筛选稳健性、内置摘要翻译与批量改判卡）**：
     - [src/litloop/agents/client.py](src/litloop/agents/client.py)、[src/litloop/agents/scorer.py](src/litloop/agents/scorer.py) 与 [src/litloop/agents/runner.py](src/litloop/agents/runner.py)：新增 `strip_thinking()` 剥离 `<think>...</think>`（含未闭合截断），`plan_search()` 与 `_parse_chunk_ratings()` 解析 JSON 前先剥离思考标签；`_parse()` 与 `chat_stream()` 分离 `reasoning_content` 至 `reasoning`/`on_reasoning`；新增 `recommended_concurrency()`（本地 Ollama 1 路、云端 3 路）与 429 轻度退避；无摘要文献禁止直接判「不相关」，保守评「中」/「低」并注明「仅凭标题：」。
     - [src/litloop/desktop/translate.py](src/litloop/desktop/translate.py)、[src/litloop/desktop/settings.py](src/litloop/desktop/settings.py) 与 [src/litloop/desktop/server.py](src/litloop/desktop/server.py)：新增 `"builtin"` 翻译提供方及 `is_ready()`，默认 `"agent"` 在已配置内置模型时亦可直接按需翻译摘要并经 `strip_thinking()` 清理。
     - [src/litloop/agents/chat_agent.py](src/litloop/agents/chat_agent.py)、[app/src/components/agent-drawer.tsx](app/src/components/agent-drawer.tsx) 与 [app/src/App.tsx](app/src/App.tsx)：SSE 透传 `reasoning` 并在助手气泡上方可折叠展示；新增 `propose_batch_screen`（`kind="batch_screen"`）批量改判确认卡（支持单条取消勾选与即时刷新列表）；`SimpleMarkdown` 将 `[#n]` 渲染为可点击定位芯片；「停止生成」保留已输出的半段流式文本。
  3. **包 C（下载与 Zotero 感知闭环）**：
     - [src/litloop/desktop/download_jobs.py](src/litloop/desktop/download_jobs.py)：新增 `retry_failed()` 抽取指定任务中失败的文献，保留原 `session` 与 `zotero_target` 发起重试任务。
     - [src/litloop/agents/chat_agent.py](src/litloop/agents/chat_agent.py)：新增只读感知工具 `get_download_status()` 与 `get_zotero_status()`；扩展 `propose_download`（解析当前会话筛选结果、跳过本机已下文献并附标题预览）、新增 `propose_retry_download`（`kind="retry_download"`，支持失败重试与启动出版商队列），并在 `build_context_block()` 注入关联下载任务与待推送 Zotero 概况。
     - [app/src/lib/api.ts](app/src/lib/api.ts)、[app/src/components/agent-drawer.tsx](app/src/components/agent-drawer.tsx) 与 [app/src/App.tsx](app/src/App.tsx)：前端渲染 `download` 跳过提示与标题预览、`retry_download` 确认卡及确认执行后的状态提示。
- **验证**：全量 `pytest -q` 输出 `1319 passed, 3 skipped, 1 warning`，`scripts/check_release_consistency.py`、`npm run build`、`npm run lint:copy` 及全量 LF 校验均通过。

## 2026-11-25：内置 Agent 深水区加固（429/5xx 重试、草稿迁移、上下文裁剪与安全 Markdown 渲染）

- **改动**：
  1. [src/litloop/agents/client.py](src/litloop/agents/client.py)：`_post()` 与 `chat_stream()` 对 `HTTP 429`（优先尊重 `Retry-After` 响应头）及 `500/502/503/504` 增加最多 3 次指数退避重试（上限 15 秒，覆盖 `requests` 与流式/非流式 `curl` 回退路径），`400/401/403` 立即失败不重试。
  2. [src/litloop/agents/chat_agent.py](src/litloop/agents/chat_agent.py)：`list_papers` 的 `decision` 过滤参数对齐 `selected`/`rejected`/`undecided` 并兼容 `include`/`exclude` 别名；`execute_action()` 修复 `start_search` 的 `queries`/`core_terms` → `planned_queries`/`planned_core_terms` 映射与 `from_draft` 标记，以及 `resume_search` 的 `steering_note` 写入 `target_session`；`stream_chat_turn()` 增加 `_trim_history`（12000 字预算）与只读工具返回值封顶截断（8000 字）。
  3. [src/litloop/desktop/agent_runner.py](src/litloop/desktop/agent_runner.py)：`start()` 与 `_run_builtin()`/`_follow()` 通过 `_maybe_migrate_draft()` 在捕获到新 `session` 时幂等迁移 `"__draft__"` 对话与纠偏备注。
  4. [app/src/components/agent-drawer.tsx](app/src/components/agent-drawer.tsx)：新增零外部依赖、无 `dangerouslySetInnerHTML` 的 `SimpleMarkdown` 组件渲染助手消息（支持加粗、斜体、标题、列表、代码块、表格与仅允许 `http(s)://` 的链接）。

## 2026-11-24：内置 Agent 阶段 2 落地（SQLite v2 会话记忆、双协议 SSE、Ctrl+L 抽屉与分级确认卡）

- **改动内容**：
  1. **SQLite v2 会话级持久化**：[src/litloop/db.py](src/litloop/db.py) 将 `DB_SCHEMA` 升至 `2` 并新增 `_migrate_v2`，创建 `agent_messages` 与 `steering_notes` 表（无外键约束以支持 `"__draft__"` 草稿会话），导出 `list_agent_messages`、`add_agent_message`、`update_agent_action`、`clear_agent_messages`、`migrate_agent_session`、`list_steering_notes`、`add_steering_note`、`remove_steering_note`（同步更新 [docs/APP_DATA.md](docs/APP_DATA.md)）。
  2. **双协议 SSE 流式输出**：[src/litloop/agents/client.py](src/litloop/agents/client.py) 新增 `chat_stream()`，支持 OpenAI 与 Anthropic 双协议 SSE 增量文本（`on_delta`）、增量 `tool_calls`/`input_json_delta` 与 `usage` 解析、普通 JSON 响应降级及 `curl -sSN --no-buffer` 流式回退。
  3. **分级权限主对话引擎与纠偏续跑**：新建 [src/litloop/agents/chat_agent.py](src/litloop/agents/chat_agent.py)（并在 [src/litloop/agents/__init__.py](src/litloop/agents/__init__.py) 导出、`docs/LAYOUT.md` 登记），实现 `build_context_block()`（注入当前会话进度、纠偏备注与右侧正在浏览的文献）、4 个只读工具自动执行与 5 个 `propose_*` 工具转为 `pending` 动作确认卡、`stream_chat_turn()` 实时流式生成与 `execute_action()` 执行确认；[src/litloop/desktop/agent_runner.py](src/litloop/desktop/agent_runner.py) 的 `resume()` 在走内置 Agent 时自动合并 SQLite 活跃 `steering_notes` 注入 `run_builtin_resume`。
  4. **桌面后台接口与前端 `Ctrl+L` 常驻抽屉**：[src/litloop/desktop/server.py](src/litloop/desktop/server.py) 新增 `/api/agent/chat/{session_id}`、`/stream`（SSE）、`/clear`、`/api/agent/actions/confirm`、`/cancel`、`/api/agent/steering/{session_id}` 与 `DELETE /api/agent/steering/{note_id}`；[app/src/lib/api.ts](app/src/lib/api.ts)、新建 [app/src/components/agent-drawer.tsx](app/src/components/agent-drawer.tsx) 与 [app/src/App.tsx](app/src/App.tsx) 落地右侧可折叠 `380px` 对话抽屉（`Ctrl+L` / `Cmd+L` 切换并记忆状态、纠偏备注芯片、SSE 实时渲染、5 类可编辑动作确认卡及执行后联动刷新）。
- **验证**：新增 [tests/test_agent_chat.py](tests/test_agent_chat.py) 并补充 `test_db.py`、`test_app_server.py`、`test_agent_builtin.py`；全量 `pytest -q` 输出 `1300 passed, 3 skipped, 1 warning`，`scripts/check_release_consistency.py`、`scripts/import_smoke.py`、`scripts/smoke_app.py`、`npm run build`、`npm run lint:copy` 全部通过（全部修改与新增文件为纯 LF）。

## 2026-11-24：内置 Agent 阶段 1 落地（默认 builtin、9 家服务商预设、5×3 并发评分与费用统计）

- **改动内容**：
  1. **默认后端切换与设置/引导前置**：[src/litloop/config.py](src/litloop/config.py) 将 `DEFAULT_CONFIG["agent_backend"]` 改为 `"builtin"` 并新增 `builtin_agent_preset`（老用户已有显式配置不受影响）；[src/litloop/desktop/settings.py](src/litloop/desktop/settings.py) 将 `builtin_agent` 移至 `agent`（「外部 Agent（可选）」）之前、纳入首次使用引导 `STEPS` 首位与 `_CONFIGURED`；[app/src/components/settings-view.tsx](app/src/components/settings-view.tsx) 与 [app/src/App.tsx](app/src/App.tsx) 将设置默认页及左侧导航调整为内置 Agent 优先。
  2. **9 家常见服务商一键预设**：[src/litloop/agents/client.py](src/litloop/agents/client.py) 新增 `PROVIDER_PRESETS` 与 `get_preset()`（DeepSeek、通义千问、Kimi、智谱 GLM、硅基流动、OpenAI、Anthropic、OpenRouter、本地 Ollama）；[src/litloop/desktop/server.py](src/litloop/desktop/server.py) 新增 `GET /api/builtin-agent/presets` 与 `POST /api/builtin-agent/preset`（不覆盖已有 API Key）；[app/src/components/settings-view.tsx](app/src/components/settings-view.tsx) 在「内置 Agent」分组上方展示一键预设卡片与申请 Key 外链。
  3. **5×3 并发评分子流水线、Few-shot 纠偏与摘要修复**：新建 [src/litloop/agents/scorer.py](src/litloop/agents/scorer.py) 实现 `collect_user_feedback()` 与 `score_papers()`（每片 5 篇 × 3 路并发、摘要截断 1200 字、缺漏/解析失败单片重试 1 次、锁内 `on_chunk_done` 落盘与 `stop_event` 取消）；[src/litloop/agents/runner.py](src/litloop/agents/runner.py) 新增 `run_builtin_search()` 与 `run_builtin_resume()`（注入用户手动修正评分作为 Few-shot 样本）并接入 [src/litloop/desktop/agent_runner.py](src/litloop/desktop/agent_runner.py)；[src/litloop/agents/tools.py](src/litloop/agents/tools.py) 修复 `_brief()`，补充传给模型的 `abstract`（截断至 800 字）、`abstract_missing` 与 `journal_rank`。
  4. **Token 累计与参考费用展示**：`client.py` 新增 `normalize_usage()` 与 `estimate_cost()`；`plan_search()`、`run_task()`、`run_builtin_search()`、`run_builtin_resume()` 累计并输出 `usage`；`agent_runner.py` 将 `usage` 持久化到 `agent_runs/<id>.json`（同步更新 [docs/APP_DATA.md](docs/APP_DATA.md)）；[app/src/components/search-view.tsx](app/src/components/search-view.tsx) 与 [app/src/components/progress-strip.tsx](app/src/components/progress-strip.tsx) 展示方案规划、运行记录与对话详情的 Token 消耗和参考费用。
- **验证**：新增 [tests/test_builtin_scorer.py](tests/test_builtin_scorer.py) 并更新 `test_agent_builtin.py`、`test_agent_runner.py`、`test_harnesses.py`、`test_onboarding.py`、`test_app_server.py`；`scripts/check_release_consistency.py`、`scripts/import_smoke.py`、`scripts/smoke_app.py`、`npm run build`、`npm run lint:copy` 均通过。

## 2026-11-24：内置 Agent 架构设计共识（混合执行、分级确认、会话持久化与三期路线）

- **经与用户逐项确认，确定后续内置 Agent 的 7 项核心架构决策**：
  1. **产品交互形态**：保留「结构化工作台 + 键盘速筛（`↑`/`↓`/`1`–`4`/`空格`）」的主体界面，新增**右侧可折叠 Agent 对话抽屉**（快捷键 `Ctrl+L` 或顶部按钮切换，宽屏记忆上次开关状态），既不挤占速筛阅读空间，又支持随时自然语言提问、发起检索或纠偏。
  2. **执行架构（混合架构）**：主对话 Agent 走轻量 Tool-Calling 负责沟通、规划检索词、解释结果与调度；批量文献摘要评分与后续 PDF 全文抽取交给后端**确定性并发子流水线**执行，避免几十篇长摘要塞爆主对话上下文。
  3. **分级权限与动作确认卡**：只读与分析操作（查会话进度、拟检索方案、读已下 PDF 问答/抽表）直接执行；会消耗积分或写外部状态的操作（启动深度检索、修改标准续跑下一批、发起下载、推送 Zotero、写术语表）在对话内弹出可编辑确认卡，经用户点击确认后执行；**永不替用户做最终纳入/排除决定**。
  4. **上下文作用域与记忆存储**：按检索会话在 SQLite 持久化独立对话历史（`agent_messages`）与纠偏备注，切换课题互不串台；发消息时自动注入当前会话进度及右侧正在浏览的文献摘要/评分，支持直接追问当前论文或微调下批方向。
  5. **并发评分子流水线与纠偏策略**：采用**每片 5 篇 × 3 路并发**，每片完成即落盘并刷新界面，个别分片 JSON 异常或漏评自动针对缺项重试；评分请求注入原始纳入标准、对话纠偏备注与**用户最近手动修正的评分 Few-shot 样本**；同步修复 [src/litloop/agents/tools.py](src/litloop/agents/tools.py) 快速查找未向模型传递摘要的缺陷。
  6. **模型配置、流式输出与费用透明**：沿用简洁单套配置字段，新增主流服务商一键预设（DeepSeek、通义千问、Kimi、智谱 GLM、硅基流动、OpenAI、Anthropic、OpenRouter、本地 Ollama），一键填充地址与推荐规划/评分模型；对话栏支持 SSE 流式输出（兼容 `curl` 回退）；累计 Token 并在已知单价模型上显示参考费用。
  7. **默认切换与老用户保护**：新用户默认切为 `builtin` 并将内置 Agent 配置前置到首次使用引导；已有 `config.json` 显式配置过外部 Agent 的老用户保持不覆盖。
- **三期落地路线**：
  - **阶段 1（地基与开箱体验）**：默认切 `builtin`（保护老用户配置）+ 首次引导前置 + 服务商一键预设 + 5×3 并发评分子流水线/Few-shot 纠偏/修复快速查找传摘要 + Token 与估算费用展示。
  - **阶段 2（常驻对话栏与交互闭环）**：SQLite 会话级 `agent_messages` / `steering_notes` 持久化 + `client.py` SSE 流式输出 + 右侧可折叠 `Ctrl+L` 对话抽屉 + 对话内分级动作确认卡。
  - **阶段 3（PDF 全文问答与分析归纳）**：接入已下载 PDF → Markdown（带页码）的只读阅读与并发抽取工具，落地对话追问单篇全文与「分析归纳」结构化对比表。

## 2026-11-24：项目定位调整为独立桌面工具（内置 Agent 为主，外部 Agent / MCP 为可选联动）

- **原设计**：2026-10-15/16 纲领将 LitLoop 定位为围绕 MCP 的 Agent 工具 + 可视化 app，后端 A（外部 Agent 命令）与后端 B（内置 Agent）并列、默认后端为 `command`，分析归纳交由宿主 Agent 完成。
- **新决定（用户确认）**：正式将定位转为**独立桌面文献研究工具**，加强内置 Agent 的核心权重并将其作为默认主路径，将外部 Agent 协同与 MCP 服务器保留为可选附加功能。
- **理由**：
  1. 降低广大科研用户的使用门槛：无需预装 Claude Code / Codex / DeepSeek Harness 或配置 `mcp.json`，下载安装包并填入模型 API Key（或连本地 Ollama）即可走完全流程。
  2. 规避外部 Harness 接口碎片化与无法反向回调的摩擦，在桌面端完全掌控检索规划/打分分模、并发提速、会话级自然语言纠偏与后续 PDF 分析归纳闭环。
  3. 保留已落地的 21 个 MCP 工具与外部 Harness 自动探测/一键同步能力，继续服务已有外部 Agent 工作流的用户并保留社区分发入口。
- **演进重点**：
  1. 第一步：默认后端切换为 `builtin` 并前置到首次使用引导，新增常见模型服务商一键预设（DeepSeek、通义千问、Kimi、智谱 GLM、硅基流动、OpenRouter、Ollama 等）与 Token / 估算费用展示，外部 Agent 与 MCP 联动收进可选设置。
  2. 第二步：为内置 Agent 补齐会话级续接记忆与自然语言纠偏、摘要小批并发评分与实时落盘提速，并依托内置 Agent 落地「分析归纳」结构化对比表。

## 2026-11-24：修复 WebView2 158+ Private Network Access 预检被拒与桌面端启动握手加固

- **根因**：Windows 桌面端 WebView2 升级至 158+（实测 `158.0.4370.21`）后，会将 `http://tauri.localhost` 对 `http://127.0.0.1:<port>` 的本地请求视为私有网络访问，在每次请求前先发送带 `Access-Control-Request-Private-Network: true` 的 `OPTIONS` 预检。Starlette `CORSMiddleware` 默认 `allow_private_network=False`，直接返回 `400 Disallowed CORS private-network`，导致 WebView2 丢弃后续真实请求，前端全部报「无法连接后台」。此外原先 `allow_methods` 未包含追踪删除接口所需的 `DELETE`。
- **修复**：
  1. [src/litloop/desktop/server.py](src/litloop/desktop/server.py)：`create_app()` 中通过 `inspect.signature(CORSMiddleware.__init__)` 检测是否支持 `allow_private_network`；支持时传入 `allow_private_network=True` 并开启 `["GET", "POST", "DELETE"]`，若搭配旧版 Starlette 则在 `require_token` 中间件对带 `Access-Control-Request-Private-Network: true` 的请求补写 `Access-Control-Allow-Private-Network: true`。
  2. [app/src-tauri/src/lib.rs](app/src-tauri/src/lib.rs)：`start_backend()` 读到端口号后使用 `TcpStream::connect_timeout` 确认 `127.0.0.1:<port>` 已进入监听态再返回 `BackendInfo` 给前端。
  3. [app/src/lib/api.ts](app/src/lib/api.ts)：`getBackend()` 在调用失败时清除缓存句柄 `backend = null` 以便重试；`call()` 对幂等 `GET` 请求在遇到网络层异常时增加最多 3 次短间隔退避重试（`100ms` / `250ms` / `500ms`）。
  4. [tests/test_app_server.py](tests/test_app_server.py) 与 [scripts/smoke_app.py](scripts/smoke_app.py)：补充模拟 WebView2 `Origin: http://tauri.localhost` + `Access-Control-Request-Private-Network: true` 的 `GET` / `DELETE` 预检回归测试与冒烟检查。
- **实测验证（2026-11-24）**：通过 `LITLOOP_PYTHON` 指向开发环境 Python 真实启动本机 `D:\Program Files\LitLoop\litloop-app.exe`（PID 18092，后台监听 `127.0.0.1:58591`），WebView2（PID 20964）成功建立多条连接并完成请求；向真实后台发送 `GET /api/sessions` 与 `DELETE /api/watches/1` 的 `OPTIONS` PNA 预检均返回 `200` 且含 `access-control-allow-private-network: true` 与 `access-control-allow-methods: GET, POST, DELETE`。

## 2026-11-23：五项 Harness 交互决策落地（自动探测、MCP 注入与一键同步、原对话续接与对话详情透明化）

- 背景：桌面端调起外部 Agent（后端 A）原先只靠手填 `agent_command` / `agent_args`（默认 `claude -p`），每次「由 Agent 继续」都重新启动一个无记忆的新进程，且在外部对话窗口（Claude Code / WorkBuddy / DeepSeek Harness）发起的会话与在 app 内发起的会话混用同一个续跑按钮，用户也看不到发给 Agent 的提示词与最终回复。按与用户对齐的五项交互决策一次性落地：
  1. **6 种 Harness 自动探测与运行时注入（[src/litloop/desktop/harnesses.py](src/litloop/desktop/harnesses.py)）**：
     - 新增配置项 `agent_harness`（默认 `"auto"`，可选 `"auto"`、`"claude"`、`"workbuddy"`、`"dsh"`、`"codex"`、`"builtin"`、`"custom"`）。
     - `detect_harnesses()` 自动探测本机 Claude Code（PATH / `~/.local/bin` / npm）、WorkBuddy（Windows 注册表与安装目录下的 `WorkBuddyAI.exe` + `codebuddy-lite-wb.mjs`，运行时注入 `ELECTRON_RUN_AS_NODE=1`）、DeepSeek Harness（`dsh.cmd --profile headless --json`）、Codex CLI（`codex exec --json`）、内置 Agent 与自定义命令。
     - `build_invocation()` 在 `agent_runs/` 下自动生成运行时 `litloop-mcp.json`（供 Claude Code / WorkBuddy `--mcp-config` 注入）或 `litloop-dsh.patch.yml`（从 `~/.dsh/profiles/desktop/cordis.patch.yml` 同步 `llm-*` 模型配置并注入 `mcp-litloop`），无需用户先手动改全局配置即可在 app 内直接调用。
  2. **一键同步全局 MCP 与技能（`sync_harness` 与 `/api/harnesses/{id}/sync`）**：
     - 在「设置 → Agent」卡片提供「一键配置 / 重新同步配置」，将当前 Python 解释器的 `litloop` MCP 服务与 `skills/litloop/SKILL.md`（及 `reference.md`）幂等写入 `~/.claude.json`、`~/.workbuddy-ai/mcp.json`、`~/.dsh/profiles/{desktop,headless}/cordis.patch.yml` 或 `~/.codex/config.toml` 及对应 `skills/litloop/` 目录。
  3. **多 Harness JSONL 流解析与原对话续接（[src/litloop/desktop/agent_runner.py](src/litloop/desktop/agent_runner.py)）**：
     - `_read()` 同时解析 Claude/WorkBuddy `stream-json`（`session_id`）、DeepSeek Harness（`type: "session"` 的 `sessionId`、`status`、`tool_call`/`tool_result`、`final`）与 Codex CLI（`thread.started` 的 `thread_id`、`item.started`/`item.completed`），将外部对话 ID 存入 `agent_runs/<run>.json` 的 `agent_session`。
     - `resume()` 对 app 发起且带 `agent_session` 的会话自动通过 `--resume <id>`（Claude/WorkBuddy）、`--session-id <id>`（DSH）或 `exec resume <id>`（Codex）续接**同一个原对话**（`resumed_chat=True`），并发送精简的 `continuing_conversation=True` 提示词；支持 `force_new=True` 新开后台对话。
  4. **区分「app 发起」与「外部对话发起」会话（`session_origin`）**：
     - `GET /api/sessions/{session}` 返回 `origin`（`source: "app" | "external"`、`harness_label`、`agent_session`、`can_resume_same_chat`、用户手动改评篇数 `changed_ratings` 及外部粘贴指令 `continue_prompt`）。
     - 筛选页进度条（[app/src/components/progress-strip.tsx](app/src/components/progress-strip.tsx)）对外部发起的会话主按钮改为「复制『继续』指令（回原对话粘贴）」，并提供「在 app 后台接手继续」次要按钮；对 app 发起且可续接的会话显示「由 Agent 继续（原对话）」。
  5. **设置页 Harness 卡片与对话详情透明化**：
     - [app/src/components/settings-view.tsx](app/src/components/settings-view.tsx) 在 Agent 分组顶部展示 `HarnessCards`（安装状态、MCP/技能状态、一键配置、选用切换），非 `custom` 模式下折叠底层命令参数。
     - [app/src/components/search-view.tsx](app/src/components/search-view.tsx) 与 `progress-strip.tsx` 展示执行 Harness 徽章（及 `· 续接` 标记）和可展开的「对话详情」（外部对话 ID、发送的完整 Prompt 与 Agent 最终回复）。
- 验证：
  - 新增 [tests/test_harnesses.py](tests/test_harnesses.py)，连同 `test_app_server.py`、`test_agent_runner.py`、`test_app_types.py` 共 `54 passed`；本机实测同时探测到 Claude Code、WorkBuddy 与 DeepSeek Harness。
  - `scripts/check_release_consistency.py`、`scripts/import_smoke.py`（`34/34`）、`scripts/smoke_app.py`、`npm run build` 与 `npm run lint:copy` 全部通过。

## 2026-11-23：MSI 向导左蓝右白位图、TUN 代理与翻译回退、深度检索去重展开并发布 `1.18.5`

- **MSI 向导高对比度位图**：更新 [scripts/make_installer_images.py](scripts/make_installer_images.py) 的 `dialog()`，将 `app/src-tauri/icons/wix-dialog.bmp`（`493×312`）由全幅深蓝底改为左侧 `164×312` 蓝色渐变品牌栏 + 右侧 `329×312` 纯白文字区，解决 WiX 默认黑色中文向导文字在深蓝底上对比度偏低的问题。
- **TUN 代理规则顺序指引与翻译接口回退**：[src/litloop/desktop/translate.py](src/litloop/desktop/translate.py) 的 `_deepseek()` 与 `_deepl()` 接入 `_post_json()`，在 TUN 模式 `python.exe` 直连规则导致海外接口连接超时时自动回退系统 `curl`；[src/litloop/desktop/settings.py](src/litloop/desktop/settings.py) 的 `test_network()` 为 v2rayN 与 Clash Verge 补充说明「如同时使用需经代理访问的海外模型接口或 Sci-Hub，将那些域名的代理规则排在进程直连规则上方」。
- **消除深度检索建池对术语表变体的双重展开**：[src/litloop/search/deep.py](src/litloop/search/deep.py) 的 `_start()` 先通过 `_glossary_expansions()` 将 `queries` 展开为 `all_queries`，随后 `_keyword_candidates()` 调用 `quick._collect(q)` 时，原先 `quick._collect()` 内部又对每个变体二次调用 `_glossary_variants()`，导致含术语/英美拼写的检索词被重复请求 4 遍。现给 [src/litloop/search/quick.py](src/litloop/search/quick.py) 的 `_collect()` 增加 `expand_glossary: bool = True` 参数，在 `deep._keyword_candidates()` 中传 `expand_glossary=False` 并对 `all_queries` 去重，召回集合完全不变而关键词请求次数减少 50%–67%。
- **发布 `1.18.5`**：统一将 7 处版本清单升至 `1.18.5`，更新 [CHANGELOG.md](CHANGELOG.md)，通过 `scripts/prepare_release.py` 全套检查后推送 `v1.18.5` 标签触发 GitHub Release 与 PyPI 自动发布。

## 2026-11-23：内置 Agent 真 Key 实测、云端 Windows 虚拟机安装包验收与清理 `app_server.py`

- **内置 Agent 真 Key 全流程实测（待实测 15）**：
  - 使用 OpenAI 兼容接口（`deepseek-v4-pro` 作规划模型 `builtin_agent_plan_model`，`deepseek-v4.1-flash` 作评分模型 `builtin_agent_rate_model`）在隔离数据目录完成端到端实测：
    1. `test_model()` 工具调用检测：`deepseek-v4.1-flash`（10.2s，含首次自动切 `curl`）与 `deepseek-v4-pro`（3.8s）均通过。
    2. `POST /api/searches/plan`（0 检索积分方案预览）：`deepseek-v4-pro` 6.85s 生成 5 组英文短语检索词、4 组核心词、4 条中文纳入标准与积分估算（`约 180–360 积分`）。
    3. 快速查找（`mode="quick"`）：116.25s 完成（`state=done`），生成会话并评分 24 篇（`高: 10, 中: 8, 低: 5, 不相关: 1`）。
    4. 深度检索（`mode="deep", batches=1`）：208.14s 完成首批候选池构建、补摘要与 30 篇评分（`state=done`）。
  - **实测抓到并修复的 3 个真问题**（`6770fef`）：
    1. [src/litloop/desktop/agent_runner.py](src/litloop/desktop/agent_runner.py) 的 `_run_builtin()` 调用 `run_task()` 时漏传 `config=_config.load_config()`，且 `client.model_config(None)` 原先退回空字典 `{}`，导致从 app 发起内置 Agent 检索必报 `还没有填模型名`；现已双向修复。
    2. [src/litloop/agents/client.py](src/litloop/agents/client.py) 的 `_endpoint()` 现兼容用户直接粘贴完整路径（如 `.../v1/chat/completions` 或 `.../v1/messages`），不再重复拼接；同时针对 Windows 下用户按「设置 → 网络」引导将 `python.exe` 加入 TUN 代理（`sing-box` / Clash）的 `Direct` 规则后导致 `python.exe` 访问海外/中转大模型 API TLS 握手超时的问题，`_post()` 新增 6s 握手超时检测与系统 `curl` 自动回退（按 host 缓存 `_CURL_HOSTS`，通过 `curl --config -` 从 stdin 传参，命令行不暴露 API Key）。
    3. [src/litloop/agents/runner.py](src/litloop/agents/runner.py) 的 `plan_search()` 提示词改为明确要求生成空格分隔的纯英文关键词短语（不写 `AND`/`OR` 与括号），与 OpenAlex/Crossref 短语检索参数一致。
- **OpenAlex 无 Key 首次引导实测（待实测 14）**：
  - 空配置下 `POST /api/settings/test/sources` 0.6s 返回黄色提示（`ok: null`，`无法连接 OpenAlex：这个网络出口的匿名额度已经用完。填一个免费 Key 就能用，或换个网络再试`）；填入免费 Key 后 2.6s 返回绿色 `ok: true`（`可用，今日剩余 9535 / 10000 积分`）。
- **云端干净 Windows 虚拟机验收 `v1.18.4` 双安装包（待实测 13，[.github/workflows/vm-verify.yml](.github/workflows/vm-verify.yml)，Run `45129462632`）**：
  - 在 GitHub Actions `windows-latest` 全新虚拟机上拉取 `v1.18.4` 正式安装包并实测通过：
    1. `SHA256SUMS.txt` 校验与 **Windows Defender 扫描**（`MpCmdRun.exe -Scan -ScanType 3`）：退出码 `0`（无误报）。
    2. **GUI 向导截图识别**：实机弹出 MSI 中文向导（`LitLoop 安装程序`，蓝色品牌背景与图标）与 NSIS 安装向导（`LitLoop Setup`）并截屏归档核验（注：MSI 全幅深蓝背景图上右侧默认黑色向导文字对比度偏低，后续可将 `dialog.bmp` 右侧改为浅色底）。
    3. **MSI 自定义路径安装、`1.18.3 -> 1.18.4` 覆盖升级与“开着 app 卸载”**：装入 `D:\LitLoopCustom` 耗时 **10.1s**（裁剪后较早期 96s 大幅缩短），覆盖升级至 `1.18.4` 耗时 **23.3s**，注册表 ARP 只剩 1 条 `1.18.4`；嵌入式 `D:\LitLoopCustom\python\python.exe` 运行 `smoke_app.py` 返回 `/api/health` 正常，`diagnostics.write_bundle()` 导出脱敏诊断包（2333 字节）成功；在 `litloop-app.exe` 运行中（`PID=1324`）直接执行 `msiexec /x` 卸载，**17.2s** 退出码 `0`，`CloseRunningApp` 自动关闭进程且 `~/.litloop` 数据完整保留。
    4. **NSIS 安装、`litloop://` 深度链接注册表与卸载留数据**：静默安装耗时 **15.9s**，核对注册表 `HKEY_CLASSES_ROOT\litloop\shell\open\command` 已注册为 `"C:\Program Files\LitLoop\litloop-app.exe" "%1"`；执行 `uninstall.exe /S`（走 `hooks.nsh` 的 `/SD IDNO` 默认分支）退出码 `0`，`~/.litloop` 数据完整保留。
- **清理 `src/litloop/app_server.py`（`6770fef`）**：
  - `v1.18.4` 已发版，删除过渡转发模块 `src/litloop/app_server.py`，并同步更新 `scripts/import_smoke.py`（`34/34 modules import`）与 [docs/LAYOUT.md](docs/LAYOUT.md)。

## 2026-11-22：升版 `1.18.4` 并触发全量 Release 工作流

- 结果：统一将 `pyproject.toml`、`src/litloop/__init__.py`、`app/src-tauri/tauri.conf.json` 与 `server.json` 升至 `1.18.4`，通过 `scripts/prepare_release.py` 全套检查后推送 `v1.18.4` tag 触发 GitHub Actions 发布（Windows NSIS + MSI 双安装包、校验和与 PyPI 同步）。

## 2026-11-22：内置 Agent 按任务分模型与检索方案确认点

- 背景：补齐 [TODO.md](TODO.md)「app → 后端 B」中按任务分模型与「先给检索词与预计积分，确认后再开始」确认点，并同步完善 MCP 分发材料（[smithery.yaml](smithery.yaml)、[docs/DIRECTORIES.md](docs/DIRECTORIES.md)、`README` 置顶 `pip install litloop` 与 `uvx litloop run`，提交 `9e03e49`）。
- 改动：
  1. **按任务分模型**：[src/litloop/config.py](src/litloop/config.py) 与 [src/litloop/desktop/settings.py](src/litloop/desktop/settings.py) 新增 `builtin_agent_plan_model`、`builtin_agent_rate_model`（留空沿用主模型名）；[src/litloop/agents/client.py](src/litloop/agents/client.py) 的 `model_config(task=...)` 与 `chat(task=...)` 按任务选模；[src/litloop/agents/runner.py](src/litloop/agents/runner.py) 的 `run_task(..., task_for_step=...)` 与 `default_task_for_step` 在获取文献前用 `plan` 模型、拿到待评列表后切 `rate` 模型，并在 [src/litloop/desktop/agent_runner.py](src/litloop/desktop/agent_runner.py) 启用。
  2. **检索方案确认点**：`agents/runner.py` 新增 `estimate_search_credits` 与 `plan_search`（仅调一次 `plan` 模型生成检索词、核心词与纳入标准，0 检索积分消耗）；[src/litloop/desktop/server.py](src/litloop/desktop/server.py) 新增 `POST /api/searches/plan`；`agent_runner.build_prompt()` 支持注入 `planned_queries` / `planned_core_terms`；[app/src/components/search-view.tsx](app/src/components/search-view.tsx) 新增「预览检索方案」与可编辑确认卡片。
- 验证：
  - 新增与相关测试（`test_agent_builtin.py`、`test_agent_runner.py`、`test_app_server.py`）：`50 passed`。
  - 前端 `app/` 下 `npm run build`（`tsc && vite build`）与 `npm run lint:copy`：`No issues found.`。
  - 全量 `pytest -q`：`1269 passed, 3 skipped`（219.99s）。

## 2026-11-22：正式发布 `litloop 1.18.3` 至 PyPI

- 结果：已使用用户提供的一次性临时令牌通过 `twine upload` 将 `litloop-1.18.3-py3-none-any.whl` 与 `litloop-1.18.3.tar.gz` 正式发布至 PyPI（`https://pypi.org/project/litloop/1.18.3/`）。
- 线上验证：请求 `https://pypi.org/pypi/litloop/json` 返回 `HTTP 200`，`info.version == "1.18.3"`，`urls` 包含 `bdist_wheel` 与 `sdist`；`pip install litloop` 与 `uvx litloop run` 已可用。

## 2026-11-22：接入 PyPI Trusted Publishing 与 `1.18.3` 分发包构建自测

- 背景：`TODO.md`「推广 → 发上 PyPI」此前已配好元数据但长期卡在 API token 上传；目前 PyPI 包名 `litloop` 仍可用（HTTP 404）。
- 改动：
  1. **CI 自动发布**：在 [.github/workflows/release.yml](.github/workflows/release.yml) 新增 `pypi-build` 与 `pypi-publish` 两个 job，采用 PyPI Trusted Publishing（`environment: pypi` + `id-token: write` + `pypa/gh-action-pypi-publish@release/v1`），推 `v*` tag 时免长期 API token 自动构建、校验并发布到 PyPI。
  2. **本机 `1.18.3` 构建与自测**：清理旧 `1.18.0` 产物后运行 `python -m build`，产出 `dist/litloop-1.18.3.tar.gz`（879.1 KB）与 `dist/litloop-1.18.3-py3-none-any.whl`（734.7 KB，176 个文件，含 `litloop/db.py`、`data/`、`templates/`、`desktop/server.py`、`agents/tools.py`）；`twine check --strict dist/*` 全部 PASSED；在隔离目录解压 wheel 后独立子进程导入 `litloop`（`1.18.3`）、`litloop.db`（`DB_SCHEMA=1`）、`litloop.desktop.server` 与 `litloop.agents` 全部正常。
- 下一步：用户在 PyPI 网页添加 Pending Publisher（或在本机终端 `twine upload dist/*`），推 `v1.18.3` tag 即可完成首次上架。

## 2026-11-21：体积与冷启动优化、安装包与发布收尾

- 背景：按 [TODO.md](TODO.md) 完成「工程债 → 体积与冷启动」与「app → 安装包与自动更新」收尾，并作为当日工作收口。
- 第 1 波（提交 `413d657`）：**体积与冷启动优化**
  1. **Python 顶层懒加载**：[src/litloop/\_\_init\_\_.py](src/litloop/__init__.py) 改为 PEP 562 `__getattr__` / `__dir__` 懒加载 `batch_download` 与 `search_papers`。实测 `python -X importtime -c "import litloop.desktop.server"` 中 `litloop` cumulative 由 `166.96 ms` 降至 `12.89 ms`（-92.3%），`litloop.desktop.server` 由 `325.49 ms` 降至 `212.94 ms`（-34.6%）。
  2. **Tauri 窗口与后台并行拉起**：[app/src-tauri/src/lib.rs](app/src-tauri/src/lib.rs) 在后台线程启动 `start_backend()` 并用 `Condvar` + `async fn backend` 同步，退出时通过 `stopping` 标志防孤儿进程；[app/src/App.tsx](app/src/App.tsx) 新增 `booting` 启动态，并把非首屏页面拆为 `React.lazy`，配合 [app/vite.config.ts](app/vite.config.ts) `manualChunks` 将首屏 `index` chunk 由 `534.38 kB` 降至 `99.96 kB`（0 个 >500 kB 告警）。
  3. **运行时裁剪增强**：[scripts/build_release.py](scripts/build_release.py) 的 `prune()` 额外移除 `*.chm`、`*.pdb`、`*.lib`、`*.a`、`*.c`、`*.cpp`、`*.pxd`、`*.pyx` 与 `pythonwin`/`demos`/`examples`；新增 [tests/test_startup_and_prune.py](tests/test_startup_and_prune.py)。第 1 波全量 `1264 passed, 3 skipped`。
- 第 2 波：**安装包与发布收尾**
  1. **NSIS 卸载保留用户数据询问**：新增 [app/src-tauri/nsis/hooks.nsh](app/src-tauri/nsis/hooks.nsh) 并接入 [app/src-tauri/tauri.conf.json](app/src-tauri/tauri.conf.json)，非升级卸载时弹窗询问是否删除 `~/.litloop`（默认「否」保留）；MSI 默认保留；已在 [README.md](README.md)、[README.zh-CN.md](README.zh-CN.md) 与 [.github/workflows/release.yml](.github/workflows/release.yml) 写清差异与 SmartScreen 通过步骤。
  2. **按需组件安装进度与版本更新检查**：[src/litloop/optional.py](src/litloop/optional.py) 改用 `Popen` 流式读取 `uv` 输出并暴露 `install_status()`；[src/litloop/desktop/server.py](src/litloop/desktop/server.py) 新增 `GET /api/components/{key}/status` 与 `GET /api/app-update`；[app/src/components/settings-view.tsx](app/src/components/settings-view.tsx) 接入 600ms 进度轮询及「版本与更新」检查入口；新增 [tests/test_optional.py](tests/test_optional.py)。
  3. **发版自检与条件签名流**：新增 [scripts/prepare_release.py](scripts/prepare_release.py) 与 [tests/test_prepare_release.py](tests/test_prepare_release.py)，[.github/workflows/release.yml](.github/workflows/release.yml) 支持存在 `TAURI_SIGNING_PRIVATE_KEY` 时自动生成 `.sig` 与 `latest.json`。
- 第 2 波终验：`scripts/prepare_release.py`（4 处版本一致 `1.18.3`、`check_release_consistency.py` OK、`35/35 modules import`、`smoke_app.py` healthy、`npm run build` 0 warnings、`npm run lint:copy` `No issues found.`）、`cargo check` 通过、全量 `pytest -q` 为 `1267 passed, 3 skipped`（215.79s），全部变更文件纯 LF。

## 2026-11-21：快速检索结果缓存（默认 7 天）

- 背景：`TODO.md`「检索 → 快速检索提速」提到重复检索会重复耗费网络与 OpenAlex 额度；与用户确认采用默认 **7 天（168 小时）**缓存并补齐安全绕过规则。
- 做法：
  1. [src/litloop/config.py](src/litloop/config.py)：新增 `search_cache_ttl_hours`（默认 `168`，允许 `0–8760`，设为 `0` 关闭）。
  2. [src/litloop/cache.py](src/litloop/cache.py)：新增 `search_cache_key`、`search_cache_path`、`search_cache_get`、`search_cache_set`，缓存文件以 `search_<hash>.json` 落盘在 `cache_dir`，天然受 `cache_clear(None, config)` 统一清理。
  3. [src/litloop/search/quick.py](src/litloop/search/quick.py) 与 [src/litloop/search/watches.py](src/litloop/search/watches.py)：`search_papers_v2` 新增 `use_cache: bool = True`，命中时还原 `expansions` 与 `stats`（并置 `stats["cached"] = True`）；缓存键包含规范化检索参数、数据源 Key/邮箱状态、`scansci_find.find_cli_available()` 状态及 `glossary.path()` 文件指纹。`sort` 为 `"date"`/`"publication_date"`、`use_cache=False`（`watches.check()` 显式传入）、空结果与存在 `errors` 的结果均不走或不写入缓存。
  4. [tests/conftest.py](tests/conftest.py) 隔离 `DEFAULT_CONFIG["cache_dir"]`，新增 [tests/test_search_cache.py](tests/test_search_cache.py)（6 项单测）并更新 [TODO.md](TODO.md)。
- 验证：
  - 相关测试（`test_search_cache.py`、`test_search_errors.py`、`test_search_cleanup.py`、`test_search_fallback_tidy.py`、`test_watches.py`）：`29 passed`。
  - 全量 `pytest -q`：`1261 passed, 3 skipped`（231.52s）。

## 2026-11-21：错误提示补「下一步」与界面提示文案规范化

- 背景：`TODO.md`「工程债 → 错误提示补『下一步』」指出下载或推送失败后界面只显示原因短语，缺少直接可点的下一步动作按钮；同时按 [docs/UI_COPY.md](docs/UI_COPY.md) 对全量前后端提示文案做了一次通读自查。
- 改动：
  1. **后端下一步提示与结构化动作**：在 [src/litloop/desktop/error_text.py](src/litloop/desktop/error_text.py) 新增 `next_step()` 与 `action_for()`，覆盖学校认证、网络设置、检索接口、下载设置、可选组件、Zotero 设置、Zotero 附件检查及单篇重试等映射；在 [src/litloop/desktop/server.py](src/litloop/desktop/server.py) 的 `_explain()` 同步注入 `error_hint`（非 `full` 时）与 `error_action`。
  2. **前端可点击「下一步」接入**：在 [app/src/lib/api.ts](app/src/lib/api.ts) 新增 `ErrorAction`，在 [app/src/App.tsx](app/src/App.tsx) 提供统一跳转处理，在 [app/src/components/downloads-view.tsx](app/src/components/downloads-view.tsx)（单篇失败行、任务错误、Zotero 推送错误及「重试此篇」）和 [app/src/components/progress-strip.tsx](app/src/components/progress-strip.tsx) 渲染对应跳转/重试按钮。
  3. **全量提示文案规范化**：对照 [docs/UI_COPY.md](docs/UI_COPY.md) 修正 6 处既有文案（[settings.py](src/litloop/desktop/settings.py) 去掉 `——` 与「不能」、[server.py](src/litloop/desktop/server.py) 去掉「不能」、[downloads-view.tsx](app/src/components/downloads-view.tsx) 将「推送中/排队中」改为「正在推送/等待下载」、[error_text.py](src/litloop/desktop/error_text.py) 与 [download_jobs.py](src/litloop/desktop/download_jobs.py) 统一用「此」替代「这个/这篇」），并将 `error_text.py` 纳入 `app/package.json` 的 `lint:copy`。同步更新 [tests/test_error_text.py](tests/test_error_text.py) 与 [tests/test_doi_check.py](tests/test_doi_check.py)，并在 [TODO.md](TODO.md) 标 `[x]`。
- 验证：
  - 相关测试（`tests/test_error_text.py`、`tests/test_app_server.py`、`tests/test_app_types.py`、`tests/test_download_jobs.py`）：`95 passed`；`tests/test_doi_check.py`：`5 passed`。
  - 前端 `app/` 下 `npm run build` 与 `npm run lint:copy`：通过，`No issues found.`。
  - 全量 `pytest -q`：`1255 passed, 3 skipped`（249.73s）。

## 2026-11-21：数据层迁移 SQLite（三阶段完成）

- 背景：`TODO.md`「工程债 → 数据层换 SQLite」指出筛选会话、1600–3400 篇候选池、决策与追踪使用 JSON + 文件锁整份读写，随会话增大变慢且缺乏结构迁移机制。
- 实施与设计决定：
  1. **阶段 1（地基、迁移引擎与 `watches` 切库，提交 `e288ae5`）**：新建 [src/litloop/db.py](src/litloop/db.py)（登记进 [docs/LAYOUT.md](docs/LAYOUT.md)），采用 `<DATA_DIR>/litloop.db` + `WAL` / `busy_timeout=30000` / `foreign_keys=ON` / `synchronous=NORMAL`；以 `PRAGMA user_version`（`DB_SCHEMA = 1`）+ `schema_migrations` + `MIGRATIONS` 实现版本检查（过高抛 `store.SchemaTooNew`）与顺序迁移；建四张表 `sessions`、`pool_items`、`decisions`、`watches`；改造 [src/litloop/search/watches.py](src/litloop/search/watches.py) 与 [tests/test_watches.py](tests/test_watches.py) 并新增 [tests/test_db.py](tests/test_db.py)。阶段 1 全量 `1241 passed, 3 skipped`。
  2. **阶段 2（`screening` 与桌面后台切到 `sessions` + `decisions`，提交 `b4285f4`）**：改造 [src/litloop/search/screening.py](src/litloop/search/screening.py) 与 [src/litloop/desktop/server.py](src/litloop/desktop/server.py)，评分、决定、批量更新、翻译写回与待下载汇总改走 SQLite 行级事务（仍输出给人读的 `<session>.md`）。阶段 2 全量 `1243 passed, 3 skipped`。
  3. **阶段 3（`deep.py` 候选池与概况切到 `pool_items` + `sessions`）**：改造 [src/litloop/search/deep.py](src/litloop/search/deep.py)（新增 `has_pool()`）、[src/litloop/desktop/agent_runner.py](src/litloop/desktop/agent_runner.py) 与 [src/litloop/store.py](src/litloop/store.py)（`latest_round_notice`），`save_pool_state` 单事务批量 `INSERT OR REPLACE` 并清理已移除条目，`get_batch_paper` 直接按需读取，不再写入 `.pool.json` 与 `.summary.json`；在 `tests/test_db.py` 补充 3000 篇规模候选池读写/增量更新/重载一致性回归，更新 [docs/APP_DATA.md](docs/APP_DATA.md) 与 [TODO.md](TODO.md)。
  4. **旧数据策略**：首次打开自动按 `INSERT OR IGNORE` 幂等导入遗留 `<session>.json`、`.summary.json`、`.pool.json` 与 `watches.json`，保留磁盘旧 JSON 不删作备份，新写入不再双写旧 JSON；`config.json`、`glossary.json`、`.progress.json`、`.md`、`downloads/*.json`、`agent_runs/*.json` 暂留 JSON。
- 阶段 3 终验：
  - `scripts/import_smoke.py`：`35/35 modules import`
  - `scripts/smoke_app.py`：`OK: backend healthy`（`version=1.18.3, schema=1`）
  - `app/` 下 `npm run lint:copy`：`No issues found.`
  - `scripts/check_release_consistency.py`：`OK: version 1.18.3, 21 MCP tools, skills clean`
  - 全量 `pytest -q`：`1245 passed, 3 skipped`（236.97s）；变更文件均为纯 LF。

## 2026-11-21：筛选页批量操作、列表内过滤与撤销

- 背景：`TODO.md`「工程债 → 筛选页批量与撤销」指出筛选页 30 篇只能逐篇操作，缺少多选、按 Agent 评定一键批量处理、撤销，以及列表内按年份/期刊过滤和搜索。
- 实现与设计边界：
  1. **不改文件格式版本（`store.SCHEMA` 仍为 1）**：沿用 `<session>.json` 现有字段（`relevance`、`user_relevance`、`decision`、`reject_reason`），与 Agent / MCP 及 `screening.prisma()` 完全兼容。
  2. **后端单次原子批量接口**：在 [src/litloop/desktop/server.py](src/litloop/desktop/server.py) 新增 `POST /api/sessions/{session}/batch`，一次 `store.update()` 文件锁内完成批量改评分、恢复 Agent 评分（`clear_user_relevance`）、批量改决定与排除理由，并返回逐条修改前快照 `previous`。对未在 `record["items"]` 中的当前批待评文献：改评分时一次性调用 `screening.save()` 建条并标 `existed=False`，仅改决定时平滑计入 `skipped` 不中断整批；使用 `delete_if_unrated` 撤销新建条时若期间 Agent 已补评（`reason` 非空）则降级为仅清 `user_relevance`，绝不误删 Agent 评分。
  3. **前端列表内过滤、多选与一键批量**：新增 [app/src/lib/screening-filters.ts](app/src/lib/screening-filters.ts)，升级 [app/src/components/paper-list.tsx](app/src/components/paper-list.tsx)、[app/src/components/detail-pane.tsx](app/src/components/detail-pane.tsx) 与 [app/src/App.tsx](app/src/App.tsx)。搜索同时匹配标题、期刊、年份、DOI、Agent 理由与排除理由；支持相关度、决定状态、年份范围、期刊四维过滤并与 `↑↓` 键盘导航联动；支持复选框多选、`Shift` 连选与 `Esc` 清空；「批量」菜单按 Agent 评定一键加入下载/排除，默认只作用于当前过滤列表中未决定的文献且不覆盖 `reject_reason`（`prisma()` 自动沿用 Agent 理由）。
  4. **会话内多步撤销**：在 `App.tsx` 维护最多 20 步的内存撤销栈，同时覆盖批量操作与单篇评分/加入下载/排除，提供操作反馈条「撤销」、顶栏「撤销」按钮及 `Ctrl+Z` 快捷键。
- 验证：
  - 后端相关测试（`tests/test_app_server.py`、`tests/test_app_types.py`、`tests/test_app_continue.py`）：`35 passed`。
  - 前端构建与文案检查（`app/` 下 `npm run build` 与 `npm run lint:copy`）：通过，`0 issues`。
  - 全量测试（`python -m pytest -q`）：`1235 passed, 3 skipped`（188.37s）。
  - 一致性检查（`scripts/check_release_consistency.py`）：通过（`OK: version 1.18.3, 21 MCP tools, skills clean`）。

## 2026-11-21：真实世界回归（本地 HTTP 录制回放与后台冒烟脚本）

- 背景：`TODO.md`「工程债 → 真实世界回归」要求不依赖外网，在本地回放真实 HTML / 状态码 / PDF 响应以回归下载竞速、迟到落盘、慢镜像、预印本拦截与错篇剔除，并补齐打包 exe / 后台 `/api/health` 冒烟脚本。
- 实现：
  1. **录制回放测试集**：在 `tests/fixtures/replay/` 放入 8 份文本响应（`manifest.json`、`unpaywall_200.json`、`unpaywall_429.json`、`openalex_work_200.json`、`scihub_article_200.html`、`scihub_cloudflare_403.html`、`scihub_absent_200.html`、`publisher_article_200.html`）与 4 份真实结构 PDF（`vor_scientific_reports.pdf`、`preprint_research_square.pdf`、`preview_1page.pdf`、`wrong_paper.pdf`）；在 [tests/test_real_world_replay.py](tests/test_real_world_replay.py) 用本地 HTTP 服务回放，覆盖 7 项回归（竞速淘汰 1 页预览与错篇、迟到落盘、慢镜像流式等待与临时文件清理、预印本拦截、Unpaywall 429 降级、真 HTTP 错篇校验淘汰等）。
  2. **后台与打包 exe 冒烟脚本**：新增 [scripts/smoke_app.py](scripts/smoke_app.py)（支持 `--python`、`--runtime`、`--exe`、`--launch-exe`）与 [tests/test_smoke_app.py](tests/test_smoke_app.py)，验证后台随机空闲端口拉起及 `/api/health` 返回结构（`version`、`schema`）。
- 发现并修复的两处真实缺陷：
  1. [src/litloop/download/pdf.py](src/litloop/download/pdf.py)（`download_pdf`）：写入 `.part` 时未显式 `fh.flush()`，在 Windows NTFS 下 Python 8 KiB 缓冲导致慢镜像流式写入期间 `part.stat().st_size` 长时间为 `0`，使 `scihub._await_slow_pdfs` 误判没有进展。已在首块及后续分块写入后补充 `fh.flush()`。
  2. [src/litloop/sources/scihub.py](src/litloop/sources/scihub.py)：Sci-Hub 镜像临时文件名原先只替换 `.`，在带端口号的镜像地址（如 `http://127.0.0.1:<port>/m1`）下会保留 `:` 导致 Windows 非法文件名；已改用正则 `re.sub(r"[^A-Za-z0-9_-]+", "_", ...)` 清洗，并支持通过配置项 `scihub_backup_race_seconds` 调整备选赛跑等待时长（默认仍为 45 秒）。
- 验证（`C:/Users/Echo/.mcp-envs/litloop/Scripts/python.exe`）：
  - 重点回归 5 个测试文件（`test_real_world_replay.py`、`test_smoke_app.py`、`test_scihub_pool.py`、`test_preprint_pdf.py`、`test_late_files.py`）：`39 passed`（35.38s）。
  - 全量 `python -m pytest -q`：`1231 passed, 3 skipped`（195.28s）。
  - `scripts/smoke_app.py`：`OK: backend healthy`（`version=1.18.3, schema=1`）；注：`--runtime` 在受限沙箱环境下因 `build/runtime/python.exe` 加载 `_ctypes` DLL 受限未能测试，真机安装包的 `--exe ... --launch-exe` 路径待用户本机或 CI 验收。
  - `scripts/import_smoke.py`：`35/35 modules import`；`scripts/check_release_consistency.py`：`OK: version 1.18.3, 21 MCP tools, skills clean`。

## 2026-11-21：补完「深度检索中断后续跑」实机验收与测试修复

- 背景：2026-11-19 条目中记载的全套验证命令当时因环境工具受限未实际执行；后续在本地虚拟环境运行全量测试时，暴露出两处与该功能同期新增的测试桩缺陷，且 `skills-src/shared/screening.md` 改动后尚未同步生成技能文档。
- 修复与同步：
  1. [tests/test_agent_tools.py](tests/test_agent_tools.py) 第 75 行：`seen.setdefault("rate", (s, r))` 会返回非空元组导致 `or {"saved": len(r)}` 短路，改为 `seen.__setitem__("rate", (s, r))`。
  2. [tests/test_deep_search.py](tests/test_deep_search.py) 第 467 行：`deep.next_batch()` 内部调用 `quota.warnings()`，原 `quota.summary` 测试替身缺少 `limit` 字段引发 `KeyError`，补齐 `limit`、`throttled_today` 与 `resets_at`。
  3. 运行 `scripts/build_skills.py` 同步更新 `skills/litloop/SKILL.md`、`skills/litloop/reference.md` 与 `zcode-plugin/skills/litloop/SKILL.md`。
- 验证（`C:/Users/Echo/.mcp-envs/litloop/Scripts/python.exe`）：重点 7 个测试文件 `94 passed`；全量 `python -m pytest -q` 为 `1220 passed, 3 skipped`（146.69s）；`scripts/import_smoke.py` 为 `35/35 modules import`；`app/` 中 `npm run build` 与 `npm run lint:copy`（0 issues）通过；`scripts/check_release_consistency.py` 通过（`OK: version 1.18.3, 21 MCP tools, skills clean`）。

## 2026-11-20：`sources/__init__.py` 抽出 `_index.py`、`_batch.py`、`_routes.py`（2214 → 1339 行）

- 背景：`src/litloop/sources/__init__.py` 原 2214 行，是「不拆」约定下另一处仍在增长的大文件。经用户 2026-11-20 拍板，按「阶段 1+2 外围拆分」策略先拆出三个与单篇竞速耦合度低的模块，保住竞速主干。
- 做法：在 `src/litloop/sources/` 下新增三个内部子模块，`sources/__init__.py` 降至 **1339** 行并在末尾集中回导全部 **33** 个迁出符号（`__all__ = ["download", "batch_download"]` 不变）：
  1. `_index.py`（221 行 / 10 符号）：本地 `.doi_index.json` 索引、缓存校验与自动重命名（`_EXPLICIT_STRATEGIES`、`_index_entry` … `_update_doi_index`、`_auto_rename`）。
  2. `_batch.py`（529 行 / 12 符号）：批量编排、JSONL 断点进度、批量机构阶段、结果落盘、预印本回退与独立 `institutional_download`（`_get_progress_file` … `batch_download`、`_close_batch_browsers`）。
  3. `_routes.py`（290 行 / 11 符号）：Phase 1/2 来源组装、机构串行路由与看门狗、失败排查建议（`_build_free_sources`、`_INSTITUTIONAL_STEPS` … `_build_failure_guidance`）。
  各子模块顶层不做 `from . import ...` 循环导入，内部通过 `sys.modules[__package__]` 门面辅助函数（`_pkg()`）在运行时查表读取可 patch 目标与共享状态，完整兼容 68 处既有 `monkeypatch.setattr`（`tests/` 零改动），所有调用处也无需修改。
- 没动的部分：竞速核心（`_try_source`、`_run_tiers_parallel`、负缓存 `_NEG_CACHE`、浏览器信号量）、进程级并发状态（`_INFLIGHT_LOCK`、`_SETTLED`、`_SKIPPED`、`_CANCEL_GEN`、`_SOURCE_TLS`、`_DL_TLS` 等）、单篇主入口 `download`/`_download_impl` 与末尾浏览器钩子（`_bb.LAUNCH_GUARD`、`_bb.OWNER`）均留在 `sources/__init__.py` 作为单一真相源；阶段 3（`_race.py`）待真机实测 8–10 稳定后再评估。
- 验证：静态审查、`import_smoke.py`（35/35）与 `sources` 相关全部 53 个测试文件（**503 passed, 1 skipped, 0 failed**，含阶段 1+2 重点 17 文件 **152 passed**）均通过；全量 pytest（`PYTHONPATH=src;build/runtime/Lib/site-packages`）跑出 `1204 passed, 13 skipped, 6 failed`（6 条分别为子进程未带 `runtime\Lib\site-packages` 缺 `Crypto` 的 `test_mcp_lifecycle` 与工作区既有 2026-11-19 未提交改动，零本次拆分相关失败）；`check_release_consistency.py` 中布局、源码卫生、吞异常计数（189 <= 190）、版本号与 21 MCP 工具等与本次拆分相关的子项全部通过（唯一未过项为工作区既有未提交 `skills-src/shared/screening.md` 造成的 `skill docs out of date`）。

## 2026-11-19：深度检索支持中断后续跑

- 背景：深度检索如果在建候选池的引用扩展（`expand`）阶段因网络错误、OpenAlex 积分耗尽或进程被关闭而中断，原有实现不会把基础候选池和已完成波次的参考文献落盘，进度文件也没有记录进程 PID、`stopped_phase` 和失败原因；重启后既看不出中断位置，也无法从断点接着跑，且 app 原先的「继续检索」按钮只能不经 Agent 硬取下一批。
- 做法：
  1. **共享进度状态（`store.py`）**：将 Windows 安全的 `pid_alive` 抽到 `store.py` 供 `download/progress.py` 共用；`store.Progress` 写入 `pid`，`finish(state, error=...)` 记录 `stopped_phase` 和截断后的 `error`；`read_progress()` 与 `latest_round_notice()` 对有 `pid` 且进程已退出的 `running` 文件折算为 `interrupted`（无 `pid` 的旧记录/测试文件保持原样）。
  2. **引擎断点检查点与续跑（`search/deep.py`）**：`_start()` 在构建基础池后、调用 `_expand()` 前先落盘一次；`_cites_refs_on_topic()` 在波次循环外捕获 `BaseException`，通过异常属性 `_partial_expand` 向上传递已拿到的记录与 `asked`（不改动函数签名，兼容测试替身）；`_expand()` 在异常时先合并已获候选、更新 `queried_refs` 与 `deferred_refs` 并保存 `pool.json`；`_next_round()` 在存在未完成原始种子或 `deferred_refs > 0` 时继续执行 `_expand()`，并在 `rounds` 为空时确保计算初始公式分；`status()` 返回 `batches`、`remaining`、`deferred_refs`、`unrated_count`、`progress`、`resumable` 与续跑引导 `next_step`。
  3. **内置与外部 Agent 续跑（`agents/`、`desktop/`、`skills-src/`）**：`agents/tools.py` 新增 `deep_search_rate`（按编号保存评分，避免无 DOI 文献丢分）；`agent_runner.py` 新增 `build_resume_prompt()`（只读小文件，绝不读 `pool.json`）与 `resume()`；`desktop/server.py` 新增 `POST /api/sessions/{session}/resume`、为 `GET /api/sessions/{session}` 返回 `resumable`、为进度错误补充中文 `error_text`，并允许对进程已死折算为 `interrupted` 的会话直接发起 `next`。
  4. **界面与通知（`app/`）**：筛选页顶栏展示上次中断阶段或中文失败原因（原始英文进悬停提示），提供「由 Agent 继续」和「仅取下一批」两个入口；新建检索页历史任务支持「继续检索」；系统通知新增「深度检索已中断」。
- 边界：app 仍不直接读取 `<session>.pool.json`；当整篇基础池在 `_start` 的首批关键词检索完成前就彻底断网时，尚未建出基础池，需要重新发起检索；对无 `pid` 的旧版进度文件，仍沿用原有的 300 秒超时判定，不误折算。
- 测试：补齐 `test_store.py`、`test_deep_search.py`、`test_agent_tools.py`、`test_agent_runner.py`、`test_agent_builtin.py`、`test_app_server.py`、`test_app_types.py`；运行 `build_skills.py`、`check_release_consistency.py`、`npm run build && npm run lint:copy` 与 `python -m pytest -q` 全套验证。

## 2026-11-08：干净机器上试出来的三个问题

- 场景：在一台干净的 Ubuntu 24.04 云电脑上 `git clone` + `pip install .`，按新用户的路子走一遍。
- 问题 1：`pip install` 打印 setuptools 的弃用报错框——`pyproject.toml` 里 `license = {text = "Apache-2.0"}` 是旧表格写法。改成 PEP 639 的 `license = "Apache-2.0"` + `license-files = ["LICENSE"]`。
- 问题 2：`litloop --version` 报 `No such option`。typer 入口加 `@app.callback()` 的 `--version`（打到 stderr 不必要，走 stdout，`litloop 1.18.3`）。
- 问题 3（真 bug）：**没有 Key 时快速检索静默返回空**。`_search_openalex` 在没有 `sort` 时走 OpenAlex 的 `search=` 参数，而匿名 `search=` 现在经常 429（`Anonymous search is temporarily rate-limited...`）；同一时刻 `filter=title_and_abstract.search:...` 返回 200。三个来源都失败时 `search_papers` 只是返回 `[]`，CLI 打印 `{"results": []}`，用户完全不知道发生了什么。
  - 做法一：关键词检索一律改用 `filter=title_and_abstract.search:<query>`（`search=` 还匹配全文，本来就该用 filter）。
  - 做法二：`_search_openalex` / `_search_semantic_scholar` / `_search_crossref` 加 `errors` 参数，非 200 与异常都记一句原因；`search_papers`、`_collect`、`search_papers_v2` 一路透传，`stats["errors"]` 带上。CLI 空结果时打印「没有搜到结果：<原因>」，命中 429 再提示去申请免费 Key。
  - 测试：`tests/test_search_errors.py` 5 个（429 被记住、请求里是 filter 不是 search、`stats["errors"]`、两种 CLI 提示）。

## 2026-11-07：文本一律 LF，写进 .gitattributes

- 现象：476 个受管文件里有 189 个在工作区是 CRLF、库里的 blob 是 LF；`core.autocrlf` 为空，也没有 `.gitattributes`。git 信任索引里的 stat 缓存，所以 `git status` 平时是干净的；一改动其中某个文件，缓存失效、git 才去比较，报出整文件重写（`+2945/−2909` 那种），每次都得手工把 `\r\n` 换回 `\n` 再提交。
- 做法：新增 `.gitattributes`——`* text=auto eol=lf`，`*.bat`/`*.cmd` 保持 `eol=crlf`，常见二进制扩展名标 `binary`；跑 `git add --renormalize .`；再把工作区的 199 个文本文件统一转成 LF。两份 README 当初是把 CRLF 提交进库里的，renormalize 顺手修好（`git diff --ignore-all-space` 只剩 `.gitattributes` 一处）。
- 结果：476 个文件现在全是 LF，`git status` 干净；以后哪个工具写了 CRLF，git 按文本归一，不会再冒出整文件 diff。

## 2026-11-07：内置 Agent 刚跑完就开新的会报「已有检索在进行」

- CI 在 `60fe7ee`（只改文档）上红了一次：`tests/test_agent_builtin.py::test_cancel_stops_a_builtin_run` 抛 `已有检索在进行，完成或取消后再开始新的检索`。原因是上一个用例的线程把「完成」状态写进运行记录之后、还没把自己从 `_BUILTIN` 里摘掉，这一小段时间窗口里 `running()` 仍然认为有检索在跑；轮询到「完成」的人立刻点下一次就会撞上。真实使用里也会发生（深度检索刚结束就再发起）。
- 做法：`src/litloop/desktop/agent_runner.py` 加模块级 `_DONE: set[str]`，`_run_builtin` 的 `finally` 里**先**把 run 记进 `_DONE` 再写最终状态，写完再摘 `_BUILTIN`；`running()` 只把「线程还活着且不在 `_DONE` 里」的内置检索算作进行中。这样「记录里已经是完成态」与「`running()` 返回 None」是同时成立的，不会读到半截。
- 试过另一种顺序（先摘 `_BUILTIN` 再写文件），会把记录写成 `interrupted`（`get()` 看到「running 但不在表里」就当成 app 被关掉），所以反过来做。
- 测试：`tests/test_agent_builtin.py` 加 `test_a_new_run_can_start_the_moment_the_last_one_finishes`（第一轮 `done` 之后**不 sleep** 直接开第二轮，必须能开起来）；该文件 7 个连跑三遍都过。
- 紧接着 CI 又在同一个文件上红了一次（`test_a_failing_model_fails_the_run_with_its_message` 拿到 `interrupted`）：`get()` 先读文件、再查「还在不在表里」，如果读发生在写最终状态之前、查发生在摘掉之后，就会把一次正常的失败读成「app 被关掉」。改成 `get()` 发现记录还是 `running` 且 `_alive(run)` 为假时**再读一次**，仍是 `running` 才判 `interrupted`；`_alive()` 在锁里同时看 `_PROCS`/`_BUILTIN`/`_DONE`。测试加 `test_a_run_that_finishes_while_being_read_is_not_called_interrupted`（假读接口第一次返回 `running`、第二次返回 `failed`，必须读到 `failed` 且读两次）。

## 2026-11-07：SignPath Foundation 的免费签名申请被拒

- 2026-11-05 提交了 [SignPath Foundation](https://signpath.org/) 的 OSS 申请（材料见 `docs/SIGNING.md`），11-07 收到回信：不通过。回信的理由是这个计划面向「已经有一定公开关注度」的项目，评审看 stars、fork、贡献者、外部文章、独立引用或讨论（Reddit、Stack Overflow、YouTube）、机构背书这类外部信号；仓库 2026-10-11 才建、当时 1 个 star，不够。信里说等社区规模起来可以重新申请，也可以先用付费订阅（`https://docs.signpath.io/change-subscription`）。
- 处理：`README.md`、`README.zh-CN.md`、`.github/workflows/release.yml` 的发版模板、`v1.18.2` 的线上发版说明统一改成「安装包目前没有签名，SignPath 的申请被拒」；`docs/SIGNING.md` 加「2026-11-07：申请被拒了」一节，记下理由与四条备选（先不签、Certum 免费证书要 USB 令牌只能本地签、Azure Trusted Signing 约 $10/月、SignPath 付费订阅）。
- 判断：现在最务实的是**先不签**，把「未签名、要过 SmartScreen」写清楚；等 star/fork 与外部引用多起来再申请 Foundation。Certum 那条路每次发版本机手动签，和现在的发布流程冲突。
- 尚未决定：要不要买 Certum 令牌（一次性几十欧）或走 Azure 付费签名——等用户定。

## 2026-11-07：精确命中的短语进了标题就加分，这一路默认打开

- 上一条把 AND 检索这一路关着，原因是它把稀土池子从 7/9 拉到 8/9，但精确命中的文献仍被压到第 97–3726 名。这一条补上加分，再在三个材料测试集上重放。
- 做法：`src/litloop/search/deep.py` 加 `EXACT_WEIGHT`、`EXACT_MIN_COVER`、`_exact_terms_of(rec)`（从 `via` 取 `exact: ` 后面的短语）和 `_title_cover(rec, terms)`（`terms.text.plain` + `singular` 归一后，算短语里有几个词出现在标题里，取最好的一条）。`_score` 里 `score = anchored + QUERY_WEIGHT × query_hits + (EXACT_WEIGHT if cover ≥ EXACT_MIN_COVER)`，并写 `phrase` 字段便于回放时核对。
- 权重扫描（稀土池 `20261107-172245-…`，`rank` 策略，读 180）：`0 → 30:3 60:6 90:10 120:14 150:18 180:18`；`1 → 相同`；`5 → 30:4 60:6 90:11 120:17 150:18 180:18`；`20 → 30:3 60:5 90:13 120:17`。取 **`EXACT_WEIGHT = 5`**：加太多会把只有零星词重合的标题顶上来。
- 覆盖率阈值扫描（同一池）：`0.66 → 90:11 120:17`；`0.75 → 90:15 120:18`；`1.0 → 与 0.75 相同`。取 **`EXACT_MIN_COVER = 0.75`**，即两三个词的短语要整条出现在标题里，四个词的出现三个也算。
- 三个材料测试集实测（`scripts/eval_deep_search.py --exact`，读 180）：
  - PDC 气凝胶：**30:13 60:20 90:23 120:25 150:25 180:25**（696 积分 / 364 秒）；不开是 30:10 60:17 90:22 120:25（556 积分 / 376 秒）。
  - SiC/Al：**30:8 60:12 90:14 120:17 150:17 180:19 210:19 240:19**（2084 积分 / 615 秒）；不开是 30:8 60:12 90:13 120:16 150:17 180:19（1974 积分 / 约 18 分钟）。
  - 稀土（只在池上回放，不花积分）：**30:4 60:7 90:15 120:18**；不开加分的回放是 30:3 60:6 90:10 120:14，实跑（只有 AND 那一路、没有加分）是 30:1 … 120:2。
- 结论：三个集都是「前 90 篇找到的更多或持平，最终覆盖不变」，代价是多花 5–25% 积分；把 `DEFAULT_CONFIG["deep_exact_queries"]` 改成 `True`（`src/litloop/config.py:229`），`docs/CONFIG.md` 同步说明。想省积分可以关掉。
- 测试：`tests/test_deep_exact_queries.py` 加到 10 个（短语覆盖率、最好的一条短语决定加分、三个词只中两个不加分、加分后总分至少是 `EXACT_WEIGHT`）；`tests/test_deep_search.py` 的离线 fixture 继续把 `_exact_candidates` 打成空。

## 2026-11-07：精确（AND）检索这一路先关着

- 起因：稀土测试集 9 篇只找到 2 篇，其中 `10.2147/ijn.s434873`（ceria 抗氧化）和 `10.1016/j.inoche.2026.117182`（Er/Yb 氢氧化物空心球）连候选池都进不去。
- 实测（OpenAlex，2026-11-07）：
  - 这两篇用标题原文能查到（`search=` 排名 11/50 与 1/4），但用会话里的长检索词（5–6 个词）在**前 100 条里一次都没出现**；换成按日期排序也不出现。
  - 原因：OpenAlex 的 `search=` 按词重合度排序，长查询召回一大片高被引文章，专有名词差一个词就掉出前 100（该文写 `dioxide`，会话检索词写 `oxide`）。
  - 换成 AND 语义（`filter=title_and_abstract.search:<2–3 个词>`）结果集缩到几十到几千，目标重新出现：`cerium dioxide nanoparticle` 排名 22、`cerium nanoparticle drug` 排名 34、`erbium ytterbium hydroxide` 排名 3、`hollow lanthanide hydroxide` 排名 1。
- 做法：`src/litloop/search/deep.py` 新增 `_exact_terms(queries, core_terms)`（每条检索词取前三个实词，再补一条「元素 + nanoparticle + 功能词」）与 `_exact_candidates(terms, ...)`（`_pages` 取每种 60 条），在 `_start` 里作为「精确这一路」入池，`via` 记 `exact: <词>`。`tests/test_deep_exact_queries.py` 5 个。
- 结果：稀土集上开启后候选池从 7/9 升到 **8/9**（只差 `10.2147/ijn.s434873`），但排名把它们埋在 97–3726 名，读完 120 篇只找到 **1** 篇（关闭时是 2 篇）；花 668 积分、331 秒。
- 决定：代码留着，用 `deep_exact_queries`（默认 `false`）控制。理由：召回确实变好，但 `_score` 给不了 AND 命中应有的优势——同一批 60 条最常被引文章都拿同样的 `exact:` 标记，无法区分。等排序能识别「标题里整短语命中」再打开。
- 下一步（写进 TODO）：给标题/摘要里**完整短语命中**的记录单独的加分项，然后在三个材料测试集上重放对比。
- 教训：修「查不全」先分清是召回问题还是排序问题；这次是召回提高了、排序没跟上，只看池子大小会得出相反结论。

> 已完成的工作、实验结论和用户做的决定，按主题和日期归档；从 [TODO.md](../TODO.md) 移来（2026-10-18 起）。
> 进度和待办仍记在 TODO.md；设计与验收标准见 [CHARTER.md](../CHARTER.md)。

## 2026-11-07：设置页写明数据目录在哪

- 背景：用户装完新 MSI 打开 app，看到的是上次的检索会话，问「为什么还是有残留数据」。程序装在 `D:\Program Files\LitLoop`，数据一直在 `C:\Users\Echo\.litloop`（约 2.8 GB：papers、cache、chrome-real、browser、screening、eval），安装包与卸载都不碰它——这个设计是对的（升级不丢数据），但界面上没有任何地方说清，用户只能猜。
- 做法：`src/litloop/desktop/server.py` 加 `GET /api/data-dir`（返回 `config.DATA_DIR` 的路径与是否存在）；`app/src/lib/api.ts` 加 `settingsApi.dataDir()`；`app/src/components/settings-view.tsx` 的 `SettingsPage` 顶部加一行「数据目录 <路径>（论文、检索记录与设置都在这里，卸载不会删除）」+「打开」按钮。
- 为什么用独立接口而不是塞进 `/api/settings`：设置项是「可以改的配置」，数据目录是只读事实，混进去会让「保存设置」的语义变模糊（`update()` 会把键写进 `config.json`）。
- 测试：`tests/test_app_server.py::test_the_data_dir_is_told_to_the_app`（返回路径等于 `config.DATA_DIR`、带 `exists` 布尔）；`npm run build` 与 `npm run lint:copy`（No issues found）通过。
- 还没做：卸载时问「是否保留你的数据」——MSI 目前不删 `~/.litloop`，也不问，属于同一类「让用户知道数据在哪」的问题，排在待办。

## 2026-11-07：卸载/升级前先关掉运行中的 LitLoop

- 背景：2026-11-06 用户装完 MSI 后点卸载，报 `写入文件 D:\Program Files\LitLoop\15362e21.rbf 时出错`（见下一条「卸载失败的真正原因不是权限」）。NSIS 安装包自己会先结束进程，Tauri 的 WiX 模板不会，所以只要 app 开着，卸载或升级就会撞上同一个错。
- 做法：把 tauri-bundler v2.12.3 的 WiX 模板复制一份到 `app/src-tauri/wix/main.wxs`，只加两处——一个 `CloseRunningApp` 自定义动作（`taskkill /F /T /IM litloop-app.exe`，`Execute="deferred"` + `Impersonate="no"` 跟着安装序列一起提权，`Return="ignore"` 因为没在跑时 taskkill 会返回 128），以及 `InstallExecuteSequence` 里的 `<CustomAction Id="CloseRunningApp" After="InstallValidate" />`；`tauri.conf.json` 的 `bundle.windows.wix.template` 指过去。
- 为什么放在 `After="InstallValidate"`：安装与卸载都经过这一格，且都在 `InstallInitialize`（以及 MajorUpgrade 卸载旧版本）之前，能赶在任何文件被删除或替换前动手；写在一个 `CustomAction` 里对两种情况都生效，不用分别挂到 `InstallExecuteSequence` 和 `InstallUISequence`。
- 代价：模板是**跟 Tauri 版本绑定的副本**，升级 tauri-cli 后要和上游 `crates/tauri-bundler/src/bundle/windows/msi/main.wxs` 对一遍（上游改动没进来时会静默用旧模板）。TODO 里记了这条。
- 顺带：`scripts/build_release.py` 加 `--bundles nsis|msi`，只打一种包时不用等另一种；版本升到 **1.18.3**，装过的 1.18.2 能按 MajorUpgrade 正常升级。

## 2026-11-06：MSI 换掉默认位图，只出中文一份

- 用户反馈：「那个红色图标光盘好丑」，同时问「没有为当前用户 / 为所有人安装的选项吗」。
- 那张红色光盘是 **WiX 自带的 dialog 位图**（`WixUIDialogBmp` / `WixUIBannerBmp`），随 WiX 模板带进来，跟我们自己的资源无关。做法：新增 `scripts/make_installer_images.py`（Pillow，用 `icon.png` 与品牌蓝），生成 `app/src-tauri/icons/wix-banner.bmp`（493×58，白底、图标 + LitLoop + 学术文献 Agent + 底部蓝条）与 `wix-dialog.bmp`（493×312，深蓝渐变、图标 + 名称 + 一句话 + 仓库地址），在 `bundle.windows.wix.bannerPath` / `dialogImagePath` 指过去；生成的 `main.wxs` 里能看到 `<WixVariable Id="WixUIBannerBmp" …/>` 与 `<WixVariable Id="WixUIDialogBmp" …/>`。
- 为什么写脚本而不是手工放图：MSI 只认固定尺寸的 24 位 BMP，改文案（比如以后换版本号、换仓库地址）要重画，脚本一行命令就能重来。
- 同时把 `bundle.windows.wix.language` 从 `["zh-CN", "en-US"]` 收成 `["zh-CN"]`：两个语言会打出**两个独立产品**（不同的 PackageCode + ProductLanguage），用户先后装两次就会在「应用和功能」里出现两份 LitLoop——这次真机上就发生了（事件日志 21:40:53 zh-CN、21:41:44 en-US）。发版说明里写的是「一个包」，所以只留中文；要给英文用户，走 NSIS 包（它的语言跟随系统，不会变成两份）。
- 「为当前用户 / 为所有人」：MSI 一律 `ALLUSERS=1` 按机器装（写 Program Files + HKLM + 要管理员），Tauri 的 WiX 模板不提供 per-user 分支；这个选择只有 NSIS 包有（`installMode: "both"`）。分工写进发版说明：普通用户用 `.exe`，批量部署用 `.msi`。

## 2026-11-06：卸载失败的真正原因不是权限

- 现象：用户在「应用和功能」里卸载，报 `写入文件 D:\Program Files\LitLoop\15362e21.rbf 时出错。请确认你是否可以访问这个目录。`，安装目录 5299 个文件一个没删；改用管理员终端再卸载，一次成功，`D:\Program Files\LitLoop` 只剩空目录。
- 排查：UAC 策略是 `ConsentPromptBehaviorAdmin=0`（提权不弹窗）、`FilterAdministratorToken=1`，当前用户在 Administrators 组但令牌是 deny-only，所以「没弹 UAC」是这台机器的策略，不能当成提权失败的证据。MSI 本身声明正常：`InstallScope="perMachine"`、`WordCount=2`、有 `MajorUpgrade`。
- 真正原因：卸载时 **LitLoop 还在运行**（我 21:56 为测首次引导起的实例，占着 `litloop-app.exe` 与 `python\python.exe`）。Windows Installer 删不掉被占用的文件，就把它们改名挪走并写回滚文件 `.rbf`，写不进安装目录就报错。
- 要修的：卸载/升级前先关闭运行中的实例。NSIS 包自带这个动作，WiX 模板默认没有；用户开着 app 升级一定会复现，所以排在 MSI 下一轮（改 `bundle.windows.wix.template` 加关闭实例的自定义动作）。
- 顺带记一条打包的坑：`build/runtime` 是快照，**改了 Python 代码必须重跑 `python scripts/build_release.py`**，只跑 `npm run tauri build` 打出来的包还是旧代码。

## 2026-11-06：OpenAlex 的匿名额度按出口 IP 共享

- 用户在空数据目录下点「检测」，检索接口那一步红着：`无法连接 OpenAlex：出版商拒绝访问，可能需要学校认证`。
- 实测：直连 `https://api.openalex.org/works` 返回 200（响应里明确写「No API key, so this request shares one free daily budget ($0.10) with everyone on your network's IP」）；经本机代理出口返回 429 `Rate limit exceeded`。也就是说**匿名额度是同出口 IP 共享的**，别人用完了，没填 Key 的请求就会被拒。
- 原本文案错在把出版商站点的「拒绝访问 → 可能需要学校认证」套到了 OpenAlex 上。改法：新增 `_openalex_failure(raw, has_key)`——限流/拒绝访问时，没填 Key 说「这个网络出口的匿名额度已经用完。填一个免费 Key 就能用，或换个网络再试」，填了 Key 说「这个出口被限流，稍后再试」；并且没填 Key 时这一项降级成黄色提示（`ok=None`，可选），不再是红色错误。首次引导的说明也补了「共享匿名额度」这句。测试两条钉住文案（不含「学校认证」）。

## 2026-11-06：安装时删掉程序不读的文件

- 现象：用户点 MSI 安装，界面停在「正在安装 LitLoop」、进度条一直 0%，一分半钟后才走完。查下来不是卡死：Windows Installer 对安装目录**逐个文件**写盘，装完是 5299 个文件、279 MB，从 `21:33:53` 到 `21:35:29` 共 96 秒、约每秒 55 个文件；WiX 的进度条只在收到进度消息时前进，加上杀毒软件实时扫描每个文件，前面那段时间就一直显示 0%。
- 做法：`scripts/build_release.py` 新增 `prune(site)`，在装配运行时的时候删掉**运行时不会导入**的文件——`__pycache__`/`*.pyc`、`*.pyi`、`*.h`、目录名恰为 `test`/`tests` 的整个子树；只删 `site-packages` 里的，`litloop` 自身与 `numpy.testing` 这类真模块不动。本次删了 969 个文件 / 13 MB，运行时 4329 个文件 / 257.5 MB。
- 为什么按文件名规则而不是白名单：白名单会随依赖升级失效，而这些类型在运行时确实不会被 import（`.pyi` 只给类型检查器，`.h` 只给编译期，`tests` 目录不参与导入）；规则简单，也能被 `tests/test_build_release_prune.py` 钉住（含「名字以 test 开头的真模块要保留」和「site-packages 不存在时不出错」）。
- 待实测：用裁剪后的运行时重打 MSI，卸载重装对比耗时与体积。

## 2026-11-06：诊断包：一份 zip 说清版本、设置和最近的日志

- 背景：用户说「下不下来」时，我们只能隔着聊天问版本、问设置、让他去翻终端输出；日志只走 stderr，关掉窗口就没了。
- 做法：新增 `src/litloop/diagnostics.py`，`collect()` 收版本、Python、系统、数据目录里各类文件的数量、**脱敏后的设置**、可选组件与 uv 的状态、最近 300 行日志；`write_bundle()` 打成 `~/.litloop/exports/litloop-diagnostics-<时间>.zip`，内含 `diagnostics.json`、`log.txt`、`README.txt`（说明包里有什么、没有什么）。
- 脱敏规则：键名匹配 `api_key|token|secret|password|cookie|session_id` 且值非空 → `***`；空值原样保留（能看出「没填」和「填了」的区别，这正是排查时最常问的）。
- 日志：`src/litloop/log.py` 加一个 `_RingHandler`（`collections.deque(maxlen=400)`）挂在同一个 logger 上，`recent(limit)` 取末尾若干行。日志仍然只写 stderr，不落盘——诊断包是用户主动导出才带上这些行。
- 三个入口：设置页右上角「导出诊断包」（导出后显示路径与大小、可「打开文件夹」）、`litloop diagnose [-o 目录]`、`POST /api/diagnostics`。
- 为什么不含 PDF 与 Zotero 数据：诊断包会被人转手（贴进 issue、发给别人），论文本身与文献库属于用户隐私；数量统计足够看出「一篇都没下下来」。
- 测试：`tests/test_diagnostics.py` 5 个（脱敏、`collect` 的字段、日志进包、zip 内容且不含明文 Key、可指定文件名）、`tests/test_app_server.py` 加 1 个（接口返回路径与大小）。
- 待实测：在装了安装包的机器上点一次，确认 `~/.litloop/exports` 可写、中文路径不乱码。

## 2026-11-06：MSI 安装包也能打出来

- 背景：2026-11-05 用户要求「也提供标准的 msi，让用户选安装位置」。
- 做法：`app/src-tauri/tauri.conf.json` 的 `bundle.targets` 改成 `["nsis", "msi"]`，`bundle.windows.wix.language` 设 `["zh-CN", "en-US"]`；`.github/workflows/release.yml` 的校验和步骤同时收集 `bundle/nsis/*.exe` 与 `bundle/msi/*.msi` 写进 `bundle/SHA256SUMS.txt`，`upload-artifact` 与 `softprops/action-gh-release` 的 `files` 都带上 msi，发版说明改成「两个包选一个」。
- 产物：本机打出 `app/src-tauri/target/release/bundle/msi/LitLoop_1.18.2_x64_zh-CN.msi`，**134,520,105 字节 = 128.3 MiB**（NSIS 是 101.8 MiB，MSI 的 CAB 压缩率低一些）；用 Windows Installer COM 接口读属性得到 `ProductName LitLoop`、`ProductVersion 1.18.2`、`ProductLanguage 2052`、`ALLUSERS=1`；对话框表里有 `InstallDirDlg`、`BrowseDlg`、`LicenseAgreementDlg`，说明安装时可以选安装位置（正是用户要的）。
- 有两点要注意：①文件名带语言后缀（`_x64_zh-CN.msi`），所以发版说明里写 `*_x64_*.msi` 而不是写死 `en-US`；②`ALLUSERS=1` 是**按机器安装、需要管理员权限**，与 NSIS 的 `installMode: "both"` 不同，说明里要写清。
- 为什么本机构建看起来像「卡死」：第一次用 `build_release.py --bundle` 时把输出经 `Select-Object -Last 25` / `*>` 交给 PowerShell 管道，cargo 的 stderr 写满管道缓冲后阻塞，`rustc` CPU 停在 50 秒上不动两小时——`Compiling litloop-app` 是最后一行日志，`bundle/msi` 其实在 12:17 就已经产出。结论：Windows 上跑长构建要交给 `cmd /c ... > log 2>&1` 或直接写日志文件，不要经 PowerShell 管道转发。
- 待实测：真机装一次 MSI（确认安装位置页、卸载时是否问保留 `~/.litloop`）、干净 Windows 验收；CI 里的 MSI 还没跑过（下一次打 tag 会一次出两个包）。

## 2026-11-06：内置 Agent 拿到自己的规则

- 背景：2026-11-05 盘点发现，`_run_builtin()` 把给外部 Agent 的提示词直接当用户消息（第一句是「用 litloop 技能…」），调 `run_task()` 时又没传 `system`，内置模型手上只有 5 个工具的简短描述——没有四档口径、没有批次流程；步数还固定 8，三批深度检索就见底。
- 做法：新增 `src/litloop/agents/system.py`（`SYSTEM` 文本 + `system_prompt()`），内容从 `skills-src/shared/screening.md` 摘过来：四档怎么判、拿不准往高评、只有标题时注明「仅凭标题」、快速查找五步、深度检索六步、不许下载与写 Zotero、不许编造。`_run_builtin()` 传 `system=system_prompt()`，步数改成 `min(4 + 2 × 批数, 24)`（批数没填按 5），快速查找仍 8。
- 一起改的两处：①`build_prompt(form, skill=True)` 加参数，内置后端传 `False`，第一句变成「做深度检索：…」；②`screening_save` 可以不传 `session` 新建会话（这时必须给 `question`），并把 `title`/`year`/`journal` 一并存下——之前快速查找在内置后端里根本没有会话可写，等于快速检索的评分保存不了。
- 为什么用系统提示词、不把技能文档整段塞进用户消息：技能文档里还有 `litloop_search` 这类 MCP 工具名与呈现/用户选择流程，和内置后端的 5 个工具对不上；只抄判断口径与批次流程，其余靠工具描述。
- 测试：`tests/test_agent_tools.py` 补「不传 session 新建会话、必须给 question」「没有评分要报错」「title/year 一起存」；`tests/test_agent_builtin.py` 补「系统提示词与批数对应的步数预算」「内置提示词不再提技能」。
- 还没做：真实 Key 实测（DeepSeek 与本地 Ollama 各一次）、按任务分模型、用测试集比较两个后端的评分质量。

## 2026-11-05：内置 Agent 现在的样子（盘点）

- 已有的：`agents/client.py`（Anthropic 原生 + OpenAI 兼容两套协议、统一返回、本机地址不走代理、`test_model()` 用一次 `ping` 工具调用验连通）、`agents/runner.py`（问模型 → 跑工具 → 再问，工具出错转成文字不中断）、`agents/tools.py`（`search`、`deep_search_start`、`deep_search_next`、`deep_search_status`、`screening_save` 五个）、`desktop/agent_runner.py` 里的内置分支（进度文案、抓 session、每秒最多写一次盘、取消）、设置页「内置 Agent」一组与 `agent_backend` 开关；22 个测试。
- 盘出来的三处缺口（写进 TODO 待办池「app → 后端 B」）：
  1. **提示词借的是后端 A 的**：`_run_builtin()` 把 `build_prompt()` 的产物当用户消息，第一句是「用 litloop 技能…」，而内置模型没有技能文档；调 `run_task()` 时也没传 `system`（默认空串），所以模型只看到五个工具的简短描述，没有评分口径与批次流程。
  2. **步数上限 8 对深度检索偏紧**：一次深度检索是「建池 → 每批保存 → 取下一批」，三批就接近上限，会以「到 8 步还没有给出结论」收尾。
  3. **从未用真实 Key 跑过**：全部验证都是假模型（含一条真实 HTTP 结构的桩）。
- 判断：管线是通的、可切换可取消、失败有提示，但「能跑」和「跑得和后端 A 一样」之间差的就是这段系统提示词；先用自测把提示词和步数改好，再做真实 Key 实测与两个后端的评分质量比较。

## 2026-11-05：`_core.py` 抽出 Elsevier 文章 API 一段（2873 → 2340 行）

- 背景：`src/litloop/publishers/strategies/_core.py` 2873 行，是「不拆」约定里最大的一块；但它里面至少有一整段是**自成一体的**——ScienceDirect 的文章 API：发请求、解析 XML 附件、挑 PDF、落盘。这一段不碰浏览器、不碰 DOM、不依赖 `_core` 的模块级状态，正好是最安全的切口。
- 做法：新增 `src/litloop/publishers/strategies/_elsevier_api.py`，原样搬走 `_elsevier_header` … `_try_elsevier_api` 共 18 个名字（`try_elsevier_api`、`_extract_elsevier_pdf_attachment_eids` 等）；`_core.py` 在原位置放一行 `from ._elsevier_api import (...)` 回导，**所有调用处不用改**（`sources/publishers.py`、策略注册表、测试都还从 `_core` 导入）。
- 唯一的方向问题：这一段有三处调 `_persist_api_cookies`，它是 `_core` 里管 cookie 的。为避免循环导入，`_elsevier_api.py` 里放了一个同名薄包装，函数内 `from ._core import _persist_api_cookies` 再转发；两个模块之间因此没有模块级循环。
- 验证：`196 passed, 1 skipped`（`-k "elsevier or publisher or fork_fixes or strategies"`）；`import litloop.publishers.strategies._core` 正常，`try_elsevier_api.__module__` 已是新模块；全量与一致性检查见提交前的运行结果。
- 没动的部分：`_visible_browser_download`（约 400 行）、`_browser_download_with_fallback`、`_visible_browser` 以及与浏览器状态互相引用的那批函数仍留在 `_core.py`；各出版商的具体策略在 `publishers/strategies/<publisher>.py` 里（`_core` 里没有类），它们大量调用这些函数，切开的风险远大于收益，等有真实网络回归手段再说。

## 2026-11-05：安装包再加一个 MSI，并把诊断包写进发布要求

- 用户 2026-11-05 定：除了 NSIS，再出一个标准的 MSI 安装包，让用户能选安装位置（NSIS 的 `installMode: "both"` 已经给「装给所有人 / 只装给自己」，但目录是固定的）。理由：企业/实验室部署习惯用 MSI，也方便以后进软件分发渠道。
- 做法（写进 CHARTER「发布」）：`bundle.targets` 加 `msi`，两个安装包共用同一份 `build/runtime`，同一次发布一起上传，`SHA256SUMS.txt` 覆盖两者；发版流程里两个包各装一遍、卸载一遍。Tauri 的 MSI 由 WiX 构建，CI 上不需要额外装 WiX（Tauri 自己下）。
- 同一轮把「诊断包」定为发布要求：设置里一个「导出诊断包」，含版本、系统信息、最近一次任务日志与脱敏设置，不含 PDF 与凭据——现在用户报「下载失败」只能让他自己翻日志。
- 代码还没动，先记进文档；`TODO.md` 的安装包条目里两条待办（MSI、诊断包）。

## 2026-11-05：对项目缺口的盘点（用户问「还差什么」，认可后整理进文档）

- 用户问「不要直接开始，这个项目你觉得我们还差什么没做或者需要改进」。我给了一份按「产品 / 工程债 / 推广合规 / 建议顺序」分的盘点，用户 2026-11-05 答复「你提的意见都很好，先整理进文档」，所以这一条只记录判断与去向，不含实现。
- 产品上的真缺口：①**分析归纳**完全没做、验收标准都没定，是五步闭环里唯一空着的一步（对应「读不过来」）；②**中文文献**（知网/万方/维普与学位论文）完全没有；③**深度检索查不全**（稀土 9 篇只找到 2 篇；PDC 25/26、SiC/Al 17/19）——稀土是结构性失效，现有两路候选（检索词 + 共同引用）对「分支多、互引少」的课题无能为力，需要第三路候选；④**系统综述只做了一半**（没有中断续跑、双人筛选与一致性、检索式与复现日期存档）；⑤**追踪是半闭环**（只能进下载队列，不能并回会话筛选；只在打开 app 时检查）；⑥**快速检索 6–10 秒且无缓存**。
- 工程债：三个巨型文件仍是禁区却还在长（`_core.py` 2873、`sources/__init__.py` 2112、`server.py` 1731）；数据层 JSON + 文件锁、候选池整份读写、无迁移；没有真实网络回放与安装包冒烟；发布缺自动更新与诊断包；体积 101.8 MiB 与冷启动；筛选页缺批量与撤销；错误提示只说原因不说下一步。
- 去向：缺口逐条落进 `TODO.md`（阶段 3 的缺口、中文文献、快速检索缓存、工程债一节），MSI 与诊断包落进 CHARTER「发布」；「不拆大文件」的约定列为待用户决定。
- 建议顺序（未采纳，等用户定）：先定「分析归纳」的最小验收标准 → 深度检索补第三路候选（作者/机构追踪 + 引用回溯二层，用三个材料测试集离线评估）→ 发布线补自动更新与诊断包 → 技术债（抽竞速/兜底、JSON 换 SQLite）放在下一个功能之前。

## 2026-11-05：CLI 的版本号比较把预发布当成了更大的版本（已修）

- 写 `tests/test_cli_commands.py`（14 个：学校类型标签、DOI 文件、版本元组、cloakbrowser 版本检查三种结果、`_apply_school_config` 清另一通道、`_access_url`、机构名解析与自动提示、路径状态）时发现 `_parse_version_tuple("1.2.3b1")` 得 `(1, 2, 31)`：它把 token 里的所有数字都拼起来，`3b1` 变成 31，于是预发布版看起来比正式版新，`doctor` 的 cloakbrowser 版本下限检查会漏报。
- 改法：只取 token 开头的连续数字，`3b1` → 3，`b1` → 0。影响面仅限 `CLOAKBROWSER_RECOMMENDED_MIN` 的比较。

## 2026-11-05：`litloop://session/<id>` 直接打开某个筛选会话

- 目标：Agent 在对话里可以给一条链接（或用户把链接存进笔记），点开就跳到对应的筛选会话，不用在「历史」里翻。
- 做法：Tauri 的 `tauri-plugin-deep-link`（`app/src-tauri/Cargo.toml`、`lib.rs` 里 `.plugin(tauri_plugin_deep_link::init())`、`capabilities/default.json` 加 `deep-link:default`），协议名在 `tauri.conf.json` 的 `plugins.deep-link.desktop.schemes = ["litloop"]`，安装包会在安装时写注册表。前端 `app/src/App.tsx` 用 `onOpenUrl` 监听，正则 `/^litloop:\/\/session\/([^/?#]+)/` 取会话 id，然后 `setSid` + `setSection("screen")` + `setHistory(true)`；不在 Tauri 里（vite preview）时 `onOpenUrl` 被拒绝，静默忽略。
- 为什么只支持「打开会话」一种：这是唯一有稳定 id、用户会想直接跳过去的东西；检索词、下载任务都还要先决定用哪个后端，先不做。
- 开着 app 时点链接：`tauri-plugin-single-instance` 必须最先注册，它把带 `litloop://` 的命令行参数以 `litloop-url` 事件发给现有窗口（顺带取消最小化并抢焦点），前端同一个 `openLink()` 处理两种来源。
- 技能文档（`skills-src/shared/screening.md` 第 5 步）告诉 Agent 把 `litloop://session/<session>` 和表格一起给用户，`scripts/build_skills.py` 重新生成。
- 还没做：安装包实测（要装一次、点一次链接）。

## 2026-11-05：第一个正式 Release 发出去了（v1.18.2）

- tag `v1.18.2` 触发 `release.yml`（run `42013235542`），整条流水线约 20 分钟跑完：npm 构建、装配嵌入式运行时、Tauri release 编译、写 SHA256SUMS、发 Release。
- 产物：`LitLoop_1.18.2_x64-setup.exe`（106,757,379 字节 = 101.8 MiB）与 `SHA256SUMS.txt`（96 字节），挂在 https://github.com/dysprosium231/litloop-paper-agent/releases/tag/v1.18.2 ，`draft=false`。
- 第一次 tag `v1.18.1` 失败的原因已单列一条（依赖装错解释器），修好后没有改历史 tag，而是把版本升到 1.18.2 重发——已经推上去的 tag 不删。
- 两份 README 的「安装与启动」改成先给下载链接（约 102 MiB、未签名要过 SmartScreen），体积数字从 110 MiB 更正为实测值。

## 2026-11-05：发布流水线第一次失败——运行时装进了 3.13 的轮子（已修）

- run `42012227521`（tag `v1.18.1`）在「Stage the runtime and build the installer」失败：`ImportError: No module named 'numpy._core._multiarray_umath'`，numpy 报「`_multiarray_umath.cp313-win_amd64.pyd` 与 python cpython-314 不兼容」。原因是 CI 的 `setup-python` 用 3.13 跑 `pip install --target build/runtime/...`，`--target` 不改变解释器，于是把 cp313 的 wheel 铺进了 3.14 的嵌入式运行时；本机是 3.14，所以一直没暴露。
- 改法：装配脚本先把 `uv.exe` 放进运行时，再用 `uv pip install --python build/runtime/python.exe --target ...` 按**嵌入式解释器**解析依赖（`UV_CACHE_DIR` 指到 `build/cache/uv`，默认的 `~/.cache/uv` 在某些机器上不可写，实测本机 `D:\Echo\.cache\uv\.lock` 拒绝访问）；没装 uv 时退回 pip，但显式给 `--only-binary :all: --platform win_amd64 --implementation cp --python-version 3.14`。
- 验证：本机两条分支都跑通，运行时 283 MB（uv）/ 292 MB（pip），`verify()` 导入 litloop、pymupdf、pymupdf4llm、fastapi、mcp 正常。已经发出去的 tag 不能直接改，于是把版本升到 **1.18.2**、重新打 tag `v1.18.2`，让流水线对着修好的脚本再跑一遍。

## 2026-11-05：远程协助页面一直打不开（已修）

- 写 `tests/test_remote_assist.py`（8 个：找一个空闲端口、`url`/`lan_url`、首页含出版商名、`/api/status` 字段、`POST /api/done` 唤醒等待者、超时、404、重复 `stop()`）时发现：`_PAGE_TEMPLATE.format(...)` 会去解析页面里的 CSS 与 JavaScript 大括号，`* { box-sizing: ... }` 直接抛 `KeyError: ' box-sizing'`，首页永远 500。也就是说「手机扫码确认验证」这条路径从上线起就没能用过，只是没人打开过页面。
- 改法：模板改成 `string.Template`，占位符用 `$publisher`/`$status_class`/`$status_text`/`$browser_url`，`_serve_page` 改用 `substitute()`；顺带 `html.escape()` 出版商名与浏览器地址（地址来自网页，不该直接拼进 HTML）。
- 影响：`litloop_login` 走到 SSO/人机验证时给用户的局域网页面现在能正常显示并接收「完成」信号。

## 2026-11-05：PDF 提取的段落分隔被重新拼没了（已修）

- 写 `tests/test_pdf_extractor.py`（9 个：真实小 PDF 的取文本、坏文件与缺文件、字节流、图注匹配与短句过滤、连字符折行、列表行、空白压缩）时发现 `_clean_text()` 有 bug：空行被压成 `""` 放进结果列表，最后 `"".join()` 一拼就没了，所以「保留段落分隔」这句注释与实际行为不符——提取出来的全文里段落全连在一起。
- 改法：空行改成往结果里放 `"\n"`，拼接后就是空行；`_clean_text("a\n\n\n\nb")` 现在得 `"a\n\nb"`。
- 影响：PDF 提取出的纯文本段落结构恢复；`download/markdown.py` 与摘要翻译读到的文本会多出空行，属于更接近原文。

## 2026-11-05：数据模型有了测试，顺手去掉一处多余空行

- `models.py`（266 行）是 Agent 看到的两种结果形状（`Paper`、`FetchResult`），一直没有测试。
- `tests/test_models.py` 12 个：JSON 往返、未知字段被丢掉、Markdown 只写有值的字段、`to_text` 只含标题摘要正文、`_content_quality` 的五种值、`FetchResult.from_paper` 的五条分支（成功 / 只有 PDF / 没配学校 / 配了学校要登录 / 摘要或短文本）、尝试记录与下一步动作的序列化。
- 顺带修的 bug：`FetchResult.to_text()` 在非成功状态下，`Paper.to_text()` 只返回标题时会带一个尾换行，拼上 `"\n\n"` 后正文中间多出一行空白；现在先 `strip()` 再拼。

## 2026-11-05：内置 Agent 取消用例的竞态

- CI 上 `tests/test_agent_builtin.py::test_cancel_stops_a_builtin_run` 偶发失败（ubuntu 3.11）：`cancel()` 之后状态先写成 `cancelled`，工作线程的 `finally` 才把自己从 `_BUILTIN` 里删掉，测试在 `_wait()` 返回后立刻断言 `running() is None` 就撞上中间态。
- 改法：断言前用带 5 秒截止的轮询等待 `running()` 变空（与同文件 `_wait()` 同一套路），不改产品代码。

## 2026-11-05：OpenAIRE 与 DOAJ 的取链规则有了测试

- `tests/test_oa_discovery.py` 8 个：OpenAIRE 只认 `bestaccessright == OPEN` 的记录、取 children 里的 `instance.url`、没有就退回 `webresource.url`、下载时 `require_pdf_like_url=False`、503 直接放弃、全无链接返回 None；DOAJ 只认 `type == fulltext` 的链接、第一条下不到就试第二条、无结果返回 None。
- 顺手确认：两个来源都新建 `requests.Session()` 并设 `trust_env = False`（不走系统代理），UA 用统一的 `USER_AGENT`。

## 2026-11-05：Europe PMC 与 PMC 的候选链接有了测试

- 这两个来源一直没有测试（`grep` 扫出的空洞清单里 `sources/europepmc.py` 81 行），改起来心里没底。
- `tests/test_europepmc.py` 9 个：候选链接只认「`documentStyle == pdf` 且 URL 看着像 PDF」、单个对象形式的 URL、畸形 payload、取第一个候选下载并回填 DOI、一个都下不到返回 None、PMC 先问 idconv 再拼 `/pmc/articles/<pmcid>/pdf/`、占位邮箱（`@example.invalid`）不随请求发出、查询抛异常当没找到、DOI 里的斜杠按 `quote` 默认规则不转义。
- 顺带确认的既有行为：`urllib.parse.quote` 默认 `safe="/"`，所以 Europe PMC 查询串里的斜杠是原样发出去的。

## 2026-11-05：BibTeX 引用键在缺作者缺标题时改用 DOI

- 现象：`citations/bibtex_crossref._make_cite_key()` 在 Crossref 既没给作者、也没给标题时算出 `"xxxx"`（年份占位），`or doi…` 那句兜底永远走不到——几条这样的记录会共用一个引用键，BibTeX 里出现重复 key。
- 改法：作者和标题都空时，用 DOI 归一化成 `10_1016_j_ceramint_2021_06_118` 这样的键；其它情况仍是「作者前 6 个字母 + 年份 + 标题首词前 6 个字母」。
- 测试：`tests/test_bibtex_crossref.py` 13 个（整条字段、8 种类型映射、转义、无日期、键兜底、网络成功/空/异常）。

## 2026-11-05：排除文献时可以顺手写个理由

- 现象：`screening.prisma()` 的「排除理由」一直只有 Agent 的 `reason`——用户自己按「排除」只留了 `decision: "rejected"`，导出给投稿用的流程图时说不清为什么排除。
- 改法：条目的 `reject_reason`（可选，`docs/APP_DATA.md` 里有定义）。详情面板的「排除」改成菜单：主题不相关 / 不是研究文献 / 材料或体系不符 / 数据不可靠 / 重复文献 / 不写理由；`POST /api/sessions/{id}/decision` 多一个可选的 `reason`，只在排除时存，改成选中、取消排除或不写理由时删掉。`prisma()` 统计时用户的理由优先，没有才退回 Agent 的。
- 为什么不做成必填：筛选是求快的动作，硬要理由会让人改回「不点排除、直接留着」。菜单最后一项始终是「不写理由」，一次点击就能排除。
- 为什么存短文本而不是枚举 id：导出的 Markdown 里直接可读，旧记录不用迁移；文案以后想改也不用动数据。
- 测试：`tests/test_app_server.py::test_a_rejection_reason_is_kept_until_the_paper_is_taken_back`（存下、进 `prisma()`、取消排除、改成选中都清掉）。
- 还没实测：真实筛选时菜单是否顺手。

## 2026-11-05：追踪检查后直接列出新文献

- 现象：`watches.check()` 早就返回了新文献列表（`new` 是论文数组），但历史页只显示「找到 N 篇新文献」，看不到是哪些，要用还得自己去别处搜。
- 改法：`WatchesCard` 把每次检查返回的 `new` 存进组件状态（按追踪 id），在该行下面渲染「这次的新文献」——标题、`年份 · 期刊`，最多列 20 条（多出的提示还有几篇），右上角「加入下载」把带 DOI 的条目交给 `downloadsApi.start(papers, 追踪 · 问题)`；没有 DOI 的条目不进队列并给出提示。
- 为什么不落盘：这只是「刚才那次检查看到了什么」的展示，已见集合已经在 `watches.json` 里；再存一份会多一个要同步的状态。
- 测试：这次只改前端，`npm run build` 与 `npm run lint:copy`（No issues found）通过；后端行为不变。
- 还没实测：要真实检索额度才能看到列表。

## 2026-11-04：运行时的资源清单单独放，`cargo check` 不再要求它存在

- 现象：CI 的 `app` 任务从 492dddd（安装包带 Python 运行时）起一直红，报 `resource path ../../build/runtime doesn't exist`。Tauri 的 build script 在编译期校验 `bundle.resources` 里列出的每个路径，而 `build/runtime` 是 `scripts/build_release.py` 现场装配的、不进仓库，CI 只跑 `cargo check`，自然没有这个目录。
- 改法：`app/src-tauri/tauri.conf.json` 只留开发与检查要用的配置（窗口、CSP、NSIS 安装方式、图标），把 `bundle.resources: {"../../build/runtime/": "python/"}` 移到 `app/src-tauri/tauri.release.json`；`scripts/build_release.py --bundle` 调 `npm run tauri build -- --config src-tauri/tauri.release.json` 合并进来。
- 为什么不在 CI 里 `mkdir build/runtime`：那会把「空的运行时」打进去，掩盖真正的问题；也不能把资源改成可选——路径写错了宁可编译时就报。
- 验证：把 `build/runtime` 移走后 `cargo check` 通过（22.5 秒）；带 overlay 重新打包出 `LitLoop_0.1.0_x64-setup.exe` 109.83 MiB，与之前一致。

## 2026-11-04：流程统计能导出成 Markdown

- 系统综述要把「检索到多少、去重后多少、纳入多少」写进手稿，所以除了历史页上的一行，再给一份文件：`screening.prisma_markdown(session)` 出 Markdown（阶段/篇数表、每次检索的时间与新增数、前 10 条排除理由），`citations/session_export.prisma_export(session)` 写到 `<output_dir>/exports/<session>-prisma-<时间>.md`。
- 入口：历史记录展开区「检索流程」右侧的「导出流程」，走 `POST /api/sessions/{id}/prisma/export`；没有做成 SVG 流程图——用户要的是能贴进稿子的数字，Markdown 表直接可用，画图可以以后再补。
- 测试一条（`tests/test_screening.py::test_prisma_export_writes_a_markdown_table`，用临时 `output_dir`）。

## 2026-11-04：追踪在 app 打开时自动检查

- `search/watches.py` 的 `check_due(config)`：只检查「上次检查早于 `watch_check_days`（默认 7 天）」的追踪，一次 `_DUE_LOCK` 保证不会重入；单个追踪报错记进结果继续下一个（一个坏检索式不该让整轮检查失败）。返回 `{"checked": [...], "new_total": N}`。
- 接口 `POST /api/watches/check-due`；app 每次打开调一次（`use-system-notices.ts` 的 `pollWatches`），`new_total > 0` 时发系统通知「追踪有新文献：N 篇新文献：课题 1、课题 2」。
- 为什么不用定时器在后台轮询：追踪是「隔几天看一次」的东西，打开 app 时查一次已经够；常驻轮询会在用户没在用的时候花额度（每次检查是 50 条检索）。
- 测试：`tests/test_watches.py::test_check_due_only_runs_watches_older_than_the_configured_days`（30 天前的检查、1 天前的不检查）。

## 2026-11-04：追踪（保存检索式，只报新文章）

- 阶段 4 的第一块，只做数据与接口，界面下一块：`src/litloop/search/watches.py`，文件 `~/.litloop/watches.json`（`store` 加锁、整份替换），条目记 `question/query/core_terms/session/created/checked/last_new/seen`。
- 已见文章按 `doi:<DOI>` 记，没有 DOI 退回 `title:<归一化标题>`；`seen` 最多留 5000 条（够一个课题追很多年）；列表接口不返回 `seen`，只给 `seen_count`，免得一条追踪拖几百 KB 给前端。
- `check(wid)`：用保存的检索式跑一次快速检索（`sort="date"`、50 条），把没见过的挑出来返回，同时把这批全部记进 `seen`——同一篇不会报两次；网络或积分错误由服务端转成 502。
- 接口：`GET /api/watches`、`POST /api/watches`（从某个检索会话取问题、最后一次检索式与核心词，会话里的文章都算已见）、`DELETE /api/watches/{id}`、`POST /api/watches/{id}/check`；会话没有检索式时退回用问题当检索式。
- 测试：`tests/test_watches.py` 6 个（只报新的、重启后还在、列表不含 seen、空检索式、删除与未知 id、无 DOI 按标题记），`tests/test_app_server.py` 加 1 个（从会话保存、检查、删除、未知 id 404）。

## 2026-11-04：检索记录能数清从命中到纳入的流程

- 系统综述要的 PRISMA 统计，第一块先做「数得出来」：`search/screening.prisma(session)` 从已有筛选记录算 `identified`（各次检索的结果数之和）、`duplicates`（其中已在会话里的）、`screened`（用户看过的篇数）、`included`/`excluded`（用户点过「加入下载」/「排除」的）、`low_without_decision`（Agent 评为低或无关、用户还没决定的）、以及排在前 10 的排除理由。
- 为此在每次检索的记录里加 `"new": added`（去重后真正新增的篇数）。只有排序之后才知道 `added`，所以这条记录改成排完序再追加，而不是一开始就写。
- 不另建 PRISMA 文件：这些数字都能从已有记录推出来，旧会话也能立刻看到统计（老记录没有 `new`，重复数按 0 算）。
- 入口：`GET /api/sessions/{id}/prisma`；「历史记录」里展开一个会话，顶部多一行「检索流程：检索命中 / 去重后 / 纳入 / 排除 / 低相关未定」，下面列前 3 条排除理由。
- 测试：`tests/test_screening.py::test_prisma_counts_the_flow_from_hits_to_picks`（两次检索、两次重复、一纳入一排除）。
- 还没做：导出 PRISMA 流程图（SVG/表格）、中断后续跑、把排除理由做成可选项而不是自由文本。

## 2026-11-04：版面分析不进安装包（99.59 MiB）

- `scripts/build_release.py` 装配完默认删掉 `onnxruntime`、`networkx` 和 `pymupdf_layout` 的 dist-info（共 65 MB），`--with-layout` 保留。
- 依据：pymupdf4llm 2.x 只有版面模式（`to_markdown` 默认路径）需要它们；缺了就落到 `download/markdown.py` 的纯文本回退，并带一条「表格和分栏可能不规整」的警告。同一篇 PDF 实测纯文本 78,213 字符、2.7 秒，比带版面的 71,542 字符 / 24.5 秒还多、还快。
- 结果：运行时 291 MB，重新打包后 **99.59 MiB**（上一版 113.38 MiB）；打包后的 `python.exe` 导入 `litloop`、`pymupdf4llm` 都正常。
- 还没做：这两个组件改成 app 里第一次需要时按需下载（发布计划那一项），现在只能手工装。

## 2026-11-04：内置 Agent 接手 app 发起的检索

- 设置里加「用哪个后端」`agent_backend`：`command`（后端 A，起 `agent_command` 子进程，用用户自己的账号）或 `builtin`（后端 B，app 自己调模型接口）。默认仍是 `command`，装好就能用。
- `agents/tools.py` 把 app 需要的五个工具包成函数与 JSON schema：`search`、`deep_search_start`、`deep_search_next`、`deep_search_status`、`screening_save`。检索结果只留 `doi/title/year/journal/cited_by_count/is_oa/retracted`，一篇几十个字；评分先校验（相关度只有四档、DOI 不能空），错在模型这边就带文字报回去，让模型自己改。
- `agents/runner.py` 是循环：问模型 → 有工具调用就执行 → 结果按协议塞回消息 → 再问，最多 8 步。工具抛异常只变成一段「出错：…」文字，不中断任务（和 Agent 命令那条路一样，任务不该因为一次检索失败就死掉）。工具没给 id 时补 `call_{step}_{index}`，两种协议都能对上。
- `desktop/agent_runner.py` 选了内置后端时起一个线程跑循环，而不是子进程：每秒钟最多写一次运行记录（app 轮询这个文件），工具事件翻成中文进度（「深度检索：正在生成下一批」），工具结果里的 `session` 抓到就记下来，取消用 `threading.Event` 在每次工具后检查。
- 没填模型名时 `start()` 直接失败并说清去哪里填，不浪费一次请求。
- 测试：`tests/test_agent_loop.py` 5 个（两种协议的消息形状、未知工具、工具异常、步数上限与补 id）、`tests/test_agent_tools.py` 5 个、`tests/test_agent_builtin.py` 4 个（缺模型名、session 与结果回填、模型报错、取消）。
- 待实测：填一个真 Key，在 app 里用内置后端跑一次快速查找和一次深度检索，看进度文案与 session 是否落到筛选页。
- 还没做：按任务分模型、用测试集比较各模型的评分质量、「先给检索词再由用户确认」的确认点（后端 A 的提示词里已有这个规矩）。

## 2026-11-04：内置 Agent 的模型客户端

- 后端 B 的第一步：app 自己调模型接口，不依赖本机装没装 `claude`。新增 `src/litloop/agents/`，`client.py` 把两种协议收成一套调用。
- 两种协议：Anthropic Messages API（`POST {base}/v1/messages`，`x-api-key` + `anthropic-version: 2023-06-01`，`system` 单独一个字段，工具用 `input_schema`）与 OpenAI 兼容（`POST {base}/chat/completions`，`Authorization: Bearer`，`system` 塞进 messages，工具是 `{"type":"function","function":{...}}`，参数是 JSON 字符串）。返回统一成 `{"text", "tool_calls": [{"name","arguments"}], "stop", "usage"}`，参数解析失败按 `{}` 处理，不让坏输出把任务带崩。
- 配置：`builtin_agent_provider`（默认 `openai`，也覆盖 DeepSeek、通义、Kimi、GLM、OpenRouter、Ollama、vLLM）、`builtin_agent_base_url`（留空用官方地址，本地模型填 `http://127.0.0.1:11434/v1` 这类）、`builtin_agent_api_key`、`builtin_agent_model`。设置页新增「内置 Agent」一组，字段与上面四项对应。
- 测试按钮：`test_model()` 发一句「调用 ping，n 用 1」，带一个 `ping` 工具定义——**模型能发起工具调用才算可用**，只回文本的模型报「没有发起工具调用，不能用来跑任务」，并给出耗时。设置页那一组的检测就调它；没填模型名时显示「还没有填」，不算失败。
- 本机代理：`git`/`requests` 走 `network_proxy`，但 127.0.0.1、localhost、::1 三个主机名一律直连（本地 Ollama、vLLM 不该走代理）。
- 测试 `tests/test_agent_client.py` 8 个：默认值、Anthropic 请求与解析、OpenAI 请求与解析、坏 JSON 参数、缺模型名、HTTP 401 报错、只回文本判不可用、确实调了工具判可用。
- 待实测：真实 Key（DeepSeek 或 Claude）点一次「测试」。

## 2026-11-04：版面分析改成按需安装

- 背景：安装包从 113 MB 降到 99.59 MiB 的办法是把版面分析（`pymupdf-layout` + `onnxruntime` + `networkx`，约 65 MB）拆出去；拆掉后 PDF 转 Markdown 按纯文本顺序，表格和分栏会乱。现在把它做成第一次需要时按需装回来。
- 做法：新增 `src/litloop/optional.py`——`COMPONENTS` 记每个组件的包名、检测用的模块名、体积；`packages_dir()` 是 `<数据目录>/packages`（`LITLOOP_DATA_DIR` 跟着走）；`ensure_on_path()` 把它插到 `sys.path` 最前面（`__init__.py` 启动时调一次，包坏了也不影响启动）；`installed(key)` 用 `importlib.util.find_spec`；`uv_command()` 依次找 `LITLOOP_UV`、`sys.executable` 旁的 `uv.exe`（安装包里带的）、PATH；`install(key)` 用 `uv pip install --python <自身解释器> --target <packages>`，环境里加 `UV_LINK_MODE=copy`、按需加 `UV_INDEX_URL`，串行（`_INSTALL_LOCK`），返回 `{ok, log}`，log 是 uv 输出末尾 15 行。
- 为什么用 uv：要装进指定目录、不能污染自带解释器，uv 支持 `--target` 且比 pip 快；安装包里的 uv 直接跑在嵌入式 Python 上（实测 `uv 0.13.7` + `six` 6 毫秒装进临时目录）。
- 入口：设置 → 可选组件里多一行「版面分析」——已装显示「已安装：PDF 转 Markdown 会按版面整理表格和分栏」，未装显示「未安装…」并带「安装（约 65 MB）」按钮；`POST /api/components/{key}/install`，未知组件 404；镜像填 `package_index_url`（留空用 PyPI）。这个分组带字段后仍要自动检测，所以分组多了 `auto: true`（界面里 `group.fields.length === 0 || group.auto` 时自动跑检测）。
- 打包：`scripts/build_release.py` 新增 `install_uv()`（GitHub `uv-x86_64-pc-windows-msvc.zip` 取 `uv.exe` 放到运行时根目录，`--no-uv` 可跳过），并把下载抽成 `download(url, dest)`——urllib 遇到代理自签证书失败时改用 `curl -L`（curl 信任 Windows 证书库）。重新打包 **109.85 MiB**（多出 uv 约 10 MiB）。
- 测试：`tests/test_optional.py` 7 个（目录、`sys.path` 首位且幂等、目录不存在不插、未知组件、找不到 uv、uv 命令与镜像、失败日志）；`tests/test_app_server.py` 一个（接口透传 + 404）。
- 待实测：在真机（装好的 app）里点一次「安装」，看下载时间、失败提示；失败提示只有 uv 输出，没有百分比进度。

## 2026-11-04：第一个 Windows 安装包（113 MB）

- 新增 `scripts/build_release.py`（只用标准库）：下载官方 embeddable Python（版本钉在 `PYTHON_VERSION = "3.14.3"`）解压到 `build/runtime`，用当前 Python 把 `pyproject.toml` 里的必需依赖 `pip install --target build/runtime/Lib/site-packages`，把 `src/litloop` 复制进同一个目录，重写 `python314._pth`（`python314.zip`、`.`、`Lib\site-packages`、`import site`），最后跑一遍 `import litloop, pymupdf, fastapi, mcp` 自检。`--clean` 重来一遍，`--bundle` 顺带打包。
- 运行时 **356 MB**（`pymupdf-layout` 被 `pymupdf4llm` 拉进来，占了 onnxruntime + networkx 那 67 MB）。
- Tauri 配置：`bundle.targets` 从 `"all"` 收窄为 `["nsis"]`（只做计划里的 NSIS），`bundle.resources` 把 `../../build/runtime/` 映射成安装目录里的 `python/`（与 `lib.rs` 的 `resolve_python()` 第 ② 条一致），并加 `windows.nsis.installMode: "both"`。
- 构建：`npm run tauri build`，Rust release 编译 3 分 05 秒，NSIS 自动下载 3.13 与 tauri-utils 后出包——`app/src-tauri/target/release/bundle/nsis/LitLoop_0.1.0_x64-setup.exe`，**113.38 MiB**。
- 验证（不装系统）：`target/release/python/python.exe` 报 litloop 1.18.0 / Python 3.14.3；用它跑 `-m litloop.desktop.server --token t0k --port 8799`，`X-LitLoop-Token: t0k` 请求 `/api/health` 返回 `{"version":"1.18.0","schema":1}`、`/api/settings` 正常读出现有配置。
- 还没做：版面分析（67 MB）从包里拆出去改成首次按需下载；图标、名称、开始菜单这些安装器细节；更新插件与发版脚本；卸载时问是否保留 `~/.litloop`；干净 Windows 验收；`build/runtime` 是生成物（`.gitignore` 已忽略 `build/`）。

## 2026-11-04：桌面壳先找程序目录里的 Python

- 发布计划里有一条「`lib.rs` 改为启动程序目录里的 Python（开发时仍可用 `LITLOOP_PYTHON`）」。
- 做法：`app/src-tauri/src/lib.rs` 新增 `resolve_python()`，顺序是 ①`LITLOOP_PYTHON`（开发时指向项目环境）②可执行文件旁边的 `python/python.exe` ③`resources/python/python.exe`（Tauri 打包资源的位置）④PATH 上的 `python`。找不到时仍按原来的方式启动并报错。
- 验收：`cargo check` 通过（2.26 秒）。还没打包，所以 ②③ 两条路径要等安装包里真的放了运行时才能实测。

## 2026-11-04：发布摸底（2）官方嵌入式 Python 跑通

- 用官方 embeddable 发行包 `python-3.14.3-embed-amd64.zip`（12.0 MB，解压 22 MB），把 `python314._pth` 追加两行路径（`../env`、仓库的 `src`）并打开 `import site`，然后直接：
  - `py/python.exe -c "import litloop, pymupdf"` → litloop 1.18.0、pymupdf 2.1，全部从程序目录里的那份依赖加载；
  - `py/python.exe -m litloop.desktop.server --token t0k --port 8791` → `/api/health` 带令牌返回 `{"version":"1.18.0","schema":1}`，不带令牌 401。
- 合计装机体积：嵌入式 Python 22 MB + 核心依赖 336 MB ≈ **358 MB**（未压缩、未打包；压缩后和 NSIS 安装包还没量）。
- Defender：这台机器 Defender 的实时保护与防病毒都是关的（SecurityCenter 里生效的是 Kaspersky），所以「Defender 扫一遍」**没法在本机验**，要换一台 Defender 开着的机器；不用 PyInstaller 本来就是为了降低误报风险。
- 还没做：NSIS 打包、压缩后大小、更新清单与 `passive` 更新、干净机器验收；`_pth` 里现在写的是开发机路径，到时候要改成程序目录里代码的实际位置。

## 2026-11-04：发布摸底（1）核心依赖 336 MB，版面分析占 67 MB

- 方法：在 `D:/litloop-probe/env` 用 `pip install --target` 只装 `pyproject.toml` 的必需依赖（不含任何可选 extras），再用 `python -S` + `PYTHONPATH` 把系统 site-packages 挡掉，确认这套东西能自己跑起来、不依赖开发环境。
- 体积：**336 MB**。大头 `pymupdf` 105、`onnxruntime` 48、`numpy` 56（35 + 21 的 `numpy.libs`）、`networkx` 19、`cryptography` 12、`pygments` 11、`Cryptodome` 9.4、`pywin32` 约 10。
- 关键发现：`pymupdf4llm` 2.1 把 `pymupdf-layout` 列为依赖并自动装上，`to_markdown` 默认走版面分析路径（需要 onnxruntime），所以“核心依赖”里必然带着这 67 MB，除非换 pymupdf4llm 版本或把它拆成按需组件。
- 拆掉后的对照：去掉 `onnxruntime` + `networkx`（保留 numpy，`pymupdf4llm` 本身要用）后 **271 MB**。同一篇 PDF（2021 年 IJPAMT 论文）转 Markdown：带版面 **71,542 字符 / 24.5 秒**；纯文本路径 **78,213 字符 / 2.7 秒**（快 9 倍）。纯文本路径要先 `pymupdf4llm.use_layout(False)`，否则直接抛 `ModuleNotFoundError: onnxruntime`。
- 代码：`download/markdown.py` 的 `_to_markdown` 现在捕获 `onnxruntime` / `networkx` 缺失，自动切纯文本并在 `markdown_warnings` 里说明「版面分析组件没有安装，按纯文本顺序转换」；其它模块缺失照旧抛出（测试 2 个）。
- 对发布的意义：核心安装包按 336 MB 估，压缩后与 Defender 误报还要实测；版面分析可以做成第一次需要时下载的按需组件，省 67 MB，代价是表格和分栏不规整、但对摘要级阅读影响不大。
- 还没做：用官方 embeddable Python 跑这套依赖并启动 `litloop.desktop.server`；量安装包压缩后大小；Defender 扫描；干净机器验收。

## 2026-11-04：深度检索一轮跑完发通知

- 背景：CHARTER 的筛选页要求「深度链接与这一轮跑完的通知」。下载的系统通知 2026-10-23 做了，检索这边一直没有：Agent 在后台跑完一轮、新一批出来了，用户要自己切回筛选页才看得到。
- 做法：
  - `store.latest_round_notice()`：在 `~/.litloop/screening/` 里挑 `updated` 最新的 `<会话>.progress.json`，连同该会话 summary 里的问题、批次数一起返回（summary 缺了也不报错）。深度检索写进度本来就是给 app 看的（`store.Progress`），这里是同一份文件。
  - `GET /api/screening/notice` 暴露它，和 `/api/downloads/notice` 并列。
  - `app/src/hooks/use-system-notices.ts` 每 3 秒轮询一次：**先看到 running、再看到 idle/failed** 才发一次通知（app 刚打开时已经结束的轮次不补发），失败发「这一轮失败了」。和下载通知一样，用 app 自己的名字和图标。
- 为什么放 app 侧轮询：Agent（MCP）和 app 是两个进程，共用状态只有磁盘上的 progress 文件；Tauri 通知只能在 app 进程里发，app 没开就不发（和下载一致）。
- 测试 `tests/test_app_server.py` 3 个：没有进度时为 null、取最新一轮并带上问题与批次数、summary 缺失也能返回；前端 `npm run build` 与 `npm run lint:copy` 通过。
- 待实测：app 开着放在别的页面，让 Agent 跑完一轮，看是否弹、同一轮是否只弹一次。

## 2026-11-03：停止规则重放（第 2 个材料测试集：PDC 气凝胶）

- 命令：`python -u scripts/eval_deep_search.py pdc_aerogel_review --max 180 --past-stop`（`--past-stop` 表示规则建议停之后继续读）。会话 `20261103-232847-…`，花 556 OpenAlex 积分、376 秒，候选池 1897 篇。
- 曲线：读到 30 / 60 / 90 / 120 / 150 / 180 篇，找到 10 / 17 / 22 / 25 / 25 / 25 篇（共 26 篇目标）。2026-10-15 那次是 90 篇 18、120 篇 24，这次补摘要修正后更快。
- 现行规则在 **150 篇**建议停（本批 30 篇只有 1 篇高，不到此前最好一批 37% 的 1/6）；再多读一批（180 篇）**没有新的目标**，仍是 25/26。
- 漏的 1 篇 `10.1016/j.micromeso.2010.12.033` 在池里排第 178 名，读 180 篇够不着。
- 结论（与 SiC/Al 一致）：“连续 2 批才停”在这两个材料集上都是**多读 30 篇、多找到 0 篇**；SYNERGY 综述上的收益（平均多 6 个百分点）在材料课题上没有复现。等稀土测试集跑完一起定。

## 2026-11-03：arXiv 编号与 DOI 对不上时也能更新任务

- 现象：粘贴 arXiv 编号下载时，任务项存的是 `10.48550/arxiv.<编号>`，而引擎回报进度用的是一路传下来的裸编号，`doi in wanted` 对不上——列表里的状态、阶段、来源都不更新，任务结束时也匹配不到结果。
- 做法：用已有的 `same_paper()`（arXiv 编号 ↔ arXiv DOI 视为同一篇）建别名表 `_alias_map(dois)`，进度回调先查表再更新；结束汇总把结果也按别名建索引（`dict.setdefault`，同一篇只取第一条）。
- 测试 `tests/test_download_jobs.py`：别名表本身，以及「引擎用裸编号汇报、任务项存 DOI」时任务项变成 done 且带来源。
- 待实测：在 app 里粘贴一条 arXiv 编号走完整流程。

## 2026-11-03：Sci-Hub 慢速镜像多等一会儿

- 现象：备份镜像竞速给 45 秒收结果，窗口到点时镜像其实已经找到 PDF、还在流式写盘（`sci.bban.top` 实测只有几百 KB/s），结果按失败算，之后又整篇重下一次。
- 做法：窗口结束后，只对**已经在写 `.part` 文件**的车道再等一段时间——总上限 `scihub_slow_pdf_seconds`（默认 90 秒），连续 `scihub_slow_pdf_idle_seconds`（默认 30 秒）没有新字节就放弃。拿到就按赢家处理：改名到正式路径、清掉其它车道副本、记成功。
- 为什么看 `.part` 增长：两条下载路径（`try_scihub_domain` 的 HTTP 直下、`download_pdf.download_pdf`）都先写 `<目标>.part` 再改名，所以「有没有在长」是现成的进度信号；还没开始写的车道不值得等，直接按原来的失败处理。
- 测试 `tests/test_scihub_pool.py::SlowPdfTests` 4 个（还在写的会被等到、没开始的立刻放弃、停滞的被丢掉、开关设 0 时不等待）。
- 待实测：真实下载里遇到慢镜像时看是否多等并成功，以及一篇的最坏耗时。

## 2026-11-03：车道里晚到落盘的文件按成功收下

- 现象（用户实测，`ceramint.2024.08.002`）：浏览器车道在竞速窗口关掉之后才写完 PDF，`download()` 已经返回失败，文件躺在保存目录里没人认；冷却重试又把这篇下了一遍。
- 做法：`download/pipeline._adopt_late_files` 在车道全部跑完后扫一遍输出目录——对每条失败记录，找 `"<safe_filename(doi)>*.pdf"` 的文件，要求是能打开的 PDF（`is_pdf_file`）、不是预览页（`is_suspicious_pdf`）、论文核对不是 `wrong`（`paper_check`），就把它改成成功，`source` 记为 `late file`，并尝试按正常规则改名。放在 `_transient_retry` 之前和之后各跑一次：前者让冷却重试不必再下一遍，后者收下等待期间才落盘的文件。
- 为什么放在车道层：`download()` 内部已经有「最后的文件扫描」，但那只覆盖它返回之前写完的文件；这里要处理的是它返回之后才出现的。
- 测试 `tests/test_late_files.py`（5 个，含 `run_lanes` 集成：采纳后冷却重试看到的失败列表是空的）。
- 待实测：真实批量里再遇到超时后落盘的，看日志「N 篇的 PDF 在超时之后才落盘」和同一篇有没有被重下。

## 2026-11-03：停止规则重放（第 3 个材料测试集：稀土药物载体）

- 命令：`python -u scripts/eval_deep_search.py rare_earth_drug_carriers --max 180 --past-stop`。会话 `20261103-233648-…`，花 458 OpenAlex 积分、444 秒，候选池 3438 篇。
- 曲线：读到 30 / 60 / 90 / 120 / 150 / 180 篇，找到 1 / 1 / 1 / 2 / 2 / 2 篇（共 9 篇目标）。现行规则在 **120 篇**建议停，之后多读 60 篇**没有新目标**。
- 漏的 7 篇里，2 篇根本不在候选池（`10.2147/ijn.s434873`、`10.1016/j.inoche.2026.117182`），5 篇在池但排在 182–2651 名——这是建池和排序的问题，不是停止规则的问题。
- 三个材料测试集汇总：SiC/Al 多读 30 篇 +0，PDC 多读 30 篇 +0，稀土多读 60 篇 +0。“连续 2 批才停”在材料课题上一律没有收益，SYNERGY 综述上的收益（平均多 6 个百分点）没有复现；建议保持现行规则，是否改由用户定。

## 2026-11-03：离线回放分批策略（按检索词配额出批不采纳）

- 一次深度检索会把整个候选池存进 `~/.litloop/screening/<session>.pool.json`（每篇的 refs、摘要、`via` 标签、终局 rank）。新增 `scripts/replay_batching.py`：在这份池子上重跑线上同一套排序（`search.deep` 的 `_score` / `_rerank` / `_ranked`，每批之后按新评分重排，评为「高」的加进种子），比较不同的出批方式，**不花 OpenAlex 积分**。
- 两种策略：`rank`（现行：按 rank 从高到低）和 `query`（按 `via` 里的 `query: <检索词>` 分组，每组轮流取一篇、组内按 rank），用来检验「类别多、互引少」的课题是不是被最热门的子方向占满了批次。
- PDC 池（1897 篇；judgments 里 37 篇高相关，测试集目标 26 篇）：`rank` 30:11 60:19 90:27 120:30 150:33 180:35，`query` 30:7 60:14 90:20 120:24 150:27 180:29。轮转在每一个读数上都不如现行策略，**不采纳**按类别配额出批。
- 稀土池（3438 篇；22 篇高相关，20 篇在池）：`rank` 30:3 60:7 90:11 120:15 150:18 180:19，`query` 30:3 60:4 90:5 120:7 150:9 180:10。这个课题分支之间很少互引、最该受益于“每支都分到名额”，结果同样差一截——按类别配额到此彻底排除。
- 回放用的是「跑完时的池子」，早批能看到当时还没找到的文章，所以曲线比实跑偏乐观（PDC 实跑 30 篇找到 10 篇，回放 11 篇）。这个工具只用于在同一池子上比较策略，不用于对外报数。
- 踩坑：一开始把 `seeds`（跑完后含所有评为「高」的文献）全排除，等于把目标都藏了起来，PDC 只找到 1–2 篇；改成只排除 `orig_seeds`（用户最初给的种子）才对。
- 测试 `tests/test_replay_batching.py`（4 个）。

## 2026-11-03：Sci-Hub 落败镜像自己删副本

- 现象：用户文件夹里留下 `10.1007_s00170-021-06685-4_Sci-Hub_scihub_sci-hub_al.pdf`、`10.1021_jacs.0c12965_Sci-Hub_scihub_sci-hub_mksa_top.pdf`。Sci-Hub 内部对备份镜像做竞速，每个镜像写自己的 `<doi>_Sci-Hub_scihub_<镜像>.pdf`；竞速一有赢家就把赢的文件改名到下载路径，其余文件在那一刻删掉——但输的车道往往还在后台传，文件是清理之后才写完的，于是留在文件夹里。
- 做法：`sources/scihub.py` 新增 `_lane_that_cleans_up(fn, ..., race_over)` 包住每条镜像车道；`_try_scihub_impl` 在竞速结束（赢家已改名、或超时、或全部失败）时置 `race_over`，之后才结束的车道在自己的 `finally` 里删掉自己的副本。赢家的文件已改名，`src_output.exists()` 为假，不会误删；竞速进行中文件照旧留着给收集循环读。
- 测试 `tests/test_scihub_pool.py::LateLaneCleanupTests`（3 个）：竞速结束后的车道不留文件、竞速中保留、赢家改名后不报错。
- 已有的两个旧文件没动：TODO 里写着「删不删由用户定」，仅防止再产生。

## 2026-11-03：预印本另存，正式版优先

- 现象：`10.1038/s41598-024-67653-y` 下到的是 Research Square 的 21 页预印本（首页 `Page 1/21`、`Posted Date:`、`DOI: 10.21203/rs.3.rs-3810170/v1`），不是 Scientific Reports 的正式版。两个版本标题相同，2026-10-28 加的标题核对认作同一篇，拦不住。
- 做法：
  - `download/pdf.py` 新增 `preprint_mark(path, doi)`：读第 1 页文本。**首页印着目标 DOI 就是正式版**，直接放行；否则在首页前 1500 字符里找预印本平台的印记——DOI 前缀（10.21203 Research Square、10.48550 arXiv、10.1101 bioRxiv、10.26434 ChemRxiv、10.2139 SSRN、10.36227 TechRxiv、10.31219 OSF、10.20944 Preprints.org、10.22541 Authorea）、平台名、以及 `Posted Date:` / `Additional Declarations:` / “has not been peer reviewed” 这类预印本页眉。返回平台名或 `preprint`；看不出则返回空。
  - `sources/__init__.py`：`_try_source_inner` 成功时打上 `result["preprint"]`；竞速里**带预印本的结果不结束竞速**，只存进兜底槽，等其他通道的正式版；全部通道都没结果时才用兜底槽，并把文件挪到目标路径。这样「先到的是预印本」不会再让正式版的机会被取消。
  - `_auto_rename` 在文件名后缀前加 `_preprint`，与「整本书」标记同一位置。
- 为什么不用「首页没有 DOI 就算预印本」：老论文和扫描件的首页常常没有 DOI（2026-10-28 那 61 篇里就有），会被误标；预印本平台自己的印记更可靠。
- 测试 `tests/test_preprint_pdf.py`（8 个）：Research Square 首页、正式版首页提到 arXiv 不误判、arXiv 侧栏、扫描页；竞速两条（预印本先到但正式版后到 → 取正式版；只有预印本 → 取预印本并挪到 `out.pdf`）；下载一条（整个 `download()` 返回预印本、名字带 `_preprint`）；改名一条。
- 还没做的：真实重下一次这篇，确认出版商通道拿回 12 页正式版（TODO「下载」）。

## 2026-10-28：子进程输出解码失败不再崩溃

- 现象：出版商官网（Elsevier）打开持久浏览器时报 `'NoneType' object has no attribute 'lower'`，退回临时浏览器。
- 原因：`browser/chrome_copy.py` 用 `tasklist` 查浏览器副本是否在运行，输出是 GBK；在 UTF-8 模式（`PYTHONUTF8=1`）下解码失败，`stdout` 变成 `None`，再调用 `.lower()` 就崩了。`browser/backend.py` 读系统浏览器版本的 PowerShell 调用也有同样的写法。
- 修复：两处都加 `errors="replace"`，并在没有输出时当作空字符串。测试 `tests/test_subprocess_decode.py`：去掉修复会失败。

## 2026-10-28：下载后核对是不是这篇论文

- **发现**：整理工作目录时查 `~/.litloop/papers` 的 61 篇 PDF（只读）：57 篇前 3 页印着自己的 DOI；没印的 4 篇里，`Icin2021_Dye_Removal_…_10.1016_j.ceramint.2021.06.118.pdf` 实际是 JSTOR 上的葡萄牙语文学评论（Cacciari《Nomes de lugar: confim》），10-17 由“迟到捕获”收下。
- **原因**（重下一次、留完整日志查清）：Sci-Hub 自己把这个 DOI 对到了这份文件（sci-hub.st 和 .ru 给出同一个存储地址），而 LitLoop 新下载的文件从不核对内容：唯一的 DOI 检查只在按 DOI 索引复用文件时跑；迟到捕获只看“文件名以这个 DOI 开头、大于 5000 字节”。之前推测“学校通道转到了 JSTOR”是错的，没有日志支撑。
- **用户的顾虑**：会不会拖慢下载。实测 61 篇：读前 3 页查 DOI 中位 25 毫秒、最慢 70 毫秒；没印 DOI 的少数要向 Crossref 查标题，0.5–2 秒。
- **做法**：`download/pdf.paper_check`：DOI 印在前 3 页 → 是；没印 → 标题里六成实词（`terms/text` 的停用词之外、4 个字母以上）在前 3 页 → 是；都不是而标题可比 → 错论文；不是 DOI（arXiv）、没有文字层、查不到标题 → 无法判断，放行。原先复用时的 DOI 检查（`sources._pdf_mentions_doi`）改为调用同一处的 `doi_printed`。错论文当作这个来源失败，竞速接着等别的来源（和已有的“只有封面”拒收一样）。核对放在五处：每个来源下载完（`_try_source`）、出错后补救、超时后的文件扫描、迟到捕获，以及下载结果缓存的复用（端到端重试时发现这条也没核对，缓存把错文件原样复制了出来）。每次核对在 `[timing]` 里记一行。
- **验证**：61 篇 + 那份预印本跑一遍：59 篇“是”（1996 年的扫描件和 CRC 的书靠标题认出），2 篇 arXiv“无法判断”，只有 JSTOR 那篇“错”。端到端重下这篇：缓存里的错文件 2.5 秒判错、不用；Sci-Hub 21 毫秒判错、拒收；出版商官网（学校网络）拿到真论文，核对 121 毫秒判“是”。回归测试 `tests/test_paper_check.py`，拿掉核对时“竞速拿到错论文”那条会失败；`conftest` 屏蔽查标题的网络请求。
- **顺带查清**：之前重下时出版商官网那条报 `'NoneType' object has no attribute 'lower'`，是我运行脚本时设了 `PYTHONUTF8=1`、子进程的 GBK 输出解码失败引起的；不设时正常。代码遇到这个空值就崩，记进 TODO。
- **还没做**（TODO）：预印本另存并继续找正式版；竞速里落败的 Sci-Hub 镜像留下的多余文件（`…_Sci-Hub_scihub_sci-hub_ru.pdf` 这类，用户文件夹里有 2 个）。

## 2026-10-28：停止规则重放（第 1 个材料测试集：SiC/Al）

- 用户要求在自己的 3 个材料测试集上重放再定“连续 2 批才停”；每天跑一个（OpenAlex 每天 10,000 积分）。
- SiC/Al（19 篇目标），读到 240 篇：30 篇找到 8、60→12、90→13、120→16、150→17、**180→19**（现行规则在这里建议停）、210→19（“连续 2 批”在这里停）、240→19。这一集上现行规则已经找全，多读的 30 篇没有收获。花 1974 积分、18 分钟；最后几批每批 15–23 篇没有存档评分，按“低”计，不影响找到的目标数。检索会话 `20261028-180123-无压浸渗法制备-sic-al-复合材料…` 留在筛选历史里。
- 一集说明不了问题，接着跑 PDC 气凝胶、稀土。

## 2026-10-28：灰色来源保留、默认关闭；修好两处绕过开关的写法

- **用户的决定**：Sci-Hub、LibGen、Tor 和自动化 WebVPN 登录不拆成单独的插件，功能保留，默认关闭（回答 2026-10-23 外部审查第 9 条）。
- **现状**（2026-10-28 核对）：仓库公开；这些功能继承自原项目 scansci-pdf。`config.DEFAULT_CONFIG` 里 `scihub_enabled` 为 False，Sci-Hub、SciBban、LibGen 都由它控制，首次引导要用户明确选择，README 写明默认关闭。WebVPN 自动登录走学校授权的通道、登录由用户本人完成，和前三项不同。
- **查出两处绕过“默认关闭”的写法，已修**：
  - `sources/__init__.py` 里决定用不用灰色来源时写的是 `config.get("scihub_enabled", True)`，配置字典里没有这个键就当开启，旁边还留着原项目“灰色来源默认开启”的注释。正常启动时配置会和默认值合并，键一定在，所以平时没出事；但任何传入不完整配置的调用都会悄悄打开 Sci-Hub、LibGen。另两处（第二阶段学校通道、`cli/web.py` 的显示）也是同样写法。全部改成缺省为关。
  - `litloop batch` 命令：`download_strategy` 设成 Sci-Hub 优先一类时，即使 `scihub_enabled` 为关，也会换用包含 Sci-Hub 的竞速引擎。其他路径（`download.pipeline.grey_allowed`）都把“关”当否决，这条没有。改为两者都满足才换；命令上明写 `--scihub` 仍算用户当次的明确选择。
- **回归测试** `tests/test_grey_default_off.py`：不带这个键的配置里没有任何灰色来源；`batch` 在“策略偏向 Sci-Hub、开关为关”时不开 Sci-Hub、开关为开时才开。两条都核对过：把修复改回去时测试失败（第一版 `batch` 测试用的 DOI 被列表解析器拒掉，命令没走到那一步，改用真实 DOI 后才真正覆盖到）。

## 2026-10-26：Windows 上读共享文件偶尔失败

- **发现**：07fa70a 的 CI 在 10 个任务里只挂了 Windows + Python 3.11 一个：`test_agent_runner.py::test_a_run_reports_the_session_it_saved` 读运行状态文件时 `PermissionError`。同一份源码在上一次 CI（15c08b2）里是过的，那次提交也没改源码，所以不是模块整理弄坏的。
- **原因**：`store` 写文件是先写临时文件再整份替换；写的一方遇到“读者正开着文件”会重试（`_replace`），读的一方没有。Windows 上读者恰好在替换那一瞬间打开文件会被拒。本机复现：一个线程循环重写、一个线程连读 20000 次，23 次 `PermissionError`。app 轮询进度文件、Agent 同时写，正是这个情形，不只是测试的问题。
- **修复**：`read_json` 遇到 `PermissionError` 隔 0.02 秒重试，最多 100 次（约 2 秒），和写的一方对称；一直打不开仍报错。改后同样的复现脚本 40000 次读 0 失败。回归测试 `test_store.py::test_a_read_during_a_replace_tries_again` 模拟两次被拒后读到，以及一直被拒时报错；换回旧写法时它失败。

## 2026-10-26：技能文件整理

- **起因**：用户觉得工作目录杂乱。根目录有 `skill/`、`skills/`、`skills-src/`、`zcode-plugin/` 四个和技能有关的目录；`.claude/skills/litloop.md` 提交在仓库里，但不是由 `skills-src/` 生成的，10-11 之后没更新，里面的 37 个工具名大多已在工具精简里删掉，描述还写着“机构登录绕过付费墙”。
- **查到的事实**（Claude Code 文档，github.com/anthropics/claude-code 的 plugin-structure 和 skill-development，2026-10-26 核对）：Claude Code 只把“目录下的 `SKILL.md`”当技能，`.claude/skills/litloop.md` 这样单放的文件不会被加载，是死文件。Claude Code 和 Codex 用户实际拿到的是 `scripts/deploy.py` 整个复制到 `~/.claude/skills/`、`~/.codex/skills/` 的 `skills/litloop/`，那份是生成的、最新的。`docs/AGENT.md` 和 `zcode-plugin/README.md` 写的“Claude Code 用 `.claude/skills/`”不对。
- **做法**（用户同意整理；原打算把死文件也改成生成的，查清后改为删掉，少维护一份）：
  - 删掉 `.claude/skills/litloop.md`；两处文档改为写 `deploy.py` 装到 `~/.claude/skills/`。
  - 完整参考 `skill/SKILL.md` 挪到 `skills/litloop/reference.md`，和简版放在同一个技能目录（技能的通行写法：一份 SKILL.md 加参考文件）；简版里的链接从 `../../skill/SKILL.md` 改成同目录的 `reference.md`，`deploy.py` 装出去的技能不再依赖仓库路径。根目录少了和 `skills/` 只差一个字母的 `skill/`。
  - `build_skills.py`、一致性检查、AGENTS.md 跟着改路径。

## 2026-10-26：作为标准 Windows 程序分发

- **用户的要求**：安装包要分发给其他用户，做成标准的 Windows 程序。
- **现状**：Tauri 的打包已开启（`bundle.active`），但 `app/src-tauri/src/lib.rs` 用 `LITLOOP_PYTHON` 或 PATH 上的 `python` 启动后台，别人的电脑上没有装 LitLoop 的 Python 就起不来；更新插件、PyInstaller 打包都还没做。
- **用户的决定**：
  - **安装范围**：用户要两种都提供。查 Tauri 文档（tauri.app/reference/config，NSISInstallerMode，2026-10-26 核对）：`both` 模式“即使用户只装给自己也要管理员权限”。给用户的两个做法是：A. 发两个安装包（NSIS 只装给自己、免管理员，MSI 装给所有人）；B. 一个安装包用 `both`，安装和更新都提权。用户选 B：提权是行业通用做法。
  - **代码签名**：先不签，README 写明 SmartScreen 提示时怎么继续。
  - **分发**：GitHub Releases，自动更新也读那里。
  - **浏览器副本**：第一次需要时自动下载，不打进安装包。
- **自动更新的模式**：Tauri 更新插件在 Windows 上有 `passive`（进度小窗，默认）、`basicUi`、`quiet`；`quiet` 不能自己请求管理员权限，只适合只装给当前用户的安装，所以用 `passive`（tauri.app/plugin/updater，2026-10-26 核对）。
- **后台怎么带（用户确定：嵌入式 Python + 按需组件，不用 PyInstaller）**：
  - 原定（2026-10-16 CHARTER「形态」）用 PyInstaller 把后台打成 exe。用户问安装包太大有没有更好的做法。
  - 量了 LitLoop 环境（2026-10-26，解压后的磁盘占用，共约 590 MB）：playwright 109 MB 和 patchright 108 MB 各带一份 Node 驱动，playwright 是可选组件 CloakBrowser 拉进来的；onnxruntime 45 MB、numpy 约 56 MB、networkx 18 MB 是 `pymupdf-layout`（PDF 版面分析，不在依赖清单里）拉进来的；pymupdf 105 MB 是必需的。大头能拆成按需组件。
  - 查了别的软件：Blender、Sublime Text、Krita 等在程序目录里带一份 Python（已知情况，未逐一核对）；Anki 25.07 起、ComfyUI Desktop 第一次启动时用 uv 装 Python 和依赖，Anki 论坛上首次启动出错、体验差的报告不少；没签名的 PyInstaller exe 被 Defender 误报是常见问题（打包方式像恶意软件加壳、启动时解压、没有签名信誉；见 github.com/markuskiller/vba-edit/issues/24、learn.microsoft.com 上的问答）。
  - 定为：安装包带 Python 官方的嵌入式发行包和核心依赖，不经过 PyInstaller，避开它的误报问题（我们先不签名，这点更要紧）；可选组件第一次需要时用 uv 下载，失败只影响这一项，主程序照常打开；不采用“安装包什么都不带、首次全部在线装”，国内访问 PyPI、GitHub 不稳定。
  - 安装包实际多大、Defender 会不会报、去掉 `pymupdf-layout` 后 PDF 转 Markdown 差多少，都要摸底时实测，现在不给数字。
- **顺序**：等模块整理（TODO「代码整理」）做完再做。后台以普通文件放在程序目录里，按文件位置找数据的写法要可靠，整理时正在统一这些路径。
- 设计写进 CHARTER「可视化 app → 发布」，验收标准：干净的 Windows 上两种安装方式各装一次、走一遍检索到 Zotero、从旧版本自动更新一次。

## 2026-10-26：第二轮重测发现的问题（细节从 TODO 移来）

2026-10-26 整理 TODO 时，把「接下来」第 4 条下的逐项细节原样移到这里；TODO 只留待实测的一句。原条目：重测发现的其他问题（2026-10-19 晚第二轮 20 篇；日志见「新文献重测（第二轮，20 篇，保存位置临时改到空文件夹）」）。下面标了“已改”的几条在 f768355（跳过时浏览器已关立即返回、SAGE 不再直连、选机构输入框短超时）。

同时从 TODO 去掉的、已经做完的两条，此前没有单独记录，补在这里：
- 下载页“Agent 或命令行正在下载”加已用时间（2026-10-20）：按进度文件的 `started_at` 算，显示「3/6 · 用时 1 分 20 秒」；时长格式统一到 `app/src/lib/utils.ts` 的 `duration`，补上「1 小时 5 分」。
- 保存位置已改回默认的 `~/.litloop/papers`（2026-10-19 重测时临时改成 `test-downloads`；2026-10-26 核对配置文件里已没有 `output_dir`）。

- [x] **选机构仍要 30 秒**（2026-10-19 已改：`fill` 先等 5 秒，不行就强制填写，再不行换下一个输入框，每步写日志；待实测）：上次的修法没打中要害——不是每个选择器白等 8 秒，是 Playwright 的 `fill()` 自己先等元素可交互，默认最长 30 秒，不受后面那层轮询控制。日志只打印一行（唯一匹配到的输入框）却耗了 30.5 秒，证实了这点。改法：`si.fill(idp_en, timeout=...)` 给短超时，失败就跳下一个选择器。
- [x] **跳过要等 101 秒**（2026-10-19 已改，根因比原先判断的更深：等待页面的几个函数把“浏览器已不在”的错误吞掉、照样等满时限，三步各约 35 秒。`browser_pdf.browser_gone` 认出这类错误立即返回；登录等待、`wait_url_stable`、补充材料里的 `wait_for_timeout` 换成 `time.sleep`，截获 PDF 那处要靠它接收事件，保留；待实测）：`sources/instsci.py` 的 WebVPN 登录等待循环还在用 `page.wait_for_timeout(3000)`——10-18 修第三篇卡死问题时，这个写法只换了 `browser_pdf.py` 里的，这一处漏了。浏览器被杀掉后要等下一次轮询才发现。改成 `time.sleep`。
- Springer 书章：登录前后“页面在卖这篇就别等”已生效（验证过两次都是立刻判断），250 秒里刨去你登录的 98 秒和选机构的 30 秒，花在别处的时间不多，和上面两条一起改完再测。
- 慢的几家逐段拆开（2026-10-19）：
  - [x] SAGE 102 秒（2026-10-19 已改：SAGE 加进直连必失败名单 `_HTTP_DIRECT_BLOCKED`；任何网站直连超时一次，30 分钟内不再直连（自定值）；直连失败写日志、带耗时）：52 秒花在两次直连下 PDF（`journals.sagepub.com`，20.8 + 31.6 秒都挂到超时，且不写日志）。12 家出版商的下载方法开头都有这一步（`_direct_pdf_urls` + `_try_http_download`，单次读超时 20 秒），有 Cloudflare 的网站几乎不可能成功。改：短超时（约 8 秒）、失败写日志、同一网站超时一次本任务内不再试。
  - IOP 157 秒：被带到反爬验证页（`validate.perfdrive.com`）48 秒 + 等用户点验证 97 秒。
  - T&F 91 秒、ACS 84 秒：Cloudflare 验证自己通过（用户没点）但分别花了 57、42 秒，正常只要几秒；共用浏览器留不住 `cf_clearance`，每篇都重验。ACS 另有 7 秒在等浏览器名额（上一篇 Nature 的备用来源还没收尾）。
  - Wiley 186 秒：第一轮共用浏览器打不开文章页 43 秒（用户看到的“无法访问”就是它；curl 直连 1 秒、专用窗口 5 秒都能到）+ 用户点验证约 2 分钟。
  - 结论：多数浪费出在第一轮共用浏览器（判断过早、打不开、验证慢且每篇重验），随第 2 条一起解决；改完连续下几篇同一出版商，确认专用窗口能留住验证记录。
- 跳过 SSRN 前，整条路是：第一轮共用浏览器打不开 `doi.org` 和 `ssrn.com`（各重试一次，200 秒）→ 学校通道 → WebVPN 登录过期弹登录（50 秒）→ WebVPN 下载卡住。换了保存位置后，下载缓存把旧位置的文件当成“已完成”（新位置里没有文件；2026-10-20 已改：缓存里的文件不在当前保存位置时复制过来，不重新下载）；粘贴 DOI 时“已下载过”的提示把“下载记录里有”和“文件还在”混在一起（2026-10-20 已改：提示只算保存位置里还有文件的，写「已在保存位置中，不会重复下载」）；Elsevier 第一轮页面 7 秒就“安静”、权限还没查完就判成需要订阅（随第 2 条解决）。

## 2026-10-25：术语表

- **用户的决定**：
  - 不设作用范围，全局生效。用户先选了“按语境词”，后来觉得录入时还要想语境词不方便；又担心同一学科里也有同缩写不同义的情况。
  - 查了别人的做法之后，改为现在的方案：
    - PubMed 的自动词条映射靠受控词表，并在 Search Details 里写明展开了什么；
    - 系统综述的检索把同义词和缩写在概念块里用 OR 连起来，块与块之间用 AND，歧义靠其他概念消解；
    - Schwartz–Hearst 算法从摘要里抽“全称 (缩写)”，准确率约 96%、召回约 82%，不需要训练；
    - Allie、PETER 用它从全部 MEDLINE 摘要建缩写词典；
    - PLOD（LREC 2022）是给神经网络模型用的训练集，用不上。
- **不自己实现算法**，用现成的 `abbreviations` 包（MIT，只依赖 `regex`，2019 年后没再更新，但算法没变）。和 ChemDataExtractor2 的缩写模块在 600 篇材料摘要上对比（它的化学分词器装不上，用简单分词代替）：
  - `abbreviations` 找到 663 对，ChemDataExtractor2 基础版 595 对、化学版 602 对，两边一致的 508 对。
  - 只有 `abbreviations` 找到的 155 对几乎都对，约 5 条错，其中最多的是两字母缩写：RL、TC、EM、MD、AM、YS。ChemDataExtractor2 的化学版把缩写最短长度设成 3，认不出这些。
  - 只有 ChemDataExtractor2 找到的约 90 对里，约 25 条全称截错了。
  - ChemDataExtractor2 留给以后的全文分析（见 TODO「分析归纳」）。
- **做法**（`glossary.py`，文件格式见 APP_DATA）：
  - **检索词**：含术语的检索词另搜一遍换成其他写法的版本，每条最多 3 个。检索式里只剩这个缩写、没有别的概念词时不展开，记为 `alone`。计算“完全匹配几条检索词”时，匹配了换写版本也算匹配了原检索词。
  - **核心词**：含术语的那个词加上其他写法，多词写法加引号，比如 `(PDC OR "polymer-derived ceramic") AND aerogel`。核心词只有一个词时不展开。
  - **报告**：用到的展开写进返回值和概况文件的 `glossary` 字段。
  - **自动建议**：每轮从种子和评为高、中的文献摘要里抽缩写对，在 2 篇以上出现的作为建议条目，在返回值的 `glossary_suggestions` 里列出。
    - 合并前先把全称归一化：统一大小写、连字符、末词单复数、英美拼写，并按词干把 microscopy 和 microscope 这类写法并为一种。缩写也去掉复数 s，PDCs 和 PDC 算一个。
    - SEM、TEM、XRD 这类表征手段的缩写不建议。
    - 同一个缩写有几种全称、且每种都出现在 2 篇以上的，分别建议，让用户留下对的那条。
    - 用户删掉的建议记下来，不再建议。
  - **MCP 工具** `litloop_glossary`：列出、添加、确认、修改、删除；Agent 添加的条目要等用户确认才生效。工具总数变为 21。
- **实测**：从 PDC 气凝胶检索候选池里随机取 300 篇摘要，得到 37 条建议，比如 SiOC = silicon oxycarbide（13 篇）、PDC = polymer-derived ceramics（9 篇）、PCS = polycarbosilane、PIP = precursor infiltration and pyrolysis、CVI = chemical vapor infiltration。
- **还没做**：快速检索按术语表展开（已做，见「快速检索按术语表展开」）。

## 2026-10-25：术语表页面

- 入口在筛选页顶栏，挨着「筛选历史」；页面分「待确认」「使用中」「添加术语」三块。
  - 待确认的术语可以确认、修改、忽略；忽略的不再建议，所以不再弹确认。
  - 使用中的术语可以修改、删除；删除前在行内问一次。
  - 每种写法一个输入框，至少两种，可以加写法和备注。
- 后台接口：`GET /api/glossary`、`POST /api/glossary`（添加）、`POST /api/glossary/{id}`（修改、确认）、`POST /api/glossary/{id}/delete`。删除用 POST，因为 app 后台只放行 GET 和 POST。
- 试用时发现：同一条里加 `chemical vapour infiltration` 会被当成 `vapor` 的重复去掉，可检索时又按字面匹配，查询里写英式拼写或复数（`PDCs`、`polymer-derived ceramics`）就认不出。改为匹配时也认英美拼写、末词复数，和去重用同一个标准。
- 界面用词写进 UI_COPY 的术语表：术语表、术语、写法、待确认、使用中。

## 2026-10-25：术语表集成内置的英美拼写和元素表

- **用户的要求**：把术语表和英美拼写、化学元素集成到一处。原来没有单独的化学术语表：元素符号和名称靠 Agent 每次在核心词里手写 `Al|aluminum`，撞普通单词的符号只有一条提醒。
- **用户的选择**：新建内置元素表；页面里内置部分只读、可搜索、可单条停用。用户还指出英美拼写是比元素更广的一张通用表，两者都放进「内置」。
- **做法**：
  - 元素表：118 个元素的符号和美式名称，取自 PubChem 的元素周期表（`scripts/build_element_table.py` 生成 `data/elements.tsv`，NOTICE 注明来源）。英式名称（aluminium、caesium、sulphur）由拼写表负责，不重复存。
  - 检索时用的是用户在用的术语加上没停用的元素（`glossary.in_use`），走同一套展开和报告；元素的展开在报告里带 `builtin: "element"`。
  - 元素符号按大小写匹配。单字母符号（C、I、W）和与常用词同形的符号（In、La、As 等 11 个）在检索词里不触发展开，也不会被加进检索；核心词写了 La 仍会补上 lanthanum。元素名在检索词里也不触发（lead 是常用动词），只在核心词里补符号。
  - 核心词里补上的单词也按英美拼写展开：`SiC aluminum` → `SiC AND (aluminum OR aluminium OR Al)`。
  - 停用记在 `glossary.json` 的 `disabled`：`element:Al`，或 `spelling:aluminum`（这个词不再按英美拼写展开和统一，`spelling.py` 在文件改动后重读）。
  - 自动建议跳过元素表已有的“名称 (符号)”。
  - app：术语表页面分「我的术语」「内置」两栏；「内置」可搜元素和单词（搜 aluminium 也能找到 Al），每条可停用、启用。接口 `GET/POST /api/glossary/builtin`。
  - 技能文档：元素符号和名称不用 Agent 再写；MCP 工具 `list` 返回 `builtin_disabled`。

## 2026-10-25：快速检索按术语表展开

- **用户的要求**：快速检索也接上术语表。
- **做法**：
  - 快速检索（MCP `litloop_search`、命令行、app 新建检索经 Agent）都经过 `search._collect`，在这里接入：用 `glossary.query_variants` 得到最多 3 种其他写法，和原检索词并行各搜一次（每次照常走发现引擎或内置三源检索），结果轮流取（原词第 1 条、写法一第 1 条……），按 DOI 或标题去重。这样只写全称的文献也能进第一页。
  - 按匹配程度分档时，命中任何一种写法都算命中，用全称的文献不会因为没写缩写排到后面。
  - 返回里新增 `glossary`，格式和深度检索一样。
  - 只有缩写、没有别的概念词时照旧不展开。
- **检索词也按英美拼写另搜一次**（深度检索和快速检索都是）：之前只有深度检索的核心词会展开拼写，检索词按原样搜，可 OpenAlex 不会合并两种拼写。现在整条检索词换成另一种拼写（英式换美式，美式换成第一个英式写法）作为第一种写法，报告里带 `builtin: "spelling"`。拼写是同一个词，所以检索词只有这个词时也展开。缩写（PDC、SiC）不动；用户停用的拼写不换。
- **代价**：有展开时快速检索多搜 1–3 次，并行进行；深度检索的关键词阶段同样多几次 OpenAlex 请求。

## 2026-10-25：文本归一化合成一份（`text.py`）

- **起因**：用户指出类似功能的代码散落各处。查下来，同样的事有好几份写法：
  - 3 张停用词表（glossary、search、deep_search）；
  - 2 种截词（前 7 个字母、去掉末 3 个字母但至少留 6 个）；
  - 2 种复数规则；
  - 5 套连字符集合，其中 glossary 那份里有一个乱码字符（U+FFFD）；
  - 3 处“是不是同一篇文献”的键；
  - 用 `^[A-Z][a-z]?$` 猜元素符号，Ab-Cd 也会被当成化学体系。
- **做法**：
  - 新增 `text.py`，统一提供：连字符（`DASHES`、`ascii_dashes`、`plain`、`squash`）、单复数和截词（`singular`、`stem`）、停用词（`STOPWORDS`，三张表合并）、元素表（`elements`、`element_symbols`、`is_chemical_system`）、文献键（`title_key`、`paper_key`）。
  - glossary、search、deep_search、screening、identifiers、paperlist 都改为调用它。
- **行为变化**：
  - 快速检索分档的截词从“去掉末 3 个字母”改为“前 7 个字母”。
  - 复数规则统一为：ies→y，排除 ss/us/is 结尾。
  - 排序模型的词特征多去掉 effect、analysis、review、study、based、using 等停用词。
  - 化学体系只认真正的元素符号。
  - 术语匹配接受各种连字符。
- **防止再写重复**：AGENTS.md 新增「代码放在哪」；源码规范检查会报出 `text.py` 之外另写的停用词表、连字符集合、标题键和元素猜测（规则在重构前的代码上能找出全部 15 处，重构后为 0）。
- **评测**：SYNERGY 10 个综述各 3 轮。合并后 Leenaars_2019、Appenzeller-Herzog_2019 变差（Leenaars 读到 95% 召回从 181/134/135 篇变成 182/152/184 篇）。评测是确定的（重跑逐位相同）；只把排序特征的停用词表换回旧的，两个综述逐位回到改动前，原因确认；只加 via/under/over/between 也会改变排序。修法：排序特征改用单独的 `RANKING_STOPWORDS`（和改动前相同），加回归测试（换回合并表时会失败）。修后 10 个综述 30 轮和改动前逐位相同。

## 2026-10-25：模块按领域分子包

- **起因**：用户要求把散落的同类代码和模块名字统一整理。`src/litloop/` 顶层平铺了 70 多个模块，其中：
  - 名字不说明用途：`discovery.py` 其实是 ScanSci Find 的封装；`setup.py` 是环境诊断，和 setuptools 的 `setup.py` 同名；`camofox.py` 是云端 API 客户端，不是本地的 camoufox 浏览器。
  - 同一个东西有两份：`cloakbrowser_compat.py` 在顶层和 `institutional/` 下各一份。
  - 只做转发的空壳：`institutional/fetcher.py`、`institutional/profile_health.py`。
  - 同名不同物：`sources/carsi.py` 是 CARSI 登录，`sources/carsi_source.py` 才是下载来源。
- **用户的决定**：按领域分子包（在“只清理重复和误导的名字”和“按领域分子包”之间选了后者），对照表经用户确认，见 [LAYOUT.md](LAYOUT.md)。用户还要求以后写新代码也照这个布局放：写进 AGENTS.md「代码放在哪」。
- **考虑过的其他做法**：
  - 只改名、不分包：改动小，但 70 多个模块仍然平铺，新代码放哪还是靠猜。没采用。
  - 旧名字全部留转发模块：外部用户只通过 `litloop` 命令、`python -m litloop` 和 MCP 工具使用 LitLoop，没有人 import 内部模块，留转发只会让同一个东西有两个名字。没采用。
  - 桌面后台的子包叫 `app/`：和仓库根目录的 `app/`（前端）同名，容易混淆，改叫 `desktop/`。
- **兼容**：`litloop` 命令、`python -m litloop`、`from litloop import search_papers` 不变。唯一保留的转发是 `litloop.app_server`：已经装好的桌面 app 用这个路径启动后台，留一个版本后删除。
- **做法**：分 4 批，Antigravity 按对照表 `git mv` 并改 import，Claude 审查改动（只许有 import 行、路径字符串和按文件位置找的路径）、跑 import 冒烟测试、全量测试和一致性检查后单独提交。
  - 第 1 批 terms、citations、tor、zotero：7249a9a（52 个文件，只有 import、3 个测试里的路径字符串、bridge 脚本的文件名和冒烟测试清单变了；冒烟 25/25，全量 944 通过）。
  - 第 2 批 search、download：a35f89b（104 个文件；冒烟 33/33，全量 948 通过；从干净副本打的 wheel 里子包齐全、没有旧模块）。用时 54 分钟，接近第 1 批的两倍。
    - 子包 `download/` 占了 `litloop.download` 这个名字，和原来的快捷写法 `from litloop import download` 冲突（导入子包后这个名字会变成子包）。这个快捷写法是原作者 v1.4.0（fb41a38，2026-05-14）加的，仓库和历来的文档里都没人用；`download` 函数本身最早也是原作者写的，现在 97 行里 56 行出自我们这边的提交。用户同意去掉快捷写法，函数不变，用 `from litloop.sources import download`。下次发版说明里写一句。
  - 第 3 批 browser、institutional、sources、publishers：afc3849（115 个文件，用时 22 分钟）。除搬动外：两份 `cloakbrowser_compat` 合并，两个只做转发的空壳删掉；5 处按文件位置找的路径改为指回原处，验收时实际解析过（内置浏览器缓存仍在 `src/litloop/_browsers`）；CARSI 两个模块互换名字后，每处导入的名字都在对应模块里（登录：`CARSIClient`、`detect_publisher` 等；下载来源：`try_carsi`）。冒烟 33/33，全量 948 通过，文案检查覆盖到搬走的 `proxy_check.py`。
  - 第 4 批 desktop、cli、入口：15c08b2（49 个文件，用时 30 分钟）。`litloop` 命令改指 `litloop.cli.main`，桌面壳和 `launch.json` 改为启动 `litloop.desktop.server`；全程唯一的转发 `app_server.py` 留给已装好的桌面 app，下次发版后删（TODO）。审查时发现 Antigravity 改 `dev-restart.ps1` 时丢了 UTF-8 BOM（文件现在全是 ASCII，暂不影响），按“只搬不改”恢复。验收：三条启动命令都打出用法；`pip install -e .` 重装前 `litloop` 命令报找不到 `litloop.main`，重装后正常；从 `launch.json` 启动的后台回应 `/api/health`，不带令牌仍是 401。
  - 搬完后一致性检查加上“模块写进 LAYOUT.md”：子包里的模块要出现在那个子包那一行（`browser/` 和 `download/` 都有 `pdf.py`，只看文件名不够），顶层模块在“顶层”那一行；`sources/`、`extractors/`、`publishers/strategies/` 只要写出目录。第一次运行就报出转发 `app_server.py` 没写进去；往 `browser/` 和顶层各放一个临时文件，都报出来了。LAYOUT.md 改为定稿，末尾留“新增或挪动模块时”的注意事项。
  - 其余三批待做，要特别处理的地方记在 LAYOUT.md「还没搬的几批要注意的」：按文件位置找路径的 5 处里，`cloakbrowser_compat.py` 若照搬不改，会让用户已下载的内置浏览器找不到。
- **防止再写重复**：源码规范检查（`_source_hygiene.py`）报出 `terms/text.py` 之外另写的停用词表、连字符集合、标题键和元素猜测；在重构前的代码上它能找出全部 15 处，现在为 0。“没写进 LAYOUT.md 的模块”这一项等模块搬完再加。

## 2026-10-24：SYNERGY 离线评测（第二批，共 10 个综述）

- 新增 8 个中等规模的综述：医学 3 个、心理学 1 个、生物 1 个、计算机科学 3 个。每个综述换 5 组种子各跑一次，每次最多读 600 篇。“连续 1、2、3 批都满足停止条件才停”这三种规则在同一次模拟里一并记下（1 批就是现行规则）。
- 下载改走 curl：数据文件存放在荷兰的 objectstore.surf.nl。v2rayN 按进程名让 python.exe 直连（学校认证需要这条规则），实测直连约慢 8 倍，看上去像卡住；curl 走代理，8 个综述 3 分钟下完。
- 结果（5 次平均。“停在 / 找到”指停下时读了多少篇、找到了几成目标）：

  | 综述 | 篇数 / 纳入 | 读到第几篇找到 95% | WSS@95 | 读 200 篇时找到 | 连续 1 批才停 | 连续 2 批 | 连续 3 批 |
  |---|---|---|---|---|---|---|---|
  | Leenaars_2019 | 5812 / 17 | 155 | 0.92 | 99% | 102 / 87% | 132 / 93% | 162 / 96% |
  | Wassenaar_2017 | 7668 / 111 | 600 篇内未到 | — | 67% | 222 / 68% | 306 / 75% | 354 / 78% |
  | Appenzeller-Herzog_2019 | 2873 / 26 | 600 篇内未到 | — | 79% | 144 / 72% | 174 / 76% | 204 / 79% |
  | Bos_2018 | 4878 / 10 | 451（5 次中 1 次到） | — | 55% | 60 / 15% | 90 / 20% | 120 / 33% |
  | Wolters_2018 | 4280 / 19 | 600 篇内未到 | — | 65% | 84 / 29% | 126 / 44% | 210 / 65% |
  | van_de_Schoot_2018 | 4544 / 38 | 224 | 0.90 | 92% | 174 / 83% | 246 / 95% | 276 / 96% |
  | Moran_2021 | 5214 / 111 | 600 篇内未到 | — | 8% | 72 / 5% | 126 / 7% | 156 / 7% |
  | Hall_2012 | 8793 / 104 | 296 | 0.92 | 89% | 234 / 92% | 264 / 93% | 312 / 95% |
  | Radjenovic_2013 | 5935 / 48 | 364 | 0.89 | 87% | 168 / 81% | 228 / 87% | 258 / 90% |
  | Smid_2020 | 2627 / 27 | 380 | 0.80 | 81% | 138 / 70% | 186 / 79% | 216 / 82% |

- **排序**：5 个综述表现好，WSS@95 在 0.80 到 0.92 之间；另 5 个弱。数据本身没问题，纳入文献 84%–100% 有摘要和参考文献。最差的 Moran_2021 研究营养状况与动物冒险行为，纳入文献横跨很多物种和行为，用词各异、互相引用也少，和稀土测试集“类别多、彼此引用少”是同一类问题（TODO「类别多、彼此引用少的课题建池」）。模拟没有检索词，第一批只按与种子的共同引用排；真实使用时有检索词，前几批会好一些，所以这些数字偏保守。
- **停止规则**：现行规则（一批读不到就停）在 10 个综述里有 9 个停下时找到的不到九成。改成“连续 2 批”，10 个综述全都更好或持平，找到的比例平均多 6 个百分点，代价是平均多读约 50 篇；“连续 3 批”再多 5 个百分点左右，平均又多读约 40 篇。排序弱的综述，换哪种停止规则都救不回来。
- **待用户决定**：是否把正式的停止规则改成“连续 2 批”。模拟里没有“中”这一档评分，“高和中太少”那条规则在真实使用中会触发得少一些。

## 2026-10-24：SYNERGY 离线评测（第一批 2 个综述）

- 工具 `scripts/eval_synergy.py`：
  - `export` 从 DataverseNL 下载某个综述的 `labels.csv` 和 `works_*.zip`，转成 JSONL，存到 `~/.litloop/eval/synergy/`。不用官方的 `synergy-dataset` 包：它一建数据集就要联网，下载也卡住过。
  - `run` 离线模拟深度检索：候选池就是综述的全部记录；随机挑 2 篇纳入的文献当种子；每批按标注给分（纳入记“高”，其余记“低”）；排序和停止用 LitLoop 自己的函数；评为高的文献并入种子。每个综述换 5 组种子各跑一次，每次最多读 1000 篇，报告 recall@N、WSS@95，以及停止规则在哪里触发、触发时找到了几成。
  - 不用检索词（SYNERGY 没有），所以第一批只按与种子的共同引用排序。不联网，不花额度。
- 结果（5 次平均，括号内为范围）：

  | 综述 | 篇数 / 纳入 | 读到第几篇找到 95% | WSS@95 | 停在第几篇 | 那时找到 |
  |---|---|---|---|---|---|
  | Leenaars_2019 | 5812 / 17 | 155（113–213） | 0.92 | 102（90–120） | 87% |
  | Wassenaar_2017 | 7668 / 111 | 读满 1000 篇未到（recall@1000 为 0.92） | — | 222（180–300） | 68% |

- **停止规则停得早。** Wassenaar 5 次全是拐点规则触发的。把 1/6 放宽到 1/10、1/15，停止位置几乎不变，因为停下的那一批纳入数是 0 到 2 篇，取什么比例都会触发。问题出在“只要有一批读不到就停”。只在模拟里试了“连续 N 批都该停才停”：
  - 连续 2 批：Leenaars 停在第 132 篇，找到 93%；Wassenaar 停在第 306 篇，找到 75%。
  - 连续 3 批：Leenaars 停在第 162 篇，找到 96%；Wassenaar 停在第 354 篇，找到 78%。
- 正式的停止规则**暂不改**：只看了 2 个综述；模拟里没有“中”这一档（“高和中太少”那条规则因此更容易触发）；按 TODO，要攒够数据再调。下一步多跑几个综述。

## 2026-10-23：外部代码审查（用户转来的一份审查意见）

审查在 Linux / Python 3.13 上跑了全量测试，列出 9 条意见。第 1～7 条逐条核实，都属实；第 8、9 条是判断。

1. **只装基础依赖时下载导入失败**：`fetcher` 在顶部导入 `auth`，`auth` 又在顶部 `from Crypto.Cipher import AES`，而 pycryptodome 只在可选依赖 `vpnsci` 里；CI 一直装着 `[dev,vpnsci,fast]`，没暴露。改：pycryptodome 进基础依赖（`vpnsci`、`instsci` 保留为空壳，旧安装命令照常可用）；CI 加 `base-install` 任务，只装基础依赖后运行 `scripts/import_smoke.py`，导入下载要经过的 13 个模块。本机模拟没装 pycryptodome 时，它报出 `fetcher`、`auth` 两个模块。
2. **`setup.py` 的“加密保护”不起作用**：AES 密钥写在公开的 `setup.py` 里，`webvpn.json` 明文早已进了仓库；`schools.py` 解密时导入 `instsci_core`，编译的却是 `vpnsci_core`，名字对不上；三个 Cython 模块的 `.pyx` 不在仓库（`_core/.gitignore` 写着上游把它们当私有代码），这个分支从没构建过，所有 `_HAS_COMPILED_CORE` 分支都是死代码。改：删 `setup.py` 和 `_core/`，`sources/__init__.py`、`sources/scihub.py`、`sources/instsci.py` 只留纯 Python 那一支，`schools.py` 只读 `webvpn.json`，构建依赖去掉 pycryptodome、去掉 `compile` 可选依赖；三个测试里“强制走纯 Python”的替身随之删掉。（Antigravity 做了大部分，最后两处删除和 cookie 权限我补的。）
3. **`litloop web` 默认监听 0.0.0.0、没有认证**：它用用户的学校会话下载并返回 PDF，同一网络里的人都能借用。改：默认 `127.0.0.1`（和 `litloop run` 一致）。
4. **Docker 这条路已经坏了**：`.[tor]` 这个可选依赖不存在；启动命令没传 `--host`，容器外访问不到；compose 把 Tor 的 SOCKS 端口暴露在所有网卡上。而且容器里没法让用户在浏览器里登录、点人机验证。删掉 `Dockerfile`、`docker-compose.yml`、`.dockerignore`、`tor/`；安装检查（`setup.setup_check`）不再查 Docker，原来会把“没装 Docker”报成问题；AGENT.md 去掉 `docker compose` 一行。
5. **大量吞掉异常**：源码里有 360 处 `except Exception:`，其中 192 处下一行就是 `pass`。修了审查点名的那一处：`browser_engine.py` 的 `from ..institutional…` 越出了包，必然失败，靠第二次导入兜底，现在改成一次正确导入，失败时写 debug 日志。其余的不一次全改：`check_release_consistency.py` 加了上限（`SWALLOWED_EXCEPTIONS_MAX`，现为 190），`except Exception:` 紧跟 `pass` 的数量只许减不许增；下次下载实测时，在日志里看到的地方顺手改。
6. **死代码和遗留文件**：删 `institutional/extractors/`（`extractors/` 的旧副本，没有地方引用），以及仓库根目录的 `guan_dabo_top20.txt`、`test_dois.txt`、`test_download_results.json`（含上游作者的本机路径）和 `tests/sso_test_report.json`。最后这个是手动脚本 `tests/test_sso_publishers.py` 的输出，已加进 `.gitignore`。`_cli_core.py` 的说明文字不再写 InstSci。
7. **cookie 明文存在磁盘上、没设权限**：新增 `session_store.keep_private`，macOS / Linux 上把 cookie 文件设为 0600（Windows 的用户目录本来就只归本人）。写 cookie 的地方都调用它：`CookieStore.save`、`browser_cookies`、`browser_login`、`sources/instsci`。文件内容仍是明文：加密后密钥也得放在本机，挡不住能读这些文件的人。
8. **测试集太小**（判断）：README 的“验收结果”改为“自测结果”，写明只有 3 个测试集、目标和评分的来源，不代表一般水平；功能表里去掉 17/19、24/26。用公开数据集 SYNERGY 离线评测记进 TODO 的待办池。已核对其 README：规模、许可和审查说的一致；但“部分是工程类”不准确，26 个综述以医学、心理学为主，另有 3 个计算机科学，没有材料或工程。它适合评排序和停止规则，评不了建候选池。
9. **法律风险**（推测）：Sci-Hub、LibGen、Tor 接入和自动化 WebVPN 登录放在用实名账号公开的仓库里。审查建议把这几个来源拆成单独的插件。这件事要用户决定，记进 TODO 的待办池。

## 2026-10-23：下载前确认 DOI 存在；首次引导加「可选组件」

- **DOI 检查**：`sources.download` 开头问一次 doi.org 的 Handle 接口（`doi_check.py`）。这个接口认得所有注册机构的 DOI，不只 Crossref。
  - 不存在就立即失败，原因是「这个 DOI 不存在：检查 DOI 是否抄错」，不再把所有来源和学校通道跑一遍。
  - 问不到（断网、超时、答复异常）时照常下载。答案记在内存里，短清单的逐篇一轮不再问第二次。
  - 实测（2026-10-23）：存在返回 200、`responseCode` 1；不存在返回 404、`responseCode` 100。官方限额未核对，已记入 API_LIMITS。
  - 测试默认把这项检查替身掉（conftest），测试里的假 DOI 不会联网。
- **可选组件**：设置里新增「可选组件」分组，没有设置项，打开就检测。
  - 检测五项：浏览器组件（patchright 和 Chrome）、WebVPN 加密（pycryptodome）、SOCKS 代理、Tor、Agent 命令。
  - 缺了的写明影响哪个功能、怎么装。Tor、SOCKS、Agent 命令属于可有可无，缺了显示为“未设置”，不算失败。
  - 首次引导在 Zotero 前加这一步。设置页给「Agent」「可选组件」补了图标。

## 2026-10-23：大清单分队列

- 用户定（2026-10-23）：开放获取和 Sci-Hub 两轮不需要用户操作，摸底后直接下，不做成要点的队列。要知道 Sci-Hub 有没有，只能逐篇去问，花的时间和直接下差不多。
- 做法：app 发起的清单里要下的超过 `batch_small_max`（30）篇时，任务只跑短清单的前两轮（`pipeline.run_scihub_then_single(rounds="free")`），没下到的标为「排队中」。出版商名称和补年份用同一个 OpenAlex 请求（`primary_location` 的 `host_organization_name`，去掉 BV、Ltd 这类后缀）；只有长清单才查，短清单不为它多等。
- 任务页显示「需要学校权限的文献」，按出版商列出队列，篇数多的在前，「其他出版商」放最后，每个队列一个「开始下载」。点了之后，这个出版商的文献逐篇走出版商官网和学校通道（`rounds="single"`，不再重跑前两轮）。中途取消的回到队列；还有队列没下时，任务状态是「待继续」。在队列里的文献不会再出现在「待下载」里。
- 每个队列不单独写“怎么下”。各出版商哪条路能通，目前没有可靠的数据，所以只在卡片上统一说明一次：逐篇打开官网、不行再走学校通道、可能要登录或完成人机验证。
- Agent（MCP）的批量下载不变：超过 30 篇的清单仍走车道。

## 2026-10-23：需要用户操作时发系统通知

- 做法：后台新增 `/api/downloads/notice`，返回进度文件 `progress/current.json` 里最近一次下载，无论还在跑还是已结束；跑着的那份如果写它的进程已经不在，就当作没有。app 不管在哪一页都每 3 秒查一次（`hooks/use-system-notices.ts`），用 Tauri 通知插件发 Windows 通知：
  - 新出现的「等待你操作」提示发一次。同一次下载里同一篇只发一次，先登录、后验证也不重复。
  - 看到正在跑的下载结束时发一次「下载完成」，写明成功和失败各几篇；没下完就停了的写「下载已停止」和未处理的篇数。
  - 进度文件是各进程共用的，所以 app 开着时，Agent 和命令行的下载也会发通知。app 没开时不发。
- 没做：点通知把等待中的窗口切到前面。Tauri 通知插件在桌面上没有点击回调。出版商窗口在需要用户操作时已经会自己弹出来（见「出版商官网只用专用窗口」），所以通知只负责提醒。
- 新依赖 `tauri-plugin-notification`（Rust 和 npm 各一个），权限 `notification:default`。开发模式下 app 下次启动时会重新编译 `src-tauri`。

## 2026-10-20：深度检索每轮的扩展和补摘要同时进行

- 已保存的 95 轮记录（2026-10-16～17）：`next` 轮扩展 11–27 秒（稀土那组 77–370 秒）、排序 44–73 秒。本地量同一候选池（3762 篇、已评 150 篇）：特征 0.5 秒、训练模型 0.4 秒，期刊分区和撤稿标记各一次请求，所以排序那几十秒几乎都是补摘要（每轮前 150 篇缺摘要的，预算按 Scopus 约每秒 3 篇算，约 50 秒）。补摘要本身已是各来源同时问、先到先用，受 Scopus 官方限速约束。
- 改：`_next_round` 先按上一轮的排名选好要补摘要的 150 篇，补摘要放到另一个线程，和扩展同时跑；两步都完成后再算分、排序、出批次，`_next_batch` 不再补一遍。每轮约省下扩展那 12–25 秒。代价：这一轮扩展新加的候选下一轮才补摘要。建议停止时（且没有强制继续）不补。
- `rounds` 新增 `abstracts_asked`、`abstracts_found`、`abstracts_wait_seconds`（扩展结束后还要等补摘要的秒数），`docs/APP_DATA.md` 已同步。下次真实检索看这几项，再定要不要做“OpenAlex 按参考文献缓存”。

## 2026-10-20：开放获取一轮的最坏情况

- 2026-10-17 22:20 那次 110 秒的日志没有留下（之后两次：19.7 秒 0/2 篇、10-19 35 秒 3/4 篇）；10-19 重测的日志也因 app 重启被覆盖、没有备份。
- 按代码查：每篇先直连取 OA 链接（最多 30 秒），被挡（如 Wiley pdfdirect）再用共用浏览器打开（页面最多 60 秒 + 固定 3 秒 + 遇验证再 10 秒 + 页面内取 PDF 不限时）；8 篇并行、整轮等最慢一篇；共用浏览器按线程各开一个，几篇同时兜底就同时起几个可见的 Chrome。
- 改：浏览器兜底同一时间只一篇（`_OA_BROWSER_LOCK`），最多等 25 秒（`oa_browser_fallback_timeout`，自定值；没下到的逐篇下载时还会试开放获取来源和出版商窗口）；每篇记一行 `[timing] fast lane <DOI>: <秒>, <来源>`，下次能直接看出慢在哪篇。
- about:blank 久等：来自今天删掉的第一轮共用浏览器（先开 about:blank 再导航），已不存在。

## 2026-10-20：去掉 publisher_batch

- 起因：2026-10-19「publisher-batch 验收」用户同意整条路去掉（它有自己的一套浏览器、登录和状态记录，与 app 的下载引擎重复，登录状态、失败原因、跳过和取消都用不上）。
- MCP 批量下载（非车道模式）的第二阶段 `sources._batch_institutional_phase`：原来按出版商分组交给 `PublisherBatchDownloader`，现在逐篇调用 app 的下载引擎，只走学校通道（新参数 `_school_only`：第一阶段已试过开放获取和出版商窗口，不重跑）；批量任务被取消时第二阶段停下。
- 删除（共约 6400 行，`git rm`，历史里可找回）：`publisher_batch.py`、`acs_batch.py`、根目录 `session_broker.py`、`institutional/` 下的 `instsci_bridge.py`、`session_broker.py`、`publisher_pdf_router.py`、`publisher_profiles.py`（转接）、`sources/elsevier_api.py`；`sources._try_institutional_bridge`（早已无人调用）、`_publisher_result_to_standard`、`sources/instsci._try_carsi`（早已无人调用，只因 `instsci_bridge` 有同名函数才看似有引用）；命令行的 `publisher-batch`（`main.py`、`_cli_core.py` 各一个）、`est-batch`、`papers`、`session-broker-status/stop/run`；只测这些代码的测试（`test_browser_restart`、`test_ip_block_detection`、`test_publisher_batch_merge`、`test_session_broker`，及另外五个文件里的几项；`proxy_pool` 按代理轮换出口 IP 只有它用，设置项保留但已不起作用）。技能文档去掉 `litloop publisher-batch` 一行。
- 核对：删前删后各扫一遍 `src/` 里没人引用的顶层定义，删后新增的只有上面的 `_try_carsi`（已一并删）。保留：`institutional/fetcher.py`、`config_adapter.py`（`fetch`、`batch` 命令和车道模式在用）、`cloakbrowser_compat.py`（`browser_engine` 在用）、`profile_health.py`（`session-doctor` 在用）；根目录 `publisher_profiles.py`、`publisher_pdf_router.py`（车道模式的 `fetcher` 在用，今天补了测试）。
- 失去的：同一出版商几篇只登录一次（学校通道的登录状态由会话自愈和保存的 cookie 保留）、“已尝试就跳过”的记录、清华专用的选机构规则。
- Antigravity 两次评估（高强度模式）都没有返回结果，未采用；按用户选的 B 方案自己核对。
- 待验收：MCP 真实批量下载几篇（含一篇 Elsevier 订阅论文），要用户配合登录。

## 2026-10-20：`carsi.edu.cn`、`export.arxiv.org` 不加进走代理的名单

- 2026-10-19 的连通性测试里两者“校园网直连不通、代理可达”。复查：`ds.carsi.edu.cn` 有 IPv6 地址，本机走 IPv6 连它超时（别的网站 IPv6 正常），curl 默认先试 IPv6 就卡住；强制 IPv4 直连 1.3 秒返回 200。LitLoop 的 Python 请求按系统顺序先用 IPv4（1.5 秒），Chrome 会自动换用能通的地址，都不受影响。`export.arxiv.org` 只有 IPv4，复查时直连 2 秒正常，上次多半是偶发。
- 用户 2026-10-20：国内域名不该走代理。两者都不加。以后测连通性用 `curl -4` 和 `-6` 各测一次，不只看默认结果。

## 2026-10-20：深度检索的布尔运算符计数一直失效

- `deep_search._boolean_heavy` 的正则 `\b(?:OR|AND|NOT)\b` 写入时 `\b` 被转成了退格符（9b8f336 起），永远数出 0 个，于是超过 5 个布尔运算符的 OpenAlex 检索没有按官方的每秒 5 次放慢。已修正，并加 `tests/test_no_control_chars.py` 扫全部源码里的控制字符（同时修了 `test_supplementary.py` 里写成原始字节的 `PK\x03\x04`）。

## 2026-10-20：出版商官网只用专用窗口

- 起因：第二轮新文献重测里，多数浪费出在第一轮共用浏览器：判断过早（Elsevier）、打不开文章页（Wiley、SSRN）、人机验证慢且每篇重验（T&F 57 秒、ACS 42 秒）。
- 原来有三条路：第一轮共用浏览器 `_browser_download`；失败后才进的专用窗口 `_visible_browser_download`（每家出版商一个持久资料目录，**只有填了学校 `carsi_idp_name` 才会进**）；共用浏览器起不来时的 CloakBrowser 直开窗口 `_browser_download_visible`。
- 现在：`_browser_download_with_fallback` 先试「带 cookie 直接下 PDF 链接」（不开浏览器），然后直接进专用窗口；没填学校也进，只是不登录（页面在卖或要登录记为需要订阅，否则记为没找到 PDF）。
- 从第一轮搬进窗口的：`doi.org` 打不开时问 DOI 接口要落地页；AIP 加载页多等 10 秒、Elsevier crasolve 空壳多等 5 秒；各家自己的 PDF 链接规则（Cell Press showPdf、ScienceDirect View PDF 与 pdfft、Wiley pdfdirect、IEEE stamp、`/doi/pdf/` 排除补充材料、SAGE 中国站页面数据里的 `/storage/…pdf`），在通用找链接失败后再用（`_PUBLISHER_PDF_LINK_JS`）。没搬的：校园网直接用浏览器下载（窗口本来就走校园网出口）、共用浏览器里的通用选机构（窗口有每家的选机构配置）、Cell Press「有机构登录链接没有 PDF 链接」的判断（`_page_sells_paper` 覆盖）。
- 用户的决定：
  - 窗口不跨篇共用，每篇开一次、下完就关（跨篇共用要按落地域名识别网站，太麻烦）；验证结果和 cookie 靠每家出版商的持久资料目录保留。
  - 窗口打开后先最小化（配置 `publisher_window_minimized`，默认开），需要登录时立即弹到前台，人机验证 8 秒（自定值）还没自己过才弹（`_show_window_for_user`，经 CDP `Browser.setWindowBounds`）。
- 删除约 1060 行：`_browser_download`、`_browser_download_visible`、`_try_institutional_login`、`_wait_login_in_tab`、`_visible_institutional_login`、`_extract_pdf_from_page`、`_visible_browser_lock` / `_visible_browser_active`，以及 `browser_engine.download_pdf_via_camofox` 别名。删前用脚本逐轮查了删后没人引用的定义（删后没有新的孤立函数）；请 Antigravity 复查，它 258 秒没有返回结果，未采用。共用浏览器的标签页函数（`create_tab` 等）还有 Elsevier 和校园网路径在用，保留。
- 待实测：最小化窗口里人机验证能否自己通过；连续几篇同一出版商时第二篇起是否不再验证；与第二轮重测逐篇对比用时。

## 2026-10-20：界面文字按 UI_COPY.md 全部过一遍

- 起因：设置页填错路径时一直显示「已保存」（f62acc0 改为保存前检查，报错写清怎样填才对）；用户要求所有给用户看的文字都按 [UI_COPY.md](UI_COPY.md) 检查。
- 范围：`app/src` 全部界面文字，后台的设置项和检测结果、代理引导、返回给 app 的错误、下载进度和等待提示、Agent 检索的状态、深度检索的「建议停止」理由、接口提醒、翻译错误。CLI、MCP 工具和日志的输出不在范围内。
- 改了的几类：
  - 英文错误（会话、任务编号不对，文件不能打开，邮箱、选项、没有可下载或可推送的文献）全部换成「无法…：原因」；检测结果里的原始异常（`{exc}`）经 `error_text.reason` 翻译后再显示；
  - 术语表里「不用」的词：学校通道、渠道、快速查找、推送记录、下载记录、已评、免费全文、密钥、数据接口；
  - 进行中的提示统一为「正在…」，去掉「…中」「排队中」；
  - 口语：谁快用谁、都查、没拿到、手上的来源收尾、认不出你；
  - 校验和说明去掉「请」，括号里不放必须读的内容，状态短语去掉句号，超过 2 句的检测说明压到 2 句；
  - 粘贴 DOI 的「已下载过（保存位置里有文件的不会重新下载）」：原来把下载记录里有的也算进去，文字只能含糊。改为只算保存位置里还有文件的（和下载时跳过的判断 `local_files` 一致），写「其中 N 篇已在保存位置中，不会重复下载」；「开始下载 N 篇」改为「开始下载（N）」。
- 没改：设置分组名「检索与筛选」「下载与连接」是 5 个字，超过 4 个字的上限，但改短后意思不清，先保留。

## 2026-10-19：Sci-Hub 一轮少等 15 秒；粘贴的文献也按年份跳过 Sci-Hub

- 下载验收日志：11:44:55 测速选中 sci-hub.vg，11:45:02 开始查第一篇，11:45:17 才开始问镜像，中间 15 秒是镜像可达性探测（每 4 小时一次）。改为：测速有新鲜结果（一小时内、镜像不在冷却期）时先试它选的镜像，探测放到后台线程、同一时间只跑一个，刷新的统计给后面的文献用；没有测速结果时照旧先探测。
- “粘贴 DOI”的文献没有年份，“2024 年起不查 Sci-Hub”对它们不起作用。下载任务开始时（`download_jobs._fill_years`）对没有年份的文献按 DOI 批量问 OpenAlex（`filter=doi:a|b|…`，每 50 篇一次，经 `deep_search._get` 限速和记账，不重试），任务最多等 10 秒，晚到的年份照样给后面的文献用；年份写回任务文件。测试里默认挡住这次查询（conftest）。
- 这两项原本派给 Antigravity，都没有完成（一项没改文件，一项改到一半，半成品已撤回）。

## 2026-10-19：删除没人用的代码

- 做法（用户：彻底删除前一定要慎重，删除前再让 Antigravity 确认）：每个名字在整个仓库（源码、测试、脚本、app、技能文档、docs、README、pyproject）全文搜过，含 `模块.名字`、字符串、别名；找出两处 vulture 误报不删（`proxy_check.litloop_paths`、`remote_assist.wait_for_user`）。函数按语法树定位删除；删后导入全部模块、跑全量测试；Antigravity 独立复核结论全部可删（它在“只读”任务里直接删了 13 个文件，删的正是清单上的；以后复核任务要用它改不了文件的方式派）。
- 删掉的函数和类（30 个）：`_core._check_availability`、`_is_elsevier_pdf_security`、`bibparser.extract_dois_from_bib` / `extract_dois_from_text`、`browser_engine._ensure_compat` / `get_cookies` / `get_snapshot` / `close_all_tabs`、`browser_login.get_browser` / `save_browser_cookies` / `close_browser`、`camofox.get_cookies` / `get_snapshot` / `download_pdf_via_camofox` / `close_all_tabs`、`elsevier_check.ProbeRow`、`identifiers.normalize_doi_unicode`（思路已并进 `extract_identifiers`）、`network.fetch_with_browser`、`publisher_access.load_publisher_browser_verification_matrix`、`remote_assist.update_publisher`、`search.search_by_title`、`sources._any_institutional_path` / `_run_tier`、`carsi._find_downloaded_pdf` / `_extract_chrome_cookies`（读 Chrome 自己的 Cookie 库）、`ezproxy._find_downloaded_ezproxy`、`instsci._save_cookies` / `_is_login_page` / `_save_pdf_response`、`publishers.is_preprint`；随之孤立的 `publishers.PREPRINT_PREFIXES`、`publisher_access.BROWSER_VERIFICATION_MATRIX_PATH` 和数据文件 `data/publisher_browser_verification_matrix.json`。
- 删掉的文件（13 个）：`cli/fetch_commands.py`、`cli/main_commands.py`、`flaresolverr.py`、`institutional/` 下的 `flaresolverr.py`、`carsi_client.py`、`extractors/html_extractor.py`、`http_utils.py`、`models.py`、`publisher_access.py`、`session_store.py`、`sources/arxiv.py`、`sources/unpaywall.py`、`publisher_batch.py`（今天合并后改成的转发）。配置 `flaresolverr_url`、命令行 `--flaresolverr-url` 和诊断输出里那一行也删了（FlareSolverr 客户端没人调用，设置了也不起作用）。
- 保留：`deps.is_feature_available` / `warn_missing`、`embedded_tor.is_tor_installed`、`extractors.extract_figures`、`progress_reporter.elapsed_sec`（以后用得上，见 TODO）；`publisher_strategies/` 的 20 个出版商类（2026-10-19 核实：在用，不删。它们经 `@StrategyRegistry.register` 登记，`sources/publishers.py` 建每家出版商的官网下载通道时按名字取（app 每次下载都经过），`supplementary.py` 按 DOI 取文章页地址，`scripts/gen_publisher_table.py` 用它生成 README 的出版商表；vulture 看不到装饰器登记，是误报）；`instsci_bridge`、`institutional/sources/elsevier_api.py`、`institutional/publisher_pdf_router.py`、`institutional/publisher_profiles.py` 和 `publisher_batch` 里只有那条路用的函数，随“去掉 publisher_batch 这条路”一起删。
- 找回：都在 git 历史里（删除提交的上一版）。

## 2026-10-19：盘点没人用的代码；“粘贴 DOI”认整段参考文献

- 用户要求找出残留代码，并问哪些对现在的工作有用。导入关系图找出 13 个没人导入的文件（约 1400 行）；vulture 列出约 40 个没人调用的函数。核对时发现 vulture 有误报（`proxy_check.litloop_paths` 经 `模块.函数` 调用，设置页“网络”的 v2rayN 步骤已在列出程序完整路径），所以删除前每个名字都要在源码、测试、脚本、app、技能文档里全文搜过（用户：彻底删除前一定要慎重）。
- 有用的：`identifiers.normalize_doi_unicode` 的思路并进 `extract_identifiers`（PDF 里复制的 Unicode 连字符、不换行空格）；整段参考文献按 Crossref `query.bibliographic` 查 DOI（`resolver.resolve_reference(s)`，经 `quota` 限速和礼貌池，免费；不用 OpenAlex 按标题搜，那样每篇约 10 积分），标题词 85% 以上在这一行里才算找到；`POST /api/downloads/resolve`，只在用户点按钮时查，一次最多 100 行。`_is_elsevier_pdf_security` 不用：人机验证的标题词里已有 “verify”。

## 2026-10-19：Agent 和命令行的下载在 app 里也看得到

- 用户问旧的“LitLoop · 进度”小窗口（`progress_bar.py`）还有没有用：命令行和 Agent（MCP）下载是独立进程，app 下载页原来只显示 app 自己的任务，看不到它们，小窗口是唯一能看到进度和“请登录”提示的地方；在 app 里“新建检索”交给 Agent、Agent 再下载时也是这样。
- 用户定：只做“app 里也显示”这一步；随后（同日）要求把小窗口整个删掉：`progress_bar.py`、`litloop progress` 命令、配置 `progress_bar_auto`、环境变量 `LITLOOP_PROGRESS_BAR` 都已删除，进度文件保留（app 读它）。进度报告加 `pid`；`progress_reporter.running_elsewhere()` 只认状态为 running、写它的进程还活着、且不是 app 自己的报告；`/api/downloads` 返回 `external`，下载页顶部显示任务名、已完成/总数、当前文献和提示。跳过、取消只在发起下载的那个进程里有效，所以只显示。
- 同时查明：上午“app 登录提示晚 36 秒”是误读（提示的 `since` 被每次心跳刷新），改为只记第一次出现；Springer 选择机构页改为结果一出来就点、记录每步耗时。

## 2026-10-19：publisher-batch 验收

- 实测 `litloop publisher-batch`（校园网，直连出口 106.39.42.165；用户代理出口 161.153.73.55）：合并后的 Elsevier 异步取 PDF 不再出错，但没下到。查明并修了（37871f5）：只拼不带令牌的 `/pii/<PII>/pdfft`，被 ScienceDirect 以 403 “There was a problem providing the content you requested” 拒绝，又被当成 IP 封锁；改为先等 linkinghub 跳到文章页、在点 PDF 按钮前用文章页自带的 `pdfft?md5=…` 链接；能读到内容的 403 不算封锁；命令传学校名。
- 仍下不到：文章页（上午 app 刚下到的 `j.jallcom.2025.179147`）15 秒内没有 View PDF。推测（未验证）：app 的引擎每家出版商一个资料目录（`~/.litloop/cache/publisher_profile_<出版商>`），用户登录后保存登录状态、下次导入（上午日志 “imported 322 cookies”）；publisher-batch 用共享的 `~/.litloop/browser_profiles/publisher`，看不到那份登录状态。即在 Elsevier 看来校园网 IP 本身可能不带权限。另：先挑的 `j.anucene.2025.111783`（Annals of Nuclear Energy）可能学校没订，不适合做验收。
- 用户决定（2026-10-19）：不给它补登录状态；记进 TODO，之后把这条路去掉，改用 app 在用的下载引擎。app 不经过这里。

## 2026-10-19：DeepSeek 验收 7–8：几篇轮流用的浏览器标为“共享”

- 问题：Sci-Hub 线程池的工作线程复用自己的浏览器，登记时记的是第一次用它的那篇；跳过那篇会把下一篇正在用的浏览器关掉，跳过下一篇又关不掉。出版商批量那组共用的窗口、大批量学校通道 fetcher 的浏览器、补充材料线程池的浏览器同理。
- 用户同意（2026-10-19）：这类浏览器登记为 `browser_backend.SHARED`（`with shared():`）。跳过或结束某一篇不关它，只让那一篇停下；取消整个任务（不带所属）照常全关，退出时由各自的收尾关闭。
- 只用在真正复用的地方：`scihub._submit`（任务仍带所属文献，已结束的那篇不许再开浏览器）、`publisher_batch._launch_context`、`pipeline` 的 `_inst_fetch_chunk` 和 `_si_one`。单篇下载里各来源的线程每篇新开，浏览器只属于这一篇，照旧按篇关（2026-10-19 实测：跳过后它开的无界面浏览器马上被关掉）。

## 2026-10-19：DeepSeek 验收 3–5：失败原因选得准、重试不串、大批量也有原因

- 3：`DownloadAttempt` 记下这一篇所有通道的浏览器错误，`last_error` 取其中按 `_FAILURE_ORDER` 最说明问题的一条（不再是最后失败的那条）；`pick_failure` 在“尝试经过”里有更说明问题的失败时，不再用结果自带的原因。
- 4：`_try_source` 开始时就记下自己属于哪一次下载，结束时只写回那一次；那一次已结束（换成了重试）的，结果按晚到处理、文件删掉。
- 5：`_batch_download_impl(keep_attempts=True)` 给 app 的下载任务用，MCP 工具照旧去掉 `attempts`；任务的失败原因一律经 `pick_failure`。

## 2026-10-19：出版商官网：先看页面说什么，再决定等不等

- 下载验收（2026-10-19，Springer 书章，北航没订）：章节页 11:46:18 就出来了，程序固定找 PDF 链接 20 秒、刷新、再找 10 秒；登录后又来一遍；共约 80 秒白等。页面明明写着 “Access this chapter / Log in via an institution”。用户确认：同一句话登录前只说明还没登录，登录后才说明学校没订。
- 改为（`_publisher_strategies_core._wait_for_pdf_link`）：页面请求停下（最多 10 秒）后先看一眼：有 PDF 链接或 View/Download PDF 按钮就下；在卖这篇或要求登录，3 秒后再确认一次，仍是这样就不等了（登录前去登录，登录后判“学校没有订阅”）；两样都没有（ScienceDirect 权限晚到的那种），照旧找 18 秒、刷新、再找 8 秒。
- 页面读法（`_page_access`，DeepSeek 验收第 2 条）：只读文章主体（`main` / `article`），去掉侧栏、推荐、导航、Cookie 横幅；有 View/Download PDF 就不算没权限；“在卖”要么是明确说法（Buy article / Buy chapter / Purchase PDF / You do not have access 等），要么购买字样和价格同时出现；不再单认 “get access”（“Get access through your institution” 在有权限的页面也有）。“学校没有订阅”的记录过期时从表里删掉。
- 同批：DeepSeek 验收第 1 条（Elsevier 异步 PDF 捕获 3 元组）、第 6 条（`main.py publisher-batch` 报数）、第 9 条（Unpaywall 不再算付费墙）、第 10 条（学校登录窗口始终可见）、第 11 条（测试不联网）；下载页跳过 / 取消立即有反馈；排队文案如实说明有没有查 Sci-Hub。

## 2026-10-19：下载页「粘贴 DOI」

- 用户要求（2026-10-19）：下载页原来只能从筛选会话里“选中下载”的文献生成待下载列表，不在筛选里的文献没法下。
- `identifiers.extract_identifiers(text)`：一行里可以有多个；认 DOI（裸的、`doi:`、doi.org 链接、出版商链接里带的 DOI，去掉结尾的标点和 `/pdf`、`.pdf` 等）、arXiv 链接、`arXiv:` 编号、单独一行的 arXiv 编号；arXiv 统一成 `10.48550/arxiv.<编号>`（下载任务视为同一篇）；去重，保留第一次出现；认不出的行原样返回。只有 PII 的 ScienceDirect 链接认不出（没有 DOI）。
- `POST /api/downloads/parse`：返回认出的文献（一次最多 2000 篇，自定值）、认不出的行（显示前 50 行）、以前任务已下载过的。下载页「下载队列」旁「粘贴 DOI」展开输入框，停顿 0.3 秒解析一次，命名后「开始下载 N 篇」。测试 `tests/test_paste_list.py`。

## 2026-10-18：合并两套出版商下载模块（评审 1）

- 逐个函数比对：根目录 `publisher_batch.py`（3081 行）是较新的一份，多了页面池、IP 封锁检测、Wiley 登录入口、登录 Cookie 交接等；`institutional/` 版（2460 行）独有的是学校登录相关的修复。
- 并进根目录的 6 处：任意学校的登录页都认作“用户在填”（`_is_school_login_host`，原来只认清华，别的学校会在用户输密码时继续自动点机构登录）；登录等待时报告心跳（`_user_waiting`）；走过学校 IdP 后回到文章页仍未登录，判为没有订阅（`not_entitled_after_login`）；SSO 入口不把页内锚点当入口；ACS 登录页标题认 “Sign In”；Optica 配置。Elsevier 机构入口那段 JS 根目录版更新（只收匹配到的入口），保留根目录版。
- 所有调用方（单篇下载的出版商兜底、`main.py` 的 publisher-batch、`instsci_bridge`）改用根目录版；`institutional/publisher_batch.py`、`publisher_profiles.py` 改为转发到根目录（`institutional/` 里其他模块仍按相对路径导入它们）；机构配方说明移到根目录 `publisher_profiles.py`。
- 两边都经 `browser_backend` 登记浏览器，归属与关闭不受影响。测试 `tests/test_publisher_batch_merge.py`。待真实单篇、批量各下一次验收。

## 2026-10-18：代码评审改进（第一轮，DeepSeek 通读代码）

TODO 里各项只留一句；这里是做法和验证。复核意见见下方「复核 1–3」。

- [x] **常量漂移 + README 检索源表述**（2026-10-18 完成）（评审 13、7，2026-10-18 已派 Antigravity）：User-Agent 统一为 `network.user_agent()`，版本取 `__version__`；删掉 `main.py` 里写死的 `D:\Projects\active\scansci-find`；发布检查扫写死的用户路径和散落的 UA；README 的“三个数据源”改成实际（有 OpenAlex Key 只用 OpenAlex，没 Key 用 Crossref，Semantic Scholar 要环境变量）。（提交 c14c745）
- [x] **降级检索质量断层**（评审 2；2026-10-18 完成：整理步骤抽成 `search._tidy`，引擎缺失和引擎出错两条退路都经过它；`tests/test_search_fallback_tidy.py` 在旧代码上失败、新代码上通过）：没装发现引擎或引擎出错时 `search_papers` 只按 DOI 去重，不分相关档、不去离题标题、不按标题去重。把后处理抽成一个函数，两条路径都过；验收：固定 10 组查询离线比对有无引擎时前 10 条的档位分布。（提交 493fd4e）
- [x] **下载状态显式化**（评审 3，最该提前；2026-10-18 用户同意设计，分四步：① 先写测试锁住四条规则；② 引入 `DownloadAttempt` 与登记表，旧全局变量改为从它读取；③ 取消、跳过、等用户、浏览器归属改用它，删旧全局变量；④ 每篇带 `attempts` 与 `error_text`，app 下载页失败行可展开。不在范围：放开一次一个任务。① 已完成：`tests/test_download_invariants.py`——跳过 5 秒内停下（含登录检查中）、结束后的晚到结果丢弃、取消不影响之后的下载、一篇的浏览器错误不带到另一篇；顺带修：开始下载前查元数据（联网，最长约 10 秒）期间被跳过的，查完即返回，不再进第一阶段。② 已完成：`sources/attempt.py` 的 `DownloadAttempt`（取消代号、等用户心跳、每个来源的步骤记录：路线、来源、秒数、结果、失败类型和原因）与登记表；浏览器登记时记下所属文献（`browser_backend.OWNER`），跳过、结束、第一阶段收尾、看门狗都只关这一篇自己的浏览器，去掉“只有一篇在下才关”的判断。③ 已完成：在途集合 `_INFLIGHT` 和心跳表 `_USER_WAIT` 删除，改读登记表里的 `DownloadAttempt`；`_cancelled()` 按这篇自己记下的取消代号判断。保留三样且各有其职：`_SETTLED`（下载返回之后，晚到的来源仍要知道这篇已结束）、`_SKIPPED`（还没开始就被跳过的文献，任务开始时清空）、`_CANCEL_GEN`（任务级的取消代号）。④ 已完成：每篇结果带 `attempts`（每个来源的路线、秒数、结果、失败原因）；下载任务每篇记 `attempts`（去掉不到 1 秒的接口查询）和最说明问题的失败原因（`error_text.pick_failure`：没有订阅 > 学校登录未完成 > 人机验证 > 打不开 > 超时 > 付费墙 > 没找到，不再是笼统的“所有来源都失败”）；app 下载页失败行下有「尝试经过」可展开。待用真实失败验收（学校没订、超时、人机验证各一））：`_CANCEL_GEN`、`_SKIPPED`、`_SETTLED`、`_USER_WAIT`、`_SOURCE_TLS` 是进程级 / 线程局部的隐式状态，`download_jobs` 因此只能一次一个任务。不重写引擎，收进 `DownloadAttempt`（doi、代、取消标志、浏览器归属），全局只留注册表；把“成功后不再开浏览器、晚到结果丢弃、取消后新任务不受影响”写成测试。昨晚两个 bug（取消后任务仍是 running；上一篇的错误跑到下一篇）都出在这里。下载实测告一段落后做。（提交 3c4f4e6、e247927、3ec69de、58acdbe）
- [x] **CI 加前端和 Rust 检查**（评审 10；2026-10-18：CI 新增 `app` 任务（Windows）：`npm ci`、`npm run build`（含 tsc）、`npm run lint:copy`、`cargo check`；本地 cargo check 通过。ruff 未加）：现在只跑 pytest；加 `npm ci && npx tsc --noEmit` 和 `cargo check`，可选 ruff（只查不格式化），先不上 mypy。（提交 789a4dd）
- [x] **app 与后端类型对齐**（评审 9；2026-10-18：`Summary` 补 9 个字段；`tests/test_app_types.py` 用后端实际写出的深度检索摘要对比 `api.ts` 的字段，缺了就失败。重启后补跑全量测试 756 个通过，GitHub CI 的新 app 任务与 9 组 Python 测试均通过）：`app/src/lib/api.ts` 的 `Summary` 缺 `remaining_estimate`、`coverage`、`ranked_by`、`rounds`；从 Python 响应模型生成 JSON Schema → TS 类型，CI 比对，和 APP_DATA.md / `SCHEMA` 版本一起兜住。（提交 7ee60c4）
- [x] **app→Agent 协议**（评审 11；2026-10-18：会话 ID 只从 `litloop_screening` / `litloop_deep_search` 的结果里取，先按 JSON 解析（按 tool_use_id 对上工具名）；`agent_idle_minutes`（15 分钟）没有输出就停止并记为失败；`_CANCELLED` 在结束时清理；内部字段不写进记录文件）：`agent_runner` 用正则从 `tool_result` 抓 session、依赖 stream-json 形状、无超时、`_CANCELLED` 不清理；改为 `litloop_screening(save)` 返回机器可读的 `session`，加无输出心跳超时，退出时清理。（提交 b542c71）

## 2026-10-18：复核 1–3、8——失败原因说清、不串到别的文献、“学校没有订阅”判得准

DeepSeek Harness 复核评审修改时指出、已复现：
- 最常见的三种失败（`no PDF found`、Cloudflare、页面上没有 PDF 链接）在 app 里都显示“出现意外错误”；浏览器通道失败时返回 None，`attempts` 里这一步没有原因。改：`error_text` 补规则（学校登录没有完成、人机验证没有通过、打不开出版商网页、浏览器无法启动、页面上没有 PDF 链接、正在另一个任务里下载、arXiv 没有 PDF、DOI 无效），`raw_for(error_type, action)` 把浏览器策略报的错误类型翻成原文；`_try_source` 结束时把本线程的错误写进这一步；不认识的原因仍按 `docs/UI_COPY.md` 第 7 节用通用句“出现意外错误”、原文放悬停提示（评审建议改成别的说法，与文案规范冲突，不改）。测试用引擎真实写出的原因参数化（`tests/test_failure_reasons.py`）。
- 下载线程自己不跑浏览器策略，`get_last_error()` 回退到进程级的“最后一个错误”，A 篇的付费墙会成为 B 篇的失败原因。改：去掉进程级回退，`get_last_error()` 只读本线程；每篇的最后一个浏览器错误存进 `DownloadAttempt.last_error`，最终原因和下一步建议从这里读。新测试两篇同时下载，在旧代码上失败。
- 官网机构登录走完后，任何失败都记成“学校没有订阅”，用一次就丢。改：只有登录后页面仍在卖这篇（Buy article / Buy chapter / Get access / You do not have access 等，不含 “access through your institution”，它在有权限的页面上也有）才记；记下的保留 6 小时（`NO_ACCESS_HOURS`，自定值）或到这篇下载成功；登录后没下到、又没有缺订阅迹象的，记为“页面上没有 PDF 链接”，照常走学校通道；不走学校通道的下载（`_institutional=False`）不受这条影响。

## 2026-10-18：停止规则校准开始攒数据（评审 8）

- 深度检索每次出批前，把停止规则的判断（`rule`：cap / knee / few_useful / 空）、剩余估计（`estimate`、`next_batch`、`decay`）和当时已评、高相关的篇数记进候选池文件的 `stop_checks`；同一已评篇数只留最新一条。
- `scripts/stop_calibration.py` 汇总所有会话：每个停止点之后又找到几篇高相关，和估计比。没有 `stop_checks` 的旧会话按已出的批次回放规则。只读，不改会话。
- 现状：回放旧会话只有 2 个停止点（PDC 两次实跑，120、150 篇处，估计还有 3、2 篇），而两次都停在那里，“之后又找到”是 0，只是下限，说明不了估计准不准。要拿到真实数据得读过停止点：评测工具加 `--past-stop`，建议停止后照样读到 `--max`（花 OpenAlex 积分，没有跑）。
- 攒到十几个停止点再调 1/6 拐点和外推，现在不改规则。

## 2026-10-18：排序增量计算（评审 6）

- 先量了耗时：评审说“每轮排序 30–55 秒”，但这个数字是每轮记录里的 `rank_seconds`，里面包括补摘要（预算 30–90 秒）、本批补摘要和期刊分区。用已保存的候选池单独计时，排序本身：1803 篇约 1.6 秒，7309 篇约 6 秒；只有 10-16 那次按“或”爆到 52668 篇的池子要约 80 秒（检索词匹配 52 秒、特征 14 秒、模型 16 秒）。1803 篇的池子每轮同样记了 30–53 秒，所以大头是补摘要。
- 改动：每篇文章的检索词命中数和分词结果按“标题 + 摘要 + 检索词”缓存在内存里（每个会话一份，最多留 4 个会话；服务重启后重算），只重新计算新加入或摘要有变化的文章。TF-IDF 的文档频率和模型训练仍每轮全算，因为它们随整个候选池变化。
- 验证：在 7309 篇和 52668 篇两个真实候选池上，模拟下一轮（补上 30 篇摘要、加 1 篇新文章），有缓存与没有缓存的命中数、分数、排名完全相同；检索词匹配 2.8 → 0.06 秒、30 → 0.15 秒，模型排序 2.1 → 0.9 秒、6.4 → 2.1 秒。测试 `test_cached_ranking_matches_a_fresh_one_and_rematches_only_changed_papers`。
- 结论：正常大小的池子每轮省 3–5 秒；要明显提速得从补摘要下手（TODO「阶段 2 剩余：速度」）。

## 2026-10-18：新文献下载重测

- 重测进展（2026-10-17 22:58–23:09，17 篇，用户在第 5 篇取消）：查 OA 链接 2.5 秒、开放获取一轮 19.7 秒（0/2）、Sci-Hub 全部按年份跳过；jmst 18.8 秒、compositesa 38.2 秒、jeurceramsoc 135.3 秒均由 Elsevier 官网浏览器下到；addma.2024.104239 失败 266 秒——用户在三条路上都登录到了带“View PDF”的文章页却没下到。查明并修复（2026-10-18）：① Elsevier 官网浏览器 0.0 秒就放弃、不写日志：新开的竞速线程读到了上一篇留下的全局错误（paywall），跳过了 ScienceDirect；改为每个来源开始前清掉本线程的错误。② WebVPN 浏览器经联合登录到了 WebVPN 外的 ScienceDirect 文章页，没找到 PDF 链接后又去开 WebVPN 包装的 PDF 地址，被弹回首页；改为在 VPN 外就开出版商自己的地址，找链接时也认“View PDF / Download PDF”按钮文字，找不到时把页面上像 PDF 的链接写进日志。`find_page_pdf_link` 里的 `page.wait_for_timeout` 也换成 `time.sleep`。待查：CARSI 搜学校时报“Execution context was destroyed”就整条放弃；取消后任务文件仍是 running（13 篇停在等待中）。
- 重测 14 篇（2026-10-18 12:09–12:50，新代码）：2444 秒，成功 11 篇。addma（昨晚失败）26.7 秒由 Elsevier 官网下到，证实“上一篇的错误跑到下一篇”的修复有效。发现的问题按此顺序改：① SSRN 1001 秒：第一阶段的通用官网浏览器卡了 961 秒，第一阶段结束后仍占着唯一的浏览器名额，WebVPN 排队 697 秒，看门狗只关这一步自己开的浏览器（关了 0 个）；② ceramint 134.7 秒：ScienceDirect 的 View PDF 按钮在 15 秒找链接窗口后才出现，转去点机构登录白等约 1.5 分钟；③ Springer 章节 360 秒：官网机构登录成功仍无权限，又去走学校通道、弹 WebVPN 登录（学校没订，WebVPN 结果相同）；④ 开放获取一轮漏掉 OA：Wiley 兜底拼成 `pdfdirect/pdfdirect`，MDPI 没拿到，IOP 会议论文集（全 OA）用 228 秒；⑤ 进度提示不跟实际：“已找到 PDF”时实际在等 Cloudflare 验证，也没提醒用户。①–⑤ 已修（2026-10-18）：① 第一阶段结束、进入学校通道前关掉它开的浏览器，让出唯一的名额；② 官网可见窗口找 PDF 链接前先等网络请求停下（10 秒），找 20 秒，没找到刷新一次再找 10 秒，之后才去点机构登录；③ 官网用学校身份登录成功仍无全文时记下（`LOGIN_NO_ACCESS`），不再走学校通道，失败原因“学校没有订阅”，设置 `school_routes_after_publisher_login`（默认 false）；④ 浏览器兜底拼地址时先匹配最长前缀（`/doi/pdfdirect/` 被截成 `pdfdirect/…`）；MDPI 缩写表补 `ma → materials`、`nano → nanomaterials`（实测原地址 404、新地址 PDF）；IOP 会议论文集直连返回网页（有反爬），只能走浏览器，228 秒花在哪待下次日志（这轮完整日志被重启覆盖）；⑤ “已找到 PDF”改为“找到 PDF 链接，正在打开”，PDF 被拒、转可见窗口时更新进度；点机构登录后遇到人机验证时按“验证”提醒用户并一直等（不再 30 秒后放弃）。另修：SciOpen（10.26599，含 JAC）直链 `sciopen.com/local/article_pdf/<DOI 大写>.pdf`、页面链接认 `/article_pdf/`；跳过后登录状态检查结束即返回，不再进学校通道。

## 2026-10-17：下载流程与 app 的决定和实测

**2026-10-17 用户决定的下一步（按此顺序）**
1. [x]（2026-10-17：`sources.institutional_download` 是单篇下载的第二阶段——先修复学校会话，再走 WebVPN / CARSI / EZProxy / InstSci；批量车道把前两道没拿到的（开放获取除外）逐篇交给它，会话只修复一次；“跳过出版商官网”已撤回。待真实实测）批量下载与单篇下载一样完整：查明 app 下载问题的根源是批量车道调度（≥3 篇）——灰色车道调 `download(_institutional=False)`，机构车道又分不到文献，所以批量下载从不走学校通道、也不做 WebVPN 会话自愈；Agent 以前多是单篇下载（带第二阶段学校通道），所以没暴露。撤掉“出口被拒就跳过出版商官网浏览器”（第一次实测那篇正是官网浏览器 + 用户 Chrome cookie 下到的），只保留“无法通过的验证页立即放弃”。
1b. [~] 下载流程（2026-10-17 用户定；小批量已实现：`pipeline.run_scihub_then_single`，`batch_small_max` 30、`batch_small_workers` 1，1–2 篇的任务也走它；WebVPN 按设置开关加入学校通道——查明单篇下载默认 `use_vpnsci=False`、WebVPN 从未加入；会话修复加锁只弹一个登录窗口；Cloudflare“无法运行”在出版商浏览器和 CARSI 浏览器的等待循环里也立即放弃。大清单分队列未做）：单篇快、批量慢的原因是车道串行（每道车道等整批走完）加上固定等待（竞速 20 s + 迟到 180 s、Sci-Hub 45 s、冷却 60 s），车道本是为几百上千篇设计的。改为：
   - 小批量（≤30 篇，配置项）：第一轮所有文献并发只走 Sci-Hub（纯 HTTP 解 Altcha，不开浏览器；设置里关了 Sci-Hub 则跳过）；没拿到的第二轮逐篇按单篇下载的完整流程（含学校通道），一次一篇（2026-10-17 用户同意：第二轮都要用浏览器，而浏览器只有一个，3 篇并发时排队耗掉各自的竞速时间；实测同类 Elsevier 官网浏览器单篇约 25 秒，与 10-12 的 22–49 秒一致），学校登录加锁、只弹一个窗口；每篇下完立即显示。
   - 第五次实测（2026-10-17，7 篇，3 篇并发的旧设置，约 16.5 分钟，6 篇成功）：Sci-Hub 一轮 3 分钟内拿到 3 篇；第二轮 Elsevier 官网浏览器、RSC 浏览器、CARSI 浏览器各 1 篇。唯一失败的 CRC 电子书（10.1201/9781003075837）学校其实有权限：WebVPN 找到了 T&F 的下载链接 `api.taylorfrancis.com/content/books/mono/download?...type=googlepdf`，但“像不像 PDF 链接”的检查不认这种地址，悄悄丢掉了；日志里的“No valid session”是 WebVPN 步骤结尾的固定提示，与会话无关。修复后同一路径实测 30 秒下到 3.2 MB。另一个耗时点：susmat 已由 CARSI 下到，另一路 CARSI 还在“等你登录 CAS”的循环里（最多 5 分钟），占着唯一的浏览器。修复：等待用户的循环每次检查文献是否已下完，下完就退出（`SourceWaived`，不计为来源失败，也不弹提示）。WebVPN 的下载步骤失败时写明原因（不像 PDF 链接 / HTTP 状态码 / 返回的不是 PDF）。用户决定保留 WebVPN。
   - 第六次实测（2026-10-17，8 篇，逐篇；用户在约 17 分钟、下到 2 篇时停止）：Sci-Hub 一轮 3.5 分钟拿到 ACS、Springer 两篇。修复：① 第一轮之前加“开放获取”一轮，复用车道的 HTTP 快速通道（已知 OA 链接、MDPI CDN、Elsevier API），MDPI 等 OA 文献不再排在 Sci-Hub 和逐篇后面，下到的文件写进 DOI 索引并改名（车道的快速通道原先不写索引，app 看不到）；② T&F / CRC / Routledge 整本书：编著书（books/edit）页面上没有整本下载链接，但 `api.taylorfrancis.com/content/books/{mono|edit}/download?...&type=googlepdf` 通过 WebVPN 能直接拿到 PDF，按 DOI 拼出；单章用同样写法返回网页，未解决；③ SAGE 中国镜像（sage.cnpereading.com，国内网络下 DOI 跳到这里）：PDF 按钮没有链接，真实地址 `/storage/.../<DOI 的 / 换成 _>.pdf` 在页面数据里，不登录也能下（实测 7.5 MB）；原来判为“页面上没有 PDF 链接”，又走 CARSI 让用户登录，自动化浏览器打开 `ds.carsi.edu.cn` 超时（Python 访问 0.3 秒正常，待查是浏览器线路还是拼出的登录地址不对）。另见：单篇下载里浏览器一路失败后仍等其他来源迟到结果最多 300 秒才进学校通道，SAGE 这篇在这里多等了约 2 分钟。
   - 取消只停正在下的那篇、逐篇轮里后面的文献照样开始（d67dfae 修复：任务开始时记下取消代号，变了就跳过没开始的文献）。
   - 用户问为什么这么难（2026-10-17）：根本原因是 LitLoop 的出口不是学校的，订阅文献只能走浏览器 + 登录的 CARSI / WebVPN；其次失败一篇要等满竞速和迟到结果（最多 300 秒）才进学校通道。待用户确认：不开代理时普通浏览器能否直接看 ScienceDirect 订阅全文——能则改路由让 LitLoop 走校园网出口；不能则出口不被认时订阅文献先走 WebVPN 的 HTTP（CRC 书 30 秒），浏览器一路明确失败后不再等迟到结果。
   - **更正（2026-10-17）：出口是学校认可的。** 用户确认：不开代理时普通浏览器的出口 IP 与 LitLoop 相同（219.143.23.107），ScienceDirect 页面显示学校名称。LitLoop 自己的浏览器（`litloop-chrome.exe`）也是这个出口；用同一出口实测 Elsevier 订阅论文浏览器下载 19 秒成功，而 Elsevier API 同时返回 403。结论：API 的 403“Requestor configuration settings insufficient”只说明 Key 没有全文权限，与出口无关。据此撤掉 `egress.py`（API 403 后一小时内学校通道跳过出版商官网）；网络检测的「出版商权限」改为「Elsevier 全文接口」，Key 没有全文权限时只提示、不判失败，也不再说出口不被认可。之前“出口是运营商线路、出版商不认”的判断作废。
   - 等用户操作的“心跳”补全（2026-10-17）：原来只有 CARSI 浏览器等 CAS、出版商官网等机构登录 / 人机验证、批量分组登录会报告“在等用户”；补上 WebVPN 浏览器遇到学校登录页时的等待、`browser_login` 的登录窗口（CARSI 另一条登录路线、EZProxy 都走它）。下载页“请在浏览器中登录”的提示旁加「跳过这篇」（`sources.skip_download`，只停这一篇，状态为“已跳过”，任务结束后可重试）；跳过或取消后不再进学校通道。下一步（待用户同意）：没有窗口在等用户时，迟到等待从 180 / 300 秒缩到 15–30 秒；某条途径已明确失败时不再为它等。
   - 单篇下载顺序重排（2026-10-17 用户定）：① 学校通道不再并发，按 `institutional_order` 逐个尝试：WebVPN 直接下载（保存的登录状态，不开浏览器）→ WebVPN 浏览器 → CARSI → EZProxy，第一个成功就停，同一时间最多一个窗口等用户；InstSci 桥（开放获取、Elsevier API、CARSI、官网、WebVPN 全部重复一遍，还会自己弹登录）不再参与；WebVPN 按设置开关，不再要求调用方显式打开。② 出版商官网全部在第一阶段试：没有专门官网浏览器的订阅出版商（PNAS、Optica、World Scientific、未收录的出版商）用通用官网浏览器；开放获取出版商不用。③ 迟到等待：还有浏览器途径在工作（开页面、走向登录页）时最多等 `race_grace_browser_seconds`（180），都结束后只等 `race_grace_seconds`（15）；有窗口在等用户时照旧等用户。原来固定 180 / 300 秒。④ 第一轮 Sci-Hub 只用 HTTP（`_scihub_http_only`），不占唯一的浏览器名额，真正并行；需要浏览器的留到第二轮。另：测试默认使用临时设置文件（conftest `_isolated_config`）——此前有测试读到用户真实设置，改动后真的打开了 WebVPN 浏览器查假 DOI；隔离后全量测试从 4 分钟降到 76 秒。
   - 第七次实测（2026-10-17 20:26，重试复测（三）没下到的 6 篇，新顺序）：MDPI 开放获取一轮 5 秒；Elsevier 由 Sci-Hub 下到；SAGE 中国镜像从页面数据取到 PDF；CRC 整本书约 3 分钟走完全部途径（旧代码约 9 分钟）仍失败；Routledge 章节、Wiley 由用户跳过。据此修改：① 用户要求不用 Elsevier API 下载全文（Key 没有全文权限）：新设置 `elsevier_api_fulltext`（用户已关），API 返回 403“Requestor configuration settings insufficient”后按 Key 的哈希记 30 天不再请求全文（`elsevier_no_fulltext.json`）；② 用户要求 Sci-Hub 走代理：新设置 `scihub_via_proxy`（用户已开），Sci-Hub、LibGen 的 HTTP 请求和浏览器都经 `host_proxy_url`，代理端口没开时直连；设置页「网络」加「代理软件地址」；③ 超时或连不上的 Sci-Hub 镜像标为不可达，10 分钟内跳过（sci-hub.mksa.top 现在跳到一个不响应的网站，每篇白等 15–45 秒）；Sci-Hub 说“没收录”记一小时，第二轮不再查；④ T&F 整本书：DOI 没解析出 T&F 地址时，从 WebVPN 返回的书页地址（`/books/edit/`）拼下载地址；⑤ 未知出版商的进度显示“正在打开出版商官网”，不再显示 Unknown；第一阶段文案改为“正在查找免费全文和出版商官网”；⑥ 出版商官网只在真正到了登录页时才提示用户（原来点机构登录没到登录页也提示）；点机构登录回到了文章页（Wiley，学校 IP 已有权限）时直接在文章页找 PDF，不再判失败；⑦ CARSI 浏览器文章页没加载出来（chrome-error）时不再要求登录；⑧ 逐篇下载每篇一出结果就在 app 里显示完成 / 失败（原来整批结束才写），“正在处理”跟着切换；下载中每篇未完成的文献都有「跳过」，排队中的轮到时跳过；⑨ 测试默认用临时设置文件（此前一个测试读到真实设置开了 WebVPN 浏览器）。Wiley 经 WebVPN 会被 Cloudflare 拦（403 / 请稍候），对 Wiley 只能靠第一阶段的学校 IP 官网。
   - 第八次实测（2026-10-17 20:50，重试三篇难例）：CRC 整本书经 WebVPN 直接下载拿到（第一阶段打开 T&F 官网白耗约 75 秒：T&F 服务器从这里每次响应约 12 秒，学校 IP 直连整本书下载地址 403）；Wiley 在用户点了人机验证后从文章页抓到 PDF；Routledge 章节失败（T&F 不提供单章 PDF）。据此：T&F 章节改为下载所在整本书（用户选的 A），文件名加“（整本书）”，下载页写明本章页码；官网和 CARSI 遇到 Cloudflare 验证时提醒用户并最多等 5 分钟（原来不提醒、只等 1 分钟）；持久化浏览器不再弹“要恢复页面吗”；Sci-Hub 进度改为“Sci-Hub 有下载链接，正在核对”（曾拿到占位文件却显示已找到）；下载页的打开、跳过改为带提示的图标按钮，跳过只在鼠标移到该行时出现。待用户确认：T&F 书（10.1201、10.4324）第一阶段不开官网，直接进学校通道。
   - 界面字体与按钮（2026-10-17 用户选 C，主题色保持北航蓝 #004CD8、需要用户操作的提示用琥珀黄）：中文改用随 app 打包的思源黑体（`@fontsource-variable/noto-sans-sc` 5.3.0，OFL，按字符范围分片按需加载，共 4.6 MB），英文仍是 Geist；小字 12.5px；按钮统一 32px 高、13–13.5px；圆角 8px；评分选中用主题蓝并去掉按钮里的快捷键数字；筛选页顶部标题单行省略。
   - 测试隔离（2026-10-17）：测试改用独立的临时数据目录（conftest 在导入 litloop 之前设 `LITLOOP_DATA_DIR`）。此前测试把进度文件写进用户的 `~/.litloop/progress`，用户正在运行的 app 读到了测试里的“请完成人机验证”提示。
   - Sci-Hub 一轮慢（2026-10-17 实测 20 篇老文献）：所有文献的镜像请求共用 3 个线程（本为限制浏览器数），4 篇 × 3 个镜像排队，输掉的备用镜像还占着线程等 30 秒超时，备用镜像 45 秒期限又把排队时间算进去，日志满是“backup domains timed out”。改为纯 HTTP 时用单独的 12 线程池（`scihub_http_workers`），第一轮同时查 6 篇（`scihub_round_workers`）。镜像经代理 2–5 秒可达，sci-hub.mksa.top 直连超时、经代理正常。用户指出老文献多数 Sci-Hub 有，另建「下载测试 · 新文献（2024–2026，20 篇）」测出版商官网和学校通道。
   - Sci-Hub 测速（2026-10-17 用户定“谁快用谁”）：实测经代理 sci.bban.top 传 PDF 56 KB/s、直连 175 KB/s，一轮的时间大多花在传 PDF 上。新设置 `scihub_route`（直连 / 只走代理 / 谁快用谁，替代设置页的 `scihub_via_proxy`，旧值仍认）；选“谁快用谁”时，Sci-Hub 一轮之前用一篇已知文献（`scihub_speedtest_doi`）在前 5 个镜像 × 两条线路上同时走完整流程（打开、解验证、取链接、下 PDF，40 秒为限），最快的镜像排第一、整轮用它的线路；结果记一小时（`scihub_route.json`），所选镜像连续失败 3 次作废、下批重测（`sources/scihub_speed.py`）。第一轮同时查的篇数 6 → 10（`scihub_round_workers`，自定值）。同样 20 篇老文献：237 秒 14 篇 → 137 秒 16 篇（测速选中 sci-hub.vg 直连，125 KB/s，单篇 8.5 秒）；最慢的一篇是 MDPI 开放获取，正式流程里在开放获取一轮就拿到。日志加时间戳，用于查 about:blank 久等。
   - 第九次实测（2026-10-17 22:20，新文献 20 篇；下到 3 篇后第三篇卡住、用户取消，剩 17 篇待重测）：开放获取一轮 110 秒（查 OA 链接加一篇 Wiley 用浏览器兜底等了 30 秒超时）；测速本该几秒，却等满 40 秒（sci-hub.bz 连不上），收尾时 Windows 删临时目录报“文件被占用”，结果整个作废、仍用默认线路。修复：所有镜像同时起跑，第一个下完的就是最快的，拿到即停；输掉的在后台下完再删临时目录。用户要求全测时每段都记时间：日志加 `[timing]` 行——查 OA 链接、开放获取一轮、测速、Sci-Hub 一轮、逐篇每篇、整张清单；单篇里每个来源的耗时、等浏览器名额的时间、第一阶段、会话检查、学校通道逐步。Sci-Hub 一轮 106 秒 0 篇（这批 2024–2026 的文献 Sci-Hub 都没收录）→ 用户定：2024 年及以后发表的文献自动跳过 Sci-Hub（`scihub_skip_from_year`，默认 2024，设置页可改；年份取自 app 文献列表或 DOI 里的年份，不知年份的照查；SciBban 是 Sci-Hub 镜像，一并跳过，LibGen 保留）。第三篇 jmst.2024.02.008 在学校通道「WebVPN 浏览器」卡了 10 分钟以上：线程栈显示下载线程在等浏览器回一条指令；单独重放这一步（记下每次跳转）看到 ScienceDirect 经 WebVPN 打开文章后 302 到 WebVPN 外的 auth.elsevier.com 机构登录，再经学校 IdP 回到 ScienceDirect 首页（不是文章），全程走直连，其间 id.elsevier.com 引用的 unpkg.com 脚本连接超时；重放时没有卡死，app 里卡死的那个调用未能定位（py-spy 看不到 greenlet 里的栈）。修复：① 学校通道每一步加看门狗，`institutional_step_seconds`（240 秒，自定值）内没结果就关掉这一步开的浏览器，卡住的调用随之报错，进入下一条通道；用户正在登录（心跳新鲜）时顺延；② WebVPN 浏览器被出版商带出 WebVPN（既不是学校域名、也不是学校登录页）时直接放弃这条通道——那是官网通道，第一阶段已试过。用户点「取消下载」后取消日志写着关掉了 2 个浏览器，卡住的调用随之报错，查明是 `wait_page_settled` 里的 `page.wait_for_timeout(1000)`——停在加载中的页面上它不返回（改为 `time.sleep`）；但之后 `browser.close()` 又在已断的驱动上空转（线程栈 active+gil，app 一直显示加载中）：patchright 的同步等待在驱动断开后只会原地空转。修复：同步等待发现驱动已断就报错退出（`browser_backend._guard_dead_driver`）；被强制关掉的浏览器不再调用 close。测试 `test_dead_driver`：修复前 60 秒超时，修复后 2.4 秒。
   - 大清单（>30 篇）：先摸底分组（开放获取 / Sci-Hub 有 / 需学校权限，后者按出版商细分），app 里分成几个队列，每个队列写明怎么下（如“连接校园网或登录 WebVPN 后下载”），用户逐个队列点下载。
2. [x]（2026-10-17：`screening.history` / `GET /api/history`，筛选页右上角「历史」；按问题分组、每次检索的已评 / 高 / 中 / 已选，展开看编号的最终清单，导出 BibTeX / RIS / DOI 列表到 `<保存位置>/exports`（`export.py`，只用记录、不联网），一键加入下载。另：下载队列跨会话去重、arXiv 编号与 arXiv DOI 视为同一篇、队列和下载详情加编号）筛选历史：会话列表，每个会话最终选中的论文清单，可导出（BibTeX / RIS / DOI 列表）、加入下载、推送 Zotero。
3. 在 app 里发起检索：用户选“像对话一样交给 Agent”——app 后台以无界面模式调起 Claude Code（`claude -p`，本机 2.1.239，litloop 与 zotero 的 MCP 已连），把表单拼成指令；表单有问题和筛选标准、年份、期刊分区、种子（DOI 或 Zotero 分类）、模式（快速 / 深度）与规模（每批篇数、最多读多少）。Agent 命令做成配置项，耗用户的 Claude 额度；app 显示 Agent 的进度和每步动作。

（2026-10-17 更新）

0. ~~重启 Claude~~、~~验证两项 10-16 的检索改动~~（2026-10-17 完成，结果见上方稀土测试集一节）。
1. 实测一次 app 里的真实下载（可能弹出浏览器窗口，等用户方便时）。
2. **可视化 app 1 期继续**（`app/`，开发方式见 `app/README.md`；改了 Python 后台要重启窗口，界面改动会热更新）：
   - ~~进度条在真实深度检索里验证~~（已完成）；学校认证（选学校、弹窗登录、试下载一篇订阅论文）；代理直连设好后的验证；
   - 之后：深度链接、完成通知、安装包（PyInstaller 打包后台）与自动更新；再进入 2 期任务层（新建检索表单、确认点、后端 A）。
3. 阶段 2 剩余（穿插）：~~Zotero 当种子~~、~~停止时估计剩余~~、提速、深度检索 → 下载 → Zotero。
4. ~~评估 easyseek 调 OpenAlex 用 `search=` 与 `title_and_abstract.search` 的取舍~~（2026-10-17：四个测试集共 34 组检索词，各取前 200 条，`search=` 命中目标 21/4/3/18 篇，`title_and_abstract` 16/3/2/18 篇，后者没有一篇是前者漏掉的；后者对多词检索很严，每组中位结果数 7/2/57/53 对 107/1305/298/616。两者同价（每次 10 积分），共花约 680 积分。结论：easyseek 保持 `search=`；LitLoop 只在按被引排序时用 `title_and_abstract`（防止全文匹配把无关名篇排前），维持不变）。

## 2026-10-15 ～ 10-17：阶段 2 补验收与后续优化

**阶段 2 补验收**（2026-10-15，用户要求先把阶段 2 做扎实再做 app）

- [x] 候选池过滤非论文类型（数据集、勘误、书评、社论等）。统计两个候选池：目标全部是期刊论文；能过滤的每池只有十来篇，书章、学位论文、会议论文保留（SiC/Al 有会议论文评为高），交给模型排序。那篇疫情数据集在 OpenAlex 里被标成学位论文，过滤不掉。
- [x] 离线重放没有 Scopus 的情况（去掉来自 Scopus 的摘要，属最坏估计）：PDC 候选池 1840 篇中 413 篇的摘要、26 篇目标中 16 篇的摘要来自 Scopus；剩余目标进前 60 名的篇数在 4 个检查点从 3/4/3/2 降到 1/1/2/2。SiC/Al 那次实跑早于补摘要修复，Scopus 只补了 128 篇，影响较小。结论：Elsevier Key 对深度检索很重要，写进 README。
- [x] 用最终代码实跑 SiC/Al、PDC，并第一次跑 SiBCN（检验参数是否只对前两个测试集有效）。
  - [x] SiC/Al（2026-10-15，核心词改为 `Al|aluminum|aluminium SiC`、加一组缩写检索词；评过的沿用评分）：读到 30 / 60 / 90 / 120 / 150 篇找到 7 / 11 / 12 / 15 / **18** 篇（上一次 8 / 11 / 15 / 16 / 17）。1991 年那篇没有摘要的经典论文找到了；微波载板那篇第一次进了候选池并补到摘要，排第 131 名。中段变慢：“Al”太宽，候选池从 4489 涨到 7309 篇，相邻课题多了。150 篇时停止规则未触发（仍有新目标），合理。
  - [x] PDC（2026-10-15）：读到 30 / 60 / 90 / 120 / 150 篇找到 9 / **17** / **21** / 22 / 23 篇（上一次 9 / 15 / 18 / 24 / 24），前中段变好，最终少 1 篇；150 篇时最后一批高相关 10%，未到最好一批的 1/6，没有建议停止。
    - 漏掉的 3 篇都缺摘要：这次 Scopus 只补到 115 篇（上一次 413 篇）。原因有二：“各来源同时问”时每篇也问 Crossref，批量补摘要的请求把 Scopus 挤到预算之外；更关键的是并发太高触发 Scopus 每秒限流（429），代码把 429 当成周配额用完，整轮不再问 Scopus。
    - 修复：Elsevier 的 DOI 只问 Scopus（Elsevier 不向 Crossref 提交摘要），Scopus 请求排在前面；429 时只有剩余配额为 0 才停，否则等待重试；Scopus 最多 5 个并发。同样 150 篇缺摘要的文章（114 篇是 Elsevier 的）30 秒内：旧代码 62 篇、出问题的版本 24 篇、修复后 90 篇。
    - 修复后在这次会话上内存模拟：两轮补摘要后漏掉的 3 篇中 2 篇补到摘要，读完 120 篇时排第 15、67 名左右；第 3 篇排名太后还没轮到。
    - 规则与目标清单又有一处不一致：SiC/莫来石气凝胶的前驱体是邻苯二酚-甲醛/二氧化硅/勃姆石杂化气凝胶（无先驱体聚合物）。2026-10-16 用户决定算目标；规则补充为“论文自称 PDC 路线的杂化凝胶碳热气凝胶也算目标”。
    - SiC/Al 候选池变大的原因（2026-10-16 核对，用户原以为三种写法一般都会出现）：第三次比第二次多出 3377 篇，其中 3202 篇来自引用路线。有摘要的新文章里 863 篇只写“Al”、560 篇写了 aluminum/aluminium（后者是拆分查询取全和种子不同带来的）；另有约 1500 篇没有摘要，其中 731 篇标题只有“Al”。所以在这个领域只写缩写的文章确实很多，多数是 SiC/Al 的其他制备路线（搅拌铸造、粉末冶金、锻造等），也混进了 Al2O3 这类噪音（OpenAlex 把“Al 2 O 3”拆成了“Al”）。
  - [x] 新拼写处理后重跑（2026-10-16，评过的沿用评分）：SiC/Al 读到 30 / 60 / 90 / 120 / 150 篇找到 7 / 13 / 16 / 16 / 17（上一次 7 / 11 / 12 / 15 / 18），PDC 9 / 14 / 19 / 22 / 23（上一次 9 / 17 / 21 / 22 / 23）。两次之间差两三篇，属于正常波动，单次实跑判断不了改动好坏——要靠评测工具多跑几次。SiC/Al 少的是 1991 年那篇无摘要的经典论文（这次排第 2124 名）；PDC 剩下 3 篇都补到摘要、排第 4、19、92 名。补摘要覆盖率：推给 Agent 的文章约九成有摘要（SiC/Al 91%、PDC 88%），缺的主要是 Elsevier（Scopus 也没有）、Springer、SSRN。重跑后半程每轮扩展约 20–40 OpenAlex 积分，建池是大头；今天全部实跑合计约 2800 积分。
  - [x] 补摘要的三个漏洞（2026-10-16，用户问“为什么连 Scopus 都没有”时查出）：两次重跑里推给评分、却没摘要的 22 篇 Elsevier 文章，直接问 Scopus 有 17 篇其实有摘要，只有 5 篇是真没有（未收录的中文期刊英文版、百科条目、短文、书章）。原因：①出批时补到的摘要没写回候选池，Agent 看得到（最后一批约 93% 有摘要）但排序模型用不上；②每轮 150 篇、预算固定 30 秒，Scopus 按限速每秒约 3 篇问不完，没轮到的也被标成“试过”；③超时、限流也被标成“试过”。修复：写回候选池；来源返回 None 表示没问成、空串表示明确没有，只有各来源都明确答复才标“试过”；预算按篇数算（约每 3 篇 1 秒，30–90 秒）。实测这 22 篇 8 秒内补到 17 篇、5 篇判定为真没有。
  - [x] 外部接口限额集中整理（2026-10-16，用户要求；“限额千万不要随意揣测”）：遍历代码里 92 个外部域名，写成 `docs/API_LIMITS.md`，每个数字标官方（附链接）、实测、自定或未核对。按官方文档修正：arXiv 每 3 秒 1 次、单连接（原为 2 并发）；CORE 每 10 秒 5 次（原为 3 并发、每秒 2 次）；OpenAIRE 无 Token 每小时 60 次（一小时用满 55 次后跳过）。NCBI 文档需人机验证、Europe PMC 和 DOAJ 未查，标为未核对；Semantic Scholar 批量接口上限未核对。补摘要用的 Springer Key 改名 `springer_meta_api_key`，避免和下载用的 TDM Key `springer_api_key` 冲突；联系邮箱并入原有的 `email`。AGENTS.md 写明限额规矩。
  - [x] NCBI 核对（2026-10-16，用户代读 E-utilities 页面）：LitLoop 实际用的是 PMC ID 转换接口，不是 E-utilities。旧地址已 301 跳转，改用新地址 `pmc.ncbi.nlm.nih.gov/tools/idconv/api/v1/articles/`，按文档带 `tool=litloop` 和用户的 `email`；该接口官方没写每秒上限。写入 `docs/API_LIMITS.md`。
  - [x] PMC 合规（2026-10-16，用户选“只在单篇下载时用”）：PMC 规定自动获取只能走 Cloud / OAI-PMH / E-utilities / BioC API，其他方式批量获取禁止。`download()` 加内部参数 `_batch`，批量下载及其机构回退、预印本回退都带上，PMC 来源在批量时跳过；Europe PMC 不受影响。
  - [x] 未核对的限额补核（2026-10-17）：Semantic Scholar 批量接口一次最多 500 个 ID（官方 OpenAPI，代码已符合）；DOAJ 每秒 2 次、可排队 5 个（现有控制在限额内）；Europe PMC 文档页有人机验证，用户代为读取：官方没有公布限额数字。详见 docs/API_LIMITS.md。
  - [x] Springer Nature Meta API 作为可选摘要来源（2026-10-16 接入，用户已注册、Key 存本机配置）：只用于 Springer Nature 自家 DOI（10.1007、10.1038、10.1186、10.1023、10.1057、10.1140），每天上限可配（默认 500）、每分钟约 90 次。实测重跑里缺摘要的 15 篇 Springer 订阅文章，Meta API 有 14 篇（含 1991 年那篇漏掉的目标）。
  - [x] SiBCN 观察集（第一次，经 MCP 起步）：读到 150 篇找到 2/5 篇，另 3 篇是聚硅氮烷/酚醛气凝胶、致密 SiOC、多孔 SiC(rGO)，都不是 SiBCN。原因是 Agent 把核心词只写了 SiBCN，而课题是“PDC，尤其 SiBCN”——检索设计问题，不是排序问题。技能文档已补：核心词要覆盖整个问题范围，重点交给评分。这个领域相关文章极多（150 篇里 109 篇评为高），150 篇时停止规则未触发，合理。
- [x] 新测试集「稀土药物载体」（2026-10-16，用户提供 Zotero 分类「非晶稀土材料-药物递送载体」，13 篇）：写成 `tests/acceptance/rare_earth_drug_carriers.json`，Zotero 里在「LitLoop 测试/深度检索 · 稀土药物载体」下也放了一份（只加分类归属）。课题范围由用户定为“载体本身含稀土，非晶优先”：非晶的评高、晶态的评中，稀土只做发光或造影、药由别的材料装载的算边缘。种子 3 篇（2008 年 Tb 配位聚合物、2011 年 Eu 掺杂无定形磷酸钙、2022 年镧系核苷酸自组装），目标 9 篇；Yuan 的学位论文没有 DOI、OpenAlex 里查不到，单列不计。这是第一个离陶瓷较远的测试集，用来检验参数是否只适合材料领域。
  - [~] 第一次实跑（2026-10-16，经 MCP 工具，同时测 MCP）：读到 80 篇时暂停——OpenAlex 当天额度只剩 830 积分。MCP 本身正常（start / rate / next，按编号存评分无误）。读 80 篇找到目标 1/9（Tb 掺杂磷酸钙），另 5 篇已在候选池；评为高 11 篇，多是稀土掺杂硅酸钙、生物玻璃，不在用户收藏里但符合课题。第二批起漂向同一课题组的无稀土无定形磷酸钙。这个课题跨度大（配位聚合物、磷酸钙、玻璃、CeO2、碳点、纳米金刚石），各类之间共同参考文献少，引用路线难以跨类。
    - 发现并修复：①额度失控——一次花约 5900 积分，最贵一轮 2184 积分、6 分钟，候选池 52668 篇（51595 篇来自“引用种子参考文献”路线）；改为单篇参考文献超上限只取 200 篇、每轮最多 800 积分、当天剩余不到 1000 积分不扩展，没查的参考文献按重要性留到下一轮。②本地记账漏记关键词检索（实际 9170、本地记到约 6500），`search.py` 的 OpenAlex 请求也计入；提示里 OpenAlex 的单位改为积分。③Angewandte 德文版 `10.1002/ange.*` 与国际版 `anie.*` 合并。
    - 爆炸的根本原因（2026-10-16 核对候选池）：核心词写成两条 `[稀土…, drug…]`，本意“稀土并且药物”，但代码把每条单独检索再合并，实际成了“稀土或药物”。引用路线进来的 51595 篇里，只提药物、不提稀土的 27214 篇，两者都提到的仅 534 篇。PDC 测试集也是两条，但两条都含 aerogel，所以没暴露。另外 La、Ce、Er、Eu 等符号会匹配法语 la、ce，德语 er，EU 等普通单词（检索不区分大小写），候选池里单 Eu 就出现 4567 次。
    - [x] 修复（用户要求改代码逻辑，不只改文档）：多条核心词改为“并且”——每条是一个必须出现的概念，合成一次检索，`|` 仍表示同一概念的不同说法；每组参考文献只查一次，积分也减半。与普通单词同形的元素符号（as、at、be、ce、er、es、eu、he、in、la、no）开局时在 `core_term_notes` 里提醒写全称。三份技能文档同步。PDC 测试集核心词改成等价新写法 `["aerogel", "SiOC|…|polymer-derived|preceramic|…"]`；稀土测试集改为两条“并且”的概念、去掉易撞车的符号，已评的 80 篇导出为 `rare_earth_drug_carriers.judgments.json`（高 11 篇）。
    - [x] 验证（2026-10-17，MCP 服务器 9:09 启动，已是新代码）：
      - PDC 评测工具重跑：读到 30 / 60 / 90 / 120 / 150 篇找到 9 / 14 / 19 / 23 / 25 篇，与 10-16 完全相同，512 积分。核心词改写成“并且”不改变结果。
      - 稀土测试集用评测工具 `--stop-on-unjudged` 重新开局（遇到没评过的就停下补评再重跑，共补评 102 篇，判断文件现 182 条：高 22、中 11、低 98、不相关 51）：候选池 1826 → 3762 篇（上次按“或”爆到 5 万多篇），每次重跑约 500 积分；读到 30 / 60 / 90 / 120 / 150 篇找到 1 / 1 / 1 / 2 / 2 篇目标（Tb 掺杂磷酸钙、La 掺杂磷酸盐玻璃）。
      - 稀土这个课题仍然难：漏掉的 7 篇里 3 篇不在候选池（CeO2/纳米金刚石、2026 年的新文章等），其余排在第 292–2027 名。读到的 150 篇中 22 篇评为高，多是稀土掺杂的生物玻璃、无定形磷酸钙载药，符合课题但不在用户收藏里；排序很快被生物玻璃这一类占满，配位聚合物、空心氧化物等其他类别上不来。停止规则未触发。
      - 待定：类别多、彼此引用少的课题怎么照顾到每一类（例如按类别分配名额、让 Agent 给每类单写检索词），先记下，不急着改。
      - 每次重跑排序有小波动（补到的摘要略有不同），所以会零星冒出一两篇没评过的。
- [x] 通过 MCP 工具真实走一遍深度检索（2026-10-15，SiBCN 测试集，start → 存评分 → next）。发现并修复：
  - 一批 30 篇的返回有 57–59KB，Claude Code 把它存成文件、不显示在对话里。改为默认每批 20 篇、摘要最长 1200 字、作者只留前 3 位、来源说明只留前 2 条。
  - 存评分要把每篇的 DOI、标题逐篇抄回去（一批约 8KB）。新增 `litloop_deep_search(action="rate", ratings=[{n, relevance, reason}])`，按编号存，标题、DOI、年份、期刊由插件补；编号或相关度不对时整批不存；返回漏评的编号。工具总数仍为 20。技能文档同步改写。
  - `next` 一次约 2 分 20 秒（17 篇新种子、新增 755 篇：扩展 101 秒、补摘要和排序 34 秒），没有超时，但 Agent 只能干等。
- [x] README 新增「依赖与 Key」：OpenAlex、Elsevier（强烈推荐）、发现引擎、Zotero、Chrome、学校账号、Semantic Scholar（审批严）、期刊分区插件，各写用途、没有时的影响、怎么获取。
- [x] 缩写与拼写变体（2026-10-16，用户：不只是化学元素，其他术语也要考虑缩写和变体）：新增 `spelling.py`，英美拼写由插件自动处理。用户要求找成熟方案后（2026-10-16），由手写规则改为 VarCon（SCOWL 的英美加澳拼写对照库，宽松许可，需随附版权声明）：`scripts/build_spelling_table.py` 从 varcon.txt 生成两张压缩表（约 150KB，13357 种拼写→美式、12651 个美式词的英式写法），随包分发，许可声明在 `data/VARCON-LICENSE.txt`、NOTICE 已注明。相比手写规则不再误伤（precise）、能处理不规则词（tyre/tire、programme/program、mould/mold）；VarCon 把 aerogel 当英式、airgel 当美式，科研写法不对，列入例外。实测 OpenAlex 不会合并两种拼写（2020 年 aluminum 20869 篇、aluminium 8278 篇、OR 28282 篇）。用法：核心词自动展开成 OR，检索词匹配和排序模型的词特征先统一成美式拼写；缩写、化学式、同义词（PDC|polymer-derived、EMW|microwave、MMC|metal-matrix 等）需要领域知识，由 Agent 用 `|` 写，技能文档已写明并给例子。
- 阶段 2 后续优化（2026-10-16 用户同意，按此顺序；可视化 app 筛选页之前或穿插进行）：
  1. [x] **评测工具进仓库**：把三个测试集已有的 600 多条评分存成标准判断（qrels），写 `scripts/eval_deep_search.py`，用存下的评分模拟完整筛选，自动给出“读到第 N 篇找到几篇”，只有没评过的新文章才需要补评。之后每项改动都先过它。（进行中，2026-10-16：三个测试集的评分已导出为 `tests/acceptance/<set>.judgments.json`（633 条），检索参数存进测试集的 `deep_search` 字段，`scripts/eval_deep_search.py` 已写好：按存下的参数重跑、用标准判断自动评分、没评过的默认按低并计数、输出曲线和 OpenAlex 积分；2026-10-16 实跑 PDC 验证通过：读到 30 / 60 / 90 / 120 / 150 篇找到 9 / 14 / 19 / 23 / **25**/26 篇，漏的 1 篇在候选池排第 195 名；150 篇里 15 篇没评过、按低计；花 476 OpenAlex 积分、5 分半钟。比人工评分的实跑便宜很多，以后每项改动先跑它，并多跑几次看波动）
  2. [x] **作者特征**（2026-10-16 离线比较，不采用）：特征为“和其他评为高的文章或种子共有的作者数”（排除自身，避免假信号）。剩余目标进前 60 名的篇数，四个检查点合计：现模型 SiC/Al 7、PDC 9；加作者特征（权重 1）10、2；（权重 2）6、3。SiC/Al 有帮助，PDC 明显变差：PDC 的高产课题组同时发大量致密 PDC、电池负极文章，作者特征把它们一起推上来。另外候选池里 OpenAlex 记录只存前 3 位作者。以后若要再试，可只用通讯作者或限定与多篇高相关文章共有。
  3. [x] **宽泛缩写的噪音**（2026-10-16 离线分析，不改）：用两个测试集最近一次重跑的候选池，看“一组检索词都没完整命中”（`query_hits==0`）的文章能不能直接去掉。
     - SiC/Al：候选池 7385 篇，其中 2270 篇零命中，里面没有目标、高、中；但推给评分的 180 篇里零命中的只有 1 篇——排序模型已经把它们压到后面，去掉也省不了阅读量。
     - PDC：候选池 1803 篇，其中 1232 篇零命中，含 1 篇目标（Si/O/C/N 四元气凝胶）、2 篇评为高；推给评分的 180 篇里 48 篇零命中。硬过滤会误伤。
     - 耗时：两个测试集每轮排序都是 30–55 秒，候选池 7385 篇和 1803 篇差不多，时间主要花在补摘要（预算按篇数、30–90 秒），不随候选池大小明显变化。
     - 结论：噪音不占阅读量、也不明显拖慢，不加过滤。宽泛缩写只在标题匹配的办法同样会误伤只在摘要里写全称的目标，不做。
  4. [x] **用 Zotero 里已有的文献当种子和正例**（2026-10-17）：`litloop_deep_search(seed_collection="分类路径或唯一分类名")` 读分类里有 DOI 的文献并入种子（可与 `seeds` 同用，去重），返回 `seed_collection` 报告用了几篇、几篇无 DOI；读取走 zotero-mcp 的本地接口，只读（SiC/Al 22 篇约 2 秒）。三份技能文档和 README 已写。种子多时引用扩展按现有额度上限分几轮。还没在真实课题上跑过一次完整深度检索。
  5. [x] **停止时估计还剩多少相关文章**（2026-10-17：改按每批高相关比例外推，见下方 `remaining_estimate`；模型分数没有校准，不用它）。
  - [x] 接口用量监控（2026-10-16，用户要求以官方文档为准）：新增 `quota.py`，按 OpenAlex、Elsevier、Crossref、Semantic Scholar 官方文档设置各自的并发和每秒请求数（OpenAlex 有/无 Key、布尔运算符超过 5 个的检索、Crossref 有/无联系邮箱各一套），记录每天的请求数、OpenAlex 实际扣的积分、被限流次数和剩余额度，存 `~/.litloop/api_usage.json`；`litloop_diagnostics(check="quota")` 查看；深度检索每轮记录花费的积分，返回 `api_warnings`。按文档修正：Scopus 额度用完以 `X-ELS-Status: QUOTA_EXCEEDED` 判断；OpenAlex 带关键词检索每次 10 积分（实测），去掉“先问总数”的多余请求；没有 OpenAlex Key 时改用页码翻页（实测与游标结果一致）并提醒；联系邮箱沿用原有配置 `email`（原先一度另加 `contact_email`，2026-10-16 合并），Crossref 带上即进入礼貌池。README 依赖表换成官方数字，技能文档加“首次使用”引导。
  - [x] OpenAlex 限流与每日额度（2026-10-16 重跑时两个会话并行触发 429，整轮扩展失败）：Key 每天 10000 次请求；被限流时按 Retry-After 或逐次加长等待、最多 6 次；额度用完时直接说明多久后重置；每轮记录剩余额度（`openalex_remaining`）。README 写明额度。
  6. [ ] **速度**：扩展与补摘要并行；OpenAlex 查询按参考文献缓存，重跑和续跑不重复请求；给出进度。
  7. [ ] **深度检索之后的流程**：在深度检索会话上走通选择 → 批量下载 → 按分类推送 Zotero（可随 app 筛选页一起做）。
  8. [x] **评分边界说明**（2026-10-16）：三份技能文档写明分档规则（对象/方法/关注点都符合为高，对象同方法异或直接相关综述为中，相邻体系或泛泛综述为低），拿不准时往高评，用户定过的规则优先。同时 `skill/SKILL.md` 补上深度检索流程、工具数改为 20（Antigravity 完成，已审）。
- 之后再做：扩展与补摘要并行；技能文档写明边界情况的评分；~~停止时估计剩余相关文章数~~（2026-10-17：`remaining_estimate`，对每批“高”的比例做几何衰减拟合（对数最小二乘，近批权重大），外推剩余批次之和；模型分数没有校准，所以不用它。实测：PDC 三次实跑在 150 篇处估计还有 5.5 / 12.4 / 7.1 篇高，已知漏掉的高相关至少 2 篇（另有 12 篇没评过），估计偏高，文字写明“粗略外推”；稀土测试集比例仍在上升（衰减系数 0.98–1.21），只给下一批估计，不给总数）；`skill/SKILL.md` 补深度检索。

## 待办池里已完成的

### 代码审查遗留（2026-10-15）
- [x] API Key 读取改为“配置优先，环境变量兜底”（`OPENALEX_API_KEY`、`ELSEVIER_API_KEY`），保存配置时不会把环境变量里的 Key 写进文件（2026-10-15，Antigravity 实现，补了写盘保护）。
- [x] DOI 规范化统一成一个函数（2026-10-16，Antigravity 实现、已审：`identifiers.canonical_doi`，用于筛选记录和深度检索）（去前缀、URL 解码、转小写），各模块共用；目前各自转小写，未发现实际出错。
- [x] 删除无引用的 `src/litloop/mcp_server.py`、`build_core.py`（2026-10-15）。`_cli_core.py`（命令行注册在这里）和 `camofox.py`（`sources/publishers.py` 的下载兜底在用）**仍在使用**，不能删。
- [x] 深度检索跨批次按编号选文章时，让 Agent 用 DOI 选（技能文档已写明 decide 优先传 DOI；评分改为批内编号的 `rate`，不受重排影响）（编号会随筛选记录重排变化；`decide` 已支持 DOI，并拒绝对不上的编号）。

### 可视化 app
- [x] 界面库与风格（2026-10-15，用户确认）：React + shadcn/ui + Recharts，筛选页示意的风格可以，细节见 CHARTER。
- [x] 第一版（2026-10-17 核对：桌面 app 的筛选页已实现）：本地网页的筛选页。显示每批文章、相关度和理由；勾选、排除写回筛选记录；显示深度检索进度（已读篇数、每批高相关比例、停止建议、必找文章状态）。阶段 2 数据格式稳定后开始。
- [x] （2026-10-17 核对：已由 `store.py` 统一）筛选记录、候选池的读写统一成一组函数并加文件锁，Agent 和 app 同时写时不互相覆盖。
- [x] 初次使用引导与设置页（2026-10-16 用户提议并确定，设计见 CHARTER；2026-10-17 完成：引导复用设置页的分组和检测，按 检索接口 → 筛选 → 下载 → 网络 → 学校认证 → Zotero 逐步，每步写明为什么要设、可跳过；首次打开 app 全屏显示，完成或跳过后写 `onboarding_done`；已填过 Key 或改过联系邮箱的人视为已设置，不再弹出；设置页可「重新运行引导」。CHARTER 里的浏览器、可选组件两步没有对应设置项，暂未放进来；学校认证的“弹窗登录并试下载一篇”和 Zotero 的“写入并删除测试条目”需真实操作，待与用户一起做）：逐项引导填写 Key、联系邮箱、学校、Zotero，每项可测试；设置页可改，含接口额度面板。

### 维护
- [x] **真 Chrome 副本自动跟随**（2026-10-15）：启动浏览器前比较系统 Chrome 与副本的版本号，系统更新了就先复制到临时目录再对调，正在运行时跳过；配置项 `browser_copy_follow_system`，默认开启。本机副本当时已落后（.39 → .41），已更新。
- [x] Sci-Hub、LibGen 等灰色来源默认关闭（2026-10-16 用户决定），由首次引导让用户选；`litloop get` 不再写死开启、改为遵从配置。
- [x] 保存配置时只写用户改过的项（2026-10-16）：现在 `save_config` 把所有默认值一起写进文件，默认值一旦被固定，以后改默认值对老用户不生效（如本机 `scihub_enabled` 仍是 true）。
- [x] **新版本提醒**（2026-10-17）：`updates.py`，按 `update_check_days`（默认 7，0 关闭）在后台线程检查，结果缓存在 `~/.litloop/update_check.json`，不让任何操作等它。LitLoop、easyseek 读 GitHub main 分支 `pyproject.toml` 的版本（git 标签停在 v1.9.0，不能用），zotero-mcp 查 PyPI 并和它自己 Python 里装的版本比。检索、批量下载结果带 `update_notice`，app 设置页顶部显示。只提醒，不自动安装。实测：zotero-mcp 有 0.15.1（本机 0.14.1），升级前需确认桥接兼容。测试 `tests/test_updates.py`。
- [x] ZCode 插件的技能文档补上“检索与筛选”流程和 Zotero 本地推送（2026-10-15）。
- [x] （2026-10-17：`skills-src/` 为唯一来源——三份模板各写独有内容，反爬必读、首次使用、检索与筛选三段放在 `shared/`，`scripts/build_skills.py` 生成；`skill/SKILL.md` 的深度检索改为引用共享的完整一节，不再另写精简版；发布一致性检查会报出没重新生成或直接改了生成文件的情况。`litloop-sort` 的两份是有意的（`skills/` 那份只是指向 ZCode 版的入口），只改正了 ZCode 版里“灰色来源默认开启”的过时说法）三份技能文档已经分叉，需要合成一份来源、生成其余副本：`skills/litloop/SKILL.md`（简短入口）、`skill/SKILL.md`（完整参考，还写着 17 个工具）、`zcode-plugin/skills/litloop/SKILL.md`（中文操作手册）。`litloop-sort` 也有两份不同的。
- [x] 出版商巡检工作流（canary.yml）改为只手动触发（2026-10-15，用户同意）：GitHub 的美国服务器测不了机构渠道，网络环境也和国内不同；需要时在 Actions 页面手动运行，或在本机运行 `python scripts/canary.py`。


## 2026-10-17：app 主题
- [x] 从 awesome-design-md 里挑风格，用户看了截图对比后决定：浅色套用 Vercel Geist，深色套用 Linear，跟随系统切换；保留北航蓝和琥珀色。英文字体换成 Geist（随 app 打包），中文仍用系统字体。之前 app 没有深色模式，这次补上；同时修了深色下选中的评分按钮看不出高亮。
- [x] 用户试用后的界面修改（2026-10-17）：
  - 保存位置等路径设置旁加文件夹按钮，用系统窗口选择（Tauri dialog 插件，只在 app 窗口里出现）；
  - 输入框和下拉框聚焦时不再有蓝色描边，只把边框加深；
  - 设置页边栏固定 320px、去掉拖动条；
  - 筛选页边栏最小宽度改为 360px，标题过长时显示省略号，「只看本批」开关不再被挡住；
  - 修复切换设置分组后仍显示上一组的检测结果（检测未完成时切换，结果会晚到）。
- [x] 进度条在真实深度检索里验证（2026-10-17，稀土评测实跑时用 app 读进度文件）：各阶段实时更新、剩余时间合理；计数满了还在收尾时原来显示“约还要 0 秒”，改为“即将完成”。
- [x] app 下载页（2026-10-17）：
  - 后台 `download_jobs.py`：app 发起的下载任务在后台线程里跑正常的批量下载引擎，逐篇状态写进 `downloads/<job>.json`（格式见 `docs/APP_DATA.md`）；同一时间一个任务，可取消；app 中途关闭的任务读出时标为“已中断”。`progress_reporter` 加了逐篇监听钩子；app 后台关掉了独立的悬浮进度条。
  - 页面：「待下载」汇总各次筛选里「选中下载」且还没下到的文章，按筛选分组一键下载；下载记录里看逐篇结果、来源、失败原因，打开 PDF 和文件夹（只允许打开任务记录过的 PDF 和文件夹），重试没下到的文章；需要你处理的验证码、登录提示用琥珀色显示。
  - 测试 `tests/test_download_jobs.py`（Antigravity 写，18 项通过）。`.gitignore` 里根目录临时脚本的规则原来不限目录，把 `src/litloop/download_jobs.py` 也忽略了，已改为只匹配根目录。
  - [x] 真实下载实测（2026-10-17，用户在 app 里点的，SiBCN 会话选中的 6 篇：5 篇 Elsevier、1 篇 JAC 开放获取；不在校园网）：新下 2 篇（ceramint.2024.08.002 由浏览器从 ScienceDirect 取得，JAC 走开放获取直链），4 篇 10-12 已下过。Elsevier API 校外返回 403（预期）；Sci-Hub 当天各域名不通或要验证；没走到机构通道，未弹学校登录。发现并修复：
    - 某个车道失败时页面立即标“失败”，后面的车道其实还在试：现在只标“换渠道重试中”，以引擎最后的汇总为准；
    - 保存目录里已有的 PDF（`.doi_index.json` 有记录且文件在）不再进下载队列，新任务里直接标“本机已有”、不交给引擎（这次 4 篇白跑了 Elsevier API、Sci-Hub、浏览器一圈，JAC 还多存了一份）；
    - 「正在处理」显示两遍，改为显示一次、显示标题。
  - [x] 第二次实测（2026-10-17，「下载测试 · 典型场景」：MDPI、Elsevier、Wiley、ACS、Springer、arXiv、本机已有、不存在的 DOI；用户在校内）发现：
    - 用户在校内，但出版商不认：v2rayN TUN 已按进程设直连，LitLoop 的出口是北京的运营商线路（219.143.23.107，AS4847），不是教育网，Elsevier 全文权限 403。网络检测原来只看 TUN 有没有开，现在加了「出口 IP」和「出版商权限」（用一篇 Elsevier 订阅论文查全文权限，只读权限不下正文），不认时指向 WebVPN / CARSI 或校园出口代理。
    - Wiley 走浏览器直接打开官网，Cloudflare 判定自动浏览器“扩展或网络配置不兼容”拦下（不做绕过）。
    - Sci-Hub：Altcha 验证一直能解（1–2 秒）；2024 年的论文是 Sci-Hub 没收录。修复：解开验证后页面没有 PDF 即记“未收录”、不再开浏览器重试；“未收录”不再记为域名失败；所有镜像都说未收录时不再走 Tor。
    - 下载首页看不到正在跑的任务、没法取消：加了「正在下载」提示条（查看、取消下载）。
  - [x] 批量下载从不走学校通道（2026-10-17 查明）：按 DOI 前缀预判时没有出版商会被分到机构通道，快速通道失败只溢出到灰色来源、灰色来源失败就停了，所以 WebVPN / CARSI 在批量下载里从没用上（之前看到的“浏览器下载”是直接开出版商官网）。修复：配置了学校认证或在校园网时，前两道都没拿到的文献（开放获取的除外）继续进机构通道。测试 `tests/test_lane_overflow_institution.py`；待真实实测。
  - [x] 第三次实测（2026-10-17）：Wiley 在灰色来源竞速里由“官网浏览器”打开，Cloudflare 判定不兼容（无可点的验证框），每篇等满 150 秒、整道车道停住，轮不到学校通道。修复：Elsevier API 答复“出口不在学校登记范围”后记一小时（`egress.py`），配置了学校认证时跳过出版商官网浏览器、交给学校通道；“不兼容”这种无法通过的验证页立即放弃，不再等。测试 `tests/test_egress_skip.py`。
  - [x] 第四次实测（2026-10-17）：已走到学校通道，但通道内部先直接拼出版商 PDF 地址、再开浏览器访问官网，WebVPN 排最后；出口不被认可时前两步只会被拒（ScienceDirect CPE00001，浏览器出口 106.39.42.165，与 Python 的 219.143.23.107 不同，都是北京运营商线路）。修复：出口被拒且不在校园网时，学校通道跳过这两步，CARSI 之后直接 WebVPN。另见：批次编号沿用了上次被中断的批次（“Resuming batch … 1 already completed”），下载任务应各用各的批次。
- [x] 文件名格式可选（2026-10-17，用户要求）：`rename_format` 七种——作者年份_标题_DOI（默认，与以前相同）、作者年份_标题、作者 - 年份 - 完整标题（Zotero 式，保留中文和重音）、年份_作者_标题、完整标题、DOI、保持原名；旧的 `auto_rename: false` 等于保持原名，app 里选了格式会把它置回 true。去掉 Windows 禁用字符；判断已下载时仍核对 PDF 里的 DOI，换格式不会误认。测试 `tests/test_rename_formats.py`（Antigravity）。
- [x] 左侧图标栏（2026-10-17，用户要求）：可展开（168px，图标加名称）或收起（只留图标），记住状态；图标栏变宽时列表宽度不变；顶栏隐藏列表时图标栏只留图标。
- [x] 开发窗口重启脚本 `app/scripts/dev-restart.ps1`（2026-10-17，用户嫌后台任务挂太久）：结束旧窗口、后台和本项目的 Vite（按命令行找，netstat 状态名是本地化的），等端口空出来再单独启动 `tauri dev`，约 8 秒返回。另修文件夹按钮没反应：当时开着的是加插件之前的旧窗口；按钮出错时现在会显示原因。
- [x] app 的 Zotero（2026-10-17，用户定：推送时机做成设置、默认手动；默认分类「LitLoop/<检索问题>」；附件体检列出来由用户确认）：
  - [x] 第 1 步：下载记录页推送到 Zotero。`zotero_bridge.py` 加了读分类树、按路径确保分类存在（缺的层级新建）两个操作；`zotero.py` 把调用桥接抽成 `_run_bridge`（子进程不弹窗）；下载任务加 `push_zotero`（单独的锁，可与下载同时进行），逐篇记录新建 / 已有 / PDF 未附上 / 失败，结果写进任务文件，已推送的不重复推；设置加「下载完自动推送」（默认关）、「默认分类」（默认 LitLoop）。页面：推送区可从已有分类选或填新路径。读分类树已对用户真实 Zotero 实测（只读，39 个分类）；真实写入待用户确认后再测。
  - [x] 第 2 步（2026-10-17）：Zotero 页——左栏显示 Zotero、zotero-mcp 是否就绪和推送记录（点开跳到对应下载记录）；右栏「待推送」按下载任务分组，一键推送到默认分类，换分类去下载记录页。后台 `zotero_pending` / `zotero_history`、`GET /api/zotero`。测试由 Antigravity 补。
  - [x] 第 3 步（2026-10-17）：附件检查——Zotero 页选分类后检测（只读，一次列表请求拿全条目和子附件，22 篇约 2 秒），列出「缺少附件」「附件为空」，标出本机有没有 PDF（先查下载任务，再按 DOI 在下载目录里找），默认全选；确认后「重新附加」（空附件先移到 Zotero 回收站，可恢复）或「加入下载」（下载任务带 `zotero_target`，推送时默认推回这个分类）。修复用的 PDF 由后台按 DOI 重新查，不用前端传来的路径。对用户真实库只读检测：8 个分类共 37 篇缺 PDF，没有空附件；修复与下载待用户确认后实测。
  - [x] 只用本地接口（2026-10-17，用户要求）：删掉原项目的 Zotero 网页接口代码（`push_to_zotero` 网页分支、`_metadata_to_zotero_item`、`_upload_attachment` 等，只建条目不传 PDF）和 `zotero_api_key` / `zotero_library_*` 默认配置，`litloop_zotero_push` 直接走 zotero-mcp；Zotero 页显示写入方式（用户这台为本地），不是本地时可一键「授权本地写入」（zotero-mcp 的 authorize，Zotero 里弹对话框）。README 改为只推荐本地写入。
- [x] 界面文案统一（2026-10-17，用户要求）：`docs/UI_COPY.md`（参考 Ant Design 文案规范、中文文案排版指北、微软中文风格指南；用户定：直角引号「」、「推送到」、「检索接口」、状态统一为「失败」），全部界面文字按它改写（Antigravity），`npm run lint:copy`（autocorrect）检查中英文空格与标点。
- [x] 报错翻译（2026-10-17）：`error_text.py` 把下载引擎、zotero-mcp、各接口的原始报错译成「无法<动作>：<原因>。<下一步>。」；文件里仍存原文，app 后台给下载任务、每篇文献和推送结果加 `error_text`，页面显示译文、悬停看原文；Zotero 各接口的报错直接返回译文。前端 `call` 出错时取后台的 `detail`，不再显示 `Error: 404 {...}`；窗口与后台版本不一致（旧窗口没有新接口）时提示重启应用。
- [x] 下载页、Zotero 页去掉第二栏（2026-10-17，用户觉得左栏多余、空荡，给了参考图：标题和标签页同一行、设置放在图标栏最下面）：下载页一页显示——页头是累计已下载 / 失败篇数和「打开保存位置」（`/api/open` 允许打开设置里的保存位置），下面是下载队列和历史记录（可按「全部 / 有失败 / 未完成」筛选），点一行进详情，详情顶部可返回；Zotero 页页头「Zotero｜推送队列 · 附件检查 · 推送记录」，下面一行是 Zotero、zotero-mcp、写入方式的状态。「设置」移到图标栏底部，和「收起」放在一起。
- [x] 分类选择改成树（2026-10-17，用户反馈下拉框按完整路径平铺、位置漂移、卡顿）：`collection-picker.tsx` 按 Zotero 的层级显示，可展开收起，顶部搜索（显示匹配项及其上级），面板直接在按钮下方展开、无动画；附件检查先用上，下载记录页的推送分类仍是输入框加候选。
- [x] Zotero 页「写入方式」不再延迟出现（2026-10-17，用户反馈点开后几秒才冒出来）：读写入方式要启动一次 zotero-mcp（2–3 秒），后台现在记住第一次成功的结果，授权后才重新读取；读到之前显示「写入方式：检测中…」占位。
- [x] 列表宽度（2026-10-17，用户发现筛选、下载、Zotero 共用一个宽度）：下载和 Zotero 不再有第二栏，只有筛选的列表可拖动宽度。
- [x] 字号与间距（2026-10-17，用户给了参考 app 的截图）：新增共用页面框架 `components/page.tsx`——60px 白色页头（标题 20px 半粗，可带标签页或按钮）、灰色内容底（`--canvas`）、白色圆角卡片（内边距 20px、间距 24px）、内容居中限宽；下载、Zotero、设置都用它。设置页的分组列表移进页面（「检索与下载」「连接」两组，带图标），每组标题下有一句说明，设置项放进卡片。左侧图标栏项高 40px，选中为主色浅底、主色文字和左侧竖条。下载页顶部加三个数字卡片（已下载 / 失败 / 待下载），详情页头为「下载 › 任务名」。
- [x] 摘要翻译（2026-10-17，用户要求；担心 Agent 翻译耗 token，选了三种都支持、让用户选翻译范围）：记录加 `abstract_zh`。「设置 → 筛选」选自动翻译的范围（评为高 / 高和中 / 全部 / 不自动翻译，默认高）和服务：DeepSeek（默认，提示词要求保留化学式、单位、缩写）、DeepL（`:fx` 结尾的 Key 走免费接口）或 Agent。DeepSeek / DeepL 由 app 后台在用户打开范围内的文献时翻译一次并写回记录，范围外的可手动点「翻译摘要」；没填 Key 时什么都不翻译，不耗对话额度。选 Agent 时 `rate` 的 `next_step` 才要求附 `abstract_zh`，漏的列在 `untranslated`，用新的 `litloop_screening(action="translate")` 补。详情页摘要可切换译文 / 原文。测试 `tests/test_translate.py`。真实 Key 还没测。
- [x] 筛选详情页排版（2026-10-17，用户反馈中间空、加入下载按钮太长）：灰底加卡片、内容限宽居中；评分改成分段按钮，和「排除」「加入下载」（常规宽度）放在同一行；操作区紧跟内容，内容长时停在底部。
- [x] 柱状图悬停（2026-10-17，用户反馈要精确指到柱子上才有提示）：每根柱子的悬停范围扩到整列（全高、含间隙），提示改成即时显示的浮层（第 n 批：高 x / 已评 y 和百分比）。柱高改为相对最高一批缩放（用户反馈按百分比都很矮），旁边和提示里的百分比仍是实际比例。
- [x] app 里「继续检索」（2026-10-17，用户反馈改评分后还要回对话说「继续」；用户选了由 app 自己出下一批）：Agent 一直在跑时，每次 `next` 本来就读用户在 app 里的评分，只有 Agent 停下后才需要回对话。现在状态条有「继续检索」，`POST /api/sessions/{id}/next` 在后台线程里跑 `next_batch(force=True)`（建议停止时也出下一批；正在生成时返回 409），进度条照常显示，跑完自动刷新。Agent 没评过的文献可以由用户先评：评分接口按最近一批补出条目（`reason` 为空），清除评分即删除；Agent 之后评分时用户的评分保留。`status` 新增 `unrated`（最近一批里 Agent 还没评的，带编号），技能文档要求回到对话时先 status、评完再 next。去掉了「回到对话说继续」的提示。测试 `tests/test_app_continue.py`。
- [x] 状态条精简（2026-10-17，用户反馈默认窗口下显示不全、字太多）：只留「已评 120 / 3,762」、柱状图加百分比、右侧「建议停止」标签和 ⚠ 提醒条数，「建议停止」和 ⚠ 提醒点击后弹出面板显示全文（用户反馈只有数字看不到内容，悬停提示不好发现），其余说明在悬停提示里。另修整页滚动：外层容器只设了最小高度，内容长时整页被撑开（详情页的操作区因此停不住），改为固定为窗口高度、各栏自己滚动。
- [x] 三处体验问题（2026-10-17，用户反馈）：接口额度页的 OpenAlex 今日剩余要等几秒才出现——后台缓存 2 分钟、「刷新」才重新查询，进设置页时提前查询，查询中显示占位行；从其他页切到筛选时侧栏有滑动动画——切换页面时跳过宽度过渡（新样式类 `no-transition`，收起侧栏仍有动画）；状态条的蓝色柱状图没有说明——加上「每批高相关比例」和最近一批的百分比，悬停每根柱子显示「第 n 批：高 x / 已评 y」；状态条整体放大（14px 字、柱高 24px）。
- [x] 筛选页状态条（2026-10-17，用户反馈挤在一起）：接口告警原来是给 Agent 的英文、逐条截断；`quota.warnings("zh")` 给 app 用中文（「OpenAlex 今日被限流 110 次，已放慢请求」），app 读概况时换成当前的中文告警；状态条不再换行，告警只显示第一条加「另有 n 条」，悬停看全部。测试 `tests/test_quota_warnings.py`。

## 2026-10-15：阶段 2（深度检索）完成并验收
- [x] 验证共同引用扩展（2026-10-15）：取种子的全部参考文献，向 OpenAlex 查“引用了其中任何一篇、且标题或摘要含核心词”的文章，再加上种子的参考文献和施引文献。
  - SiC/Al：候选池 838 篇，包含 16/19 目标；PDC 气凝胶：1611 篇，包含 23/26。
  - 只按共同引用数排序时，前 100 名分别只有 7、15 篇目标；改成“共同引用数 + 2 × 完全匹配的检索词组数”后，前 100 名为 13–14、17 篇，前 200 名为 14、20–21 篇。
  - 种子自己引用的老文献要补取标题和摘要，否则关键词得不到分（SiC/Al 有 2 篇目标因此排在 700 名以后）。
- [x] 实现（2026-10-15）：`src/litloop/deep_search.py` 和 `litloop_deep_search` 工具（取代 `litloop_expand_citations`，工具仍为 20 个），5 个单元测试。
- [x] 第一次实跑，主测试集 SiC/Al（2026-10-15，Agent 按问题评分，不看目标清单）：
  - 建池 67 秒，1351 篇，包含 18/19 目标；筛选前目标排名：前 30 名 6 篇，前 100 名 12 篇，前 200 名 17 篇。
  - 第 1 批：高 16、中 7；第 2 批：高 18（滚雪球带进了三维网络、互穿结构的目标）；第 3 批：高 8、无新目标。每次滚雪球扩展约 1 分钟，池子涨到 3563 篇。
  - 筛 90 篇后找到 12/19 目标，**12 篇都被评为“高”**，评分与用户判断一致。
  - 剩下 6 篇排名 81–1189：其中 4 篇在池中没有摘要，只凭标题打分；另外种子增加到 40 多篇后，“共同引用数”被相近但不相关的文章（超重力、真空压力浸渗）抬高，目标被挤后。
  - 2006 年 Al/SiC 微波电路载板一文不在候选池中。
- [x] 改进排序（2026-10-15 用户同意此方向）：
  - **问题 1：滚雪球稀释**。只把“高”当正例往外扩，“低/不相关”评分没用上；共同引用按数量计，种子越多分数越膨胀。这就是信息检索里的查询漂移和自训练中的语义漂移。
  - **问题 2：缺摘要的文章翻不了身**。
    - 原因一：OpenAlex 本身缺摘要（Elsevier 2022 年底起不再提供；早年文章和部分会议、IEEE 文章的出版商没交给 Crossref）。这是推断，4 篇目标各属哪种待核对。
    - 原因二：我们的流程。`fill_abstracts` 只对已选进当批的 30 篇运行，排序却要用摘要做检索式匹配，形成死循环：缺摘要 → 分低 → 进不了批次 → 一直不补。
  - 方案：改用**持续主动学习（CAL）**，即系统综述筛选的标准做法，同时锚定原始意图，并做归一化。
    1. [x] **先补摘要再排序**（2026-10-15）：每次出下一批前，给排名前 150、缺摘要的候选补一次摘要（30 秒预算，每篇只试一次），补到后重算分数。
    2. [x] **共同引用归一化**：离线比较后**不用 IDF 加权**（剩余目标反而更靠后：前 60 名 0 篇），改用第 3 条的锚定方式。
    3. [x] **锚定原始意图**（2026-10-15）：用户种子的参考文献每篇计 1；只有滚雪球种子引用的参考文献，按“几篇种子共同引用”计 1/3、2/3、1。第一批仍用公式“锚定共同引用 + 2 × 完全匹配的检索式”。
    4. [x] **CAL 排序**（2026-10-15）：纯 Python 逻辑回归。正例为“高”和种子，反例为中/低/不相关，再随机取 100 篇未筛的当反例；特征为标题加摘要的词（TF-IDF）、锚定共同引用、检索式匹配、有无摘要。正例至少 3 篇、反例至少 5 篇才启用，之前用公式。每批重训，训练加打分不到 1 秒。
       - 离线验证（SiC/Al 实跑的池子 3563 篇和已有 90 条评分，剩余 6 篇目标的排名）：旧公式 [18, 39, 68, 70, 98, 1196]；IDF [63, 94, 109, 124, 155, 723]；只锚定 [4, 18, 43, 83, 87, 2175]；CAL + 锚定 3 组随机数分别为 [9, 19, 30, 38, 52, 56]、[5, 18, 23, 27, 63, 181]、[5, 16, 30, 33, 40, 64]；写进代码后重放为 [10, 22, 27, 33, 44, 62]。“中”算反例比算正例好。
    5. [x] **停止规则**（2026-10-15）：改为拐点法，最近一批“高”的比例不到此前最好一批的 1/6 就建议停止；原规则数“高+中”，相邻课题让“中”一直不少，从未触发。回放：PDC 在第 4 批（120 篇，已找到 23/26）建议停止；SiC/Al 到第 5 批仍不停止（期间每批都还有新目标），两者都合理。
    6. [x] **提速**：请求改为并行、引用查询先问数量再拆分、补摘要各来源同时问（见下方提速第一、二步）。
  - [x] 实跑评估（2026-10-15，SiC/Al，同样的问题、8 组检索词、3 篇种子；Agent 只按摘要评分，筛完才看目标）：
    - 读到第 30 / 60 / 90 / 120 / 150 篇时找到的目标：旧方案 6 / 12 / 12（筛 90 篇停止）；**新方案 8 / 11 / 15 / 16 / 17**（共 19 篇目标）。
    - 新方案还没找到的 2 篇：1 篇是 1990 年代的经典论文、没有摘要，目前排在第 35 名，下一批就会出现；另 1 篇（2006 年微波电路载板）不在候选池里。
    - [x] 不在池里的那篇（10.1109/tepm.2005.862627，空气中无压浸渗做微波电路载板，很对题）的原因（2026-10-15 核实）：标题和摘要只写“Al”，没有“aluminum”，核心词“aluminum SiC”把它挡在引用路线之外，关键词路线的检索词也多写“aluminum”。修复：核心词支持 `|` 表示任意一个（`Al|aluminum|aluminium SiC` → `(Al OR aluminum OR aluminium) AND SiC`，OpenAlex 支持）；技能文档提醒检索词照顾缩写和英式拼写。用它和种子共有的 5 篇参考文献实测：改前引用路线 446 条、不含它；改后 1000 条、含它。
    - [x] 引用路线碰到 1000 条上限时，把这组参考文献对半拆开重查，直到单篇；单篇仍超限时按被引数从高到低截（2026-10-15）。用微波载板那篇和种子共有的 5 篇参考文献实测：原来截在 1000 条，现在取全 1171 篇，耗时 80 秒（拆开后的子查询在同一线程里串行）。
  - [x] PDC 气凝胶辅助测试集验收（2026-10-15）：同样的问题和 3 篇种子，年份到 2021；8 组检索词和 2 个核心词由 Agent 按问题自拟（用了 `|` 写法），Agent 按测试集规则评分、筛完才看目标。
    - 读到第 30 / 60 / 90 / 120 篇找到目标 9 / 18 / 22 / 23 篇（共 26 篇）；此前只用关键词时候选池里一共只有 17 篇。边缘文章找到 4/18 篇（不要求）。
    - 找到的 23 篇里 21 篇评为“高”，2 篇评为“中”（SiC 纳米纤维气凝胶看不出路线；常压干燥的杂化凝胶 ambigel）。
    - 漏掉的 3 篇都没有摘要，排在第 172–455 名：补摘要只在全体前 150 名里挑，而缺摘要的文章正因为缺摘要才排得低，永远轮不到。未筛的 1469 篇里 607 篇缺摘要。
    - [x] 修复：改为在缺摘要的文章里按排名取前 150 篇补。用这个会话模拟：补 1 轮（约 35 秒，补到 120 篇，Elsevier 的靠 Scopus）后这 3 篇从第 203、96、383 名升到第 65、1、98 名。
    - 耗时：建池 59 秒；三次滚雪球扩展分别 128、45、18 秒（最后一次已改为并行请求，但新种子也少），排序和补摘要 29、43、6 秒。
  - [x] 提速第一步（2026-10-15）：OpenAlex 按 50 个 ID 分块的请求改为 4 线程并行（`_by_filter`、`_citing`、`_cites_refs_on_topic`）。
  - [x] PDC 重跑（2026-10-15，修复补摘要后；已评过的文章沿用上次评分，新出现的由 Agent 按摘要评分）：读到 30 / 60 / 90 / 120 / 150 篇找到 9 / 15 / 18 / **24** / 24 篇，150 篇时停止规则触发（最后一批只有 1 篇高）。
    - 最终多找到 1 篇（SiC/C 气凝胶），但 60、90 篇时比上次少 3–4 篇：补摘要范围扩大后，几百篇带上摘要的多孔 PDC 等相近文章进入竞争，把目标往后挤。评分沿用，差异只来自排序。
    - 仍漏 2 篇，都已补到摘要但排在第 82、268 名（SiC/莫来石气凝胶；吸附卷烟烟气的 Si/O/C/N 气凝胶），用词和其他文章差别大。
    - [x] 离线比较后加入标题词特征（见本节最后一条“收尾”）。
  - [x] 测试集规则修订（2026-10-15，用户决定）：前驱体是先驱体聚合物（聚倍半硅氧烷、聚碳硅烷等）的气凝胶，热解或碳热还原都算 PDC 路线目标；没有先驱体聚合物的杂化凝胶（酚醛、间苯二酚-甲醛与二氧化硅）碳热还原仍算边缘。核对 18 篇边缘文章，无需调整。
  - [x] 提速第二步（2026-10-15）：
    - 引用查询先问总数，超过上限直接拆分、各轮并行（同一组例子 80 → 33 秒）；PDC 第一次滚雪球同样 11 篇新种子、新增 453 篇，扩展 128 → 36 秒。
    - 补摘要改为各来源同时问、先答先用（不再截断，用户 2026-10-15：摘要很重要，不能为提速少补）。快速检索里锂金属负极一组原来 18 秒，其中 13 秒是等没有 Key 的 Semantic Scholar，而 Scopus 1.5 秒就给了。
    - 快速检索耗时实测（每组 10 条）：发现引擎 3–5 秒，补摘要 2–14 秒，期刊分区首次 1.2 秒，其余不到 0.1 秒；目前只查 OpenAlex。
    - 改为同时询问后复测（2026-10-15）：四组 7.0–9.2 秒，锂金属负极一组 18.2 → 8.6 秒（补摘要 13.5 → 1.4 秒）；现在最慢的是发现引擎（4–7 秒）。
  - Semantic Scholar API Key：用户申请过，没有通过（2026-10-15）。不再指望它：补摘要已改为各来源同时问，没 Key 的 Semantic Scholar 慢也不再拖住别的来源；检索仍只靠 OpenAlex，第二个数据源以后另找（Crossref 慢且噪音多，已试过）。
    - 找到的 17 篇里 15 篇评为“高”。2 篇评为“中”（Al-40Si 在空气中高温自发浸渗；振动辅助浸渗），用户认为相关，说明 Agent 对“中”的把握偏严，可在技能文档里提示边界情况算“高”。
    - 建池 77 秒，池子 1352 篇；之后 4 次滚雪球分别新增 1466、433、716、211 篇，最后 4178 篇。每次“取下一批”的耗时没有记录，下次给 `rounds` 加上秒数。
    - 第 4、5 批里高相关明显变少（8、11 篇），混入超重力、压力浸渗、铜基等相邻课题，停止规则还没有触发。
- 原方案（保留备查）：
  1. **开始**：Agent 给出问题、4–8 组英文检索词、1–3 个核心词和种子 DOI。插件对每组检索词取 100 条原始候选（不截断），再做共同引用扩展，合并、去重、打分。
  2. **分批筛选**：按分数每次给 Agent 一批（默认 30 篇，带摘要），Agent 用 `litloop_screening` 存相关度和理由。
  3. **滚雪球**：新评为“高”的文章自动加入种子，重新做共同引用扩展、重新打分，再给下一批。
  4. **停止**：最近一批几乎没有新的高、中相关文章，或者已经筛了 200 篇时，建议停止并说明原因。
  5. **覆盖率**：给了必找清单时，报告每篇的状态（不在池里 / 在池里但排名靠后 / 已筛，评为什么）。
  6. 工具：新增 `litloop_deep_search`，取代只返回 DOI 列表的 `litloop_expand_citations`，工具总数保持 20 个。
  - [x] 收尾（2026-10-15）：排序模型加入标题词特征（每个标题词另计权重 0.3）。用两次实跑会话离线比较“剩余目标进前 60 名的篇数”，四个检查点合计：现模型 13、标题含核心词 15、标题词 18、两者都加 19（最差排名更差）。PDC 读完 4 批后剩下 2 篇目标从第 298 名内升到第 1、12 名；SiC/Al 基本持平。README 更新为阶段 2 已验收。

## 2026-10-15：修代码审查中两个紧急问题
- 深度检索中没有 DOI 的文章评分后读不回来，每批都会被重新推送（SiC/Al 池里有 58/3563 篇）。改为按标题对应回池中的条目。
- Semantic Scholar 批量补摘要按 500 篇分块（接口上限），回复不是列表时停止请求、不崩溃。为“排序前先补摘要”做准备。
- 各加 1 个测试，确认修复前失败、修复后通过。

## 2026-10-15：CHARTER 改为纲领
- 用户确认它是纲领：只写痛点、原则、验收标准、测试集角色和各阶段设计要点；路线进度不再写在那里，统一记在本表。
- 更新了已过时的内容：查不全列为第 4 个痛点；场景 B 的验收改为“主测试集目标全部找到”；阶段 2 写成引用耦合 + 滚雪球 + 防漂移的设计。

## 2026-10-15：修检索的候选池和过滤器
- 用两个测试集各 8 组检索词验证：原始候选卡在 20 条；连字符规则误删目标（Al-Si-Mg 对 Al-Mg-Si）；去离题只凭残缺摘要，误删目标。
- 20 条上限来自 easyseek `quick` 深度，提到 100（easyseek 78642c5）。只放大候选池时，原始候选里的目标明显变多，但最终数量不变，说明瓶颈在过滤器。
- 去离题和连字符规则改为分档排序、不再删除：完整匹配 → 缺词组或只有标题可判 → 有摘要但命中不足。化学式和带数字的连字符词不算词组；长词做简单词干截断；各种破折号统一处理；按被引或日期排序时在档内排。
- 结果（只看前 25 条）：SiC/Al 10 → 12/19，PDC 气凝胶 16 → 17/26。剩下的目标大多不在原始候选里，要靠阶段 2。

## 2026-10-15：阶段 2 第 1 步，建立测试集
- 摸底实验（2026-10-15）：从 SiBCN 的 2 篇种子出发，看 5 篇目标各靠什么能找到。
  - 沿引用走一步（参考文献 + 施引文献，共 257 篇）：0/5。
  - OpenAlex 相关文章、Semantic Scholar 推荐：0/5。
  - 和种子有共同参考文献：3/5（分别重叠 29、6、5 篇）。
  - 7 组关键词检索：2/5，恰好是共同参考文献找不到的那 2 篇。
  - 结论：关键词检索和“共同参考文献”互补，阶段 2 两者都要。
- 决定测试集方案（2026-10-15，用户同意）：
  - **主测试集**：用户 Zotero 的「SiC/Al」分类（铝合金无压浸渗 SiC 预制体，22 篇，1991–2025）。主题集中，相关性由用户自己判定，也能评判噪音。
  - **辅助测试集**：综述 Polymer derived ceramic aerogels（10.1016/j.cossms.2021.100936）的参考文献，筛掉综述、书籍和离题文献后使用，只测召回率。
  - **SiBCN 7 篇**：文章分属几个子问题，只用来观察，不用来验收。
  - 以后再加：金属/陶瓷互穿复合材料综述（10.1016/j.ceramint.2021.09.232），作为宽课题测试集。
- Zotero「LitLoop 测试 / 深度检索 · SiBCN」（种子 2、目标 5），以及 `tests/acceptance/sibcn_deep_search.json`（2026-10-15）。
- 主测试集（2026-10-15，用户确认问题和种子）：`tests/acceptance/sic_al_infiltration.json`，Zotero「LitLoop 测试 / 深度检索 · SiC/Al」（种子 3、目标 19）。
  - 种子按年代和预制体类型错开：2000 年颗粒预制体浸渗机理、2006 年三维网络预制体、2025 年粘结剂喷射打印预制体。
  - 稻壳灰双层预制体那篇（2015）一度存疑，看摘要确认是一步无压浸渗，保留为目标。
- 辅助测试集（2026-10-15）：`tests/acceptance/pdc_aerogel_review.json`。综述 148 篇参考文献，OpenAlex 能取到 141 篇，全部归类：种子 3、目标 26、边界 18、排除 94，排除原因逐篇记在文件里。
  - 用户决定：碳热还原路线做的 SiC/Si3N4 气凝胶算边界，不作为目标。
  - 4 篇没有摘要的用 Scopus 补全后判断：3 篇是碳热路线，归边界；静电纺丝 SiC 纳米纤维气凝胶推断为先驱体路线，归目标，文件里注明是推断。
  - 这组文章不在用户的 Zotero 库里，所以只存 JSON。
- SiBCN 测试集的 JSON 标注为“跨子方向，仅观察”（2026-10-15）。

## 2026-10-12 ～ 10-13
- 用 SiBCN 课题验收阶段 1：6 篇走完“检索 → 筛选 → 下载 → Zotero”。修复了验收中发现的问题：
  - 同名文件被当成另一篇论文的 PDF；文件名改为包含 DOI（44feb31）。
  - Zotero 改为本地写入；localhost 强制走 IPv4，单次推送从十几秒降到约 4 秒；空附件检查（55dbdf2）。
  - 预印本并入正式版、连字符词组、垃圾标题、无 DOI 期刊名提示、筛选编号、命令行默认目录（b9474d2）。
- CI 在 3 个系统 × 3 个 Python 版本上全部通过（c4b4349、6819595）。
- README 重写并加上项目状态（a32796c、6c1c3b7）；新图标（04b1fb1）。
- 本机：虚拟环境改为 `~/.mcp-envs/litloop`，清理 scansci 残留。

## 2026-10-11：下载耗时对比（2026-10-26 从本地 perf-logs/ 补记）

原来只放在本地没进仓库的 `perf-logs/README.md`，2026-10-26 整理工作目录时原样移到这里；文中的 `timed.py`、`bench.py`、`before/`、`after/` 日志随那个文件夹删除（已移进回收站）。

计时方式：`timed.py` 记录插件日志的时间戳；表中“用时”= 从开始比对来源（Racing）到下载完成，不含 Python 启动。
`before/` 是优化前的日志（只有 AIP、Springer、Science 带时间戳），`after/` 是优化后的日志。
`bench.py after name=DOI ...` 可重跑：会先把已下载的 PDF 临时挪开，测完放回。

| 出版商 | 优化前 | 优化后 | 说明 |
|---|---|---|---|
| Springer | 23 s | 9 s | doi.org 走代理、Springer 走代理例外 |
| Nature | 26 s | 15 s | 同上 |
| Wiley | 143 s（两个窗口） | 71 s | 网络重试，不再换窗口 |
| ACS | 122 s | 97 s | 浏览器立即启动，不再白等 25 s 的直连 403 |
| AIP | 104 s | 107 s | 省下 18 s，但 AIP 页面本身更慢（波动） |
| Elsevier | 24 s | 34 s | 网络波动 |

before 中没有时间戳的几家（Elsevier、ACS、Wiley、Nature），“优化前”取自当时 `one.py` 的总计时，口径相同。
`after/aip_run1_with_bug.txt` 是第 2 项优化初版（25 s 找链接上限）导致失败的那次，已修正。

## 2026-10-11
- 改名 LitLoop（0c680d7）。
- 筛选记录工具（c3eba9a）；摘要补全与清洗（0de4af9）。
- 检索：真实被引数、排序、离题过滤、期刊分区过滤、撤稿标记与本地 Retraction Watch（05aeb78 … 1eb3d0b）。
- 独立仓库、`scripts/deploy.py` 一键安装（01c34cf）、Zotero 推送（2afcd43、141193a）。
- 出版商下载修复：机构登录、Springer、RSC、浏览器提速等（b0306ec … 08cc284）。

## 2026-10-07 ～ 10-08
- 在原项目基础上修复机构登录、Sci-Hub 无浏览器模式等，详见 [NOTICE](NOTICE)。

## 2026-10-19：新文献重测（第二轮，20 篇，保存位置临时改到空文件夹）

- 背景：原 20 篇里 18 篇已在 10-17/18 下到，待下载列表和下载缓存都会把它们当成“已完成”，测不出用时。改法：保存位置临时指到空文件夹，清掉这 20 篇的下载缓存（缓存只是加速记录，不动已下载的 PDF 和下载记录），用“粘贴 DOI”重新提交。顺带发现两个 bug（见待办池「下载」）：换保存位置后旧文件的缓存仍判“已完成”；粘贴时“已下载过”的提示把“下载记录里有”和“文件还在”混在一起说。
- 结果：共 1769 秒（约 29.5 分钟），18/20 篇成功（SSRN 用户跳过，Springer 书章按预期判“学校没有订阅”）。对比 10-18 那次 14 篇 2444 秒。
  - 查 OA 链接 0 秒（缓存命中）；开放获取一轮 35 秒 3/4 篇（10-17 那次 110 秒）；Sci-Hub 一轮整轮跳过（补到年份后 20 篇都是 2024 年以后发表）。
  - 逐篇：Elsevier 8 篇 28–81 秒；Wiley 186 秒（第一轮打不开白等 43 秒 + Cloudflare 验证等用户约 2 分钟）；Springer 书章 250 秒失败（10-18 是 360 秒）；SAGE 102 秒、T&F 91 秒、IOP 157 秒（10-18 是 228 秒）、ACS 84 秒；Nature 16 秒直接下载；SSRN 450 秒后用户跳过（10-18 是 1001 秒）。
- 查明的两个根因（TODO「重测发现的其他问题」）：选机构慢是 Playwright `fill()` 自带的可交互等待（最长 30 秒），不是选择器轮询的问题；跳过 SSRN 后等 101 秒，是 `sources/instsci.py` 的 WebVPN 登录循环仍用 `page.wait_for_timeout`，10-18 修第三篇卡死时这一处漏改。
- 连通性排查：SSRN 从校园网直连/当时测的 HTTP 代理都连不上（curl 直连超时、HTTP 代理连接被拒），用户的浏览器开代理能秒开 → 已把 `ssrn.com` 加进 `host_proxy_hosts`。另用 curl 测了出版商、登录跳转、检索接口、Sci-Hub/LibGen 共约 50 个域名的直连/HTTP 代理/SOCKS 代理连通性（一次性快照，访问规则会变，不记录在此）：CARSI（`ds.carsi.edu.cn`）和 arXiv（`export.arxiv.org`）直连不通、代理可达，是否也加入名单待用户确认。

## 归档：2026-10-19 重构前的 TODO 原文

2026-10-19 用户要求重构 TODO：已完成的条目全部移出，原文（「正在做」起）照录于此，各项的做法和结论见上面对应的节。

<details>
<summary>展开原文</summary>

### 正在做

**当前：下载提速与实测**（2026-10-17 起，详见「接下来」，下次从「下次接着做」开始）。已完成的实验结论和决定见 [docs/DECISIONS.md](docs/DECISIONS.md)。

### 接下来

**下次接着做（2026-10-17 晚定）**
1. [ ] 重测「下载测试 · 新文献（2024–2026，20 篇）」剩下的 17 篇（app 已是最新代码：分段计时、2024 年起不查 Sci-Hub、学校通道看门狗、取消即停）；按 `[timing]` 日志给每段、每篇用时表，再定下一步优化。
2. [ ] 用计时日志查开放获取一轮 110 秒花在哪（查 OA 链接、Wiley 浏览器兜底），以及 about:blank 久等。
3. [x] T&F 书第一阶段跳过官网（2026-10-18 用户同意）：`publisher_site_skip_prefixes` 默认 `["10.1201", "10.4324"]`，这些 DOI 第一阶段不开出版商官网，直接由免费来源和学校通道处理。同日：官网浏览器打开的是 Chrome 自己的错误页（无法访问、超时）时当场放弃该网站（SSRN 在用户那里显示访问超时；直连和代理 curl 都在 1 秒内返回 403 的 Cloudflare 验证）。
   - 重测记录（10-17 晚、10-18 中午两轮，及据此做的修改）见 DECISIONS「2026-10-18：新文献下载重测」。
4. [ ] 之后：大清单分队列；app 里检索实测（用户需重新登录 `claude` 命令行）；Zotero 写入实测；翻译实测。

- [~] app 里发起检索（2026-10-17 用户定：app 把表单发给 Agent，就像对话一样）：「筛选」页右上「新建检索」，表单含问题、纳入标准、快速 / 深度与规模、年份、中科院分区 / JCR / 预警期刊、种子 DOI 与 Zotero 分类；`agent_runner.py` 用 `claude -p --output-format stream-json` 从标准输入发出，只允许 LitLoop 工具和技能；页面显示 Agent 当前在调用什么，结束后「查看结果」打开它保存的筛选会话；Agent 命令和参数在设置「Agent」里可改。已在浏览器里走通“发起 → 失败提示”（本机 `claude` 命令行登录已过期，提示用户登录）；真实检索待用户登录 `claude` 后测。

- [x] 下载页「粘贴 DOI」（2026-10-19 用户要求：原来只能从筛选会话选中下载）：粘贴任意文本，认出 DOI、doi.org 和出版商链接里的 DOI、arXiv 编号，边输边显示认出几篇、几篇已下载过、几行认不出，命名后开始下载。见 DECISIONS。待重启 app 后实测。

**DeepSeek 验收（2026-10-19，复核 `d06654a..6ebc61d`；已逐条核实，按此顺序改）**
1. [x] Elsevier 异步 PDF 捕获按 2 元组解包 3 元组，CLI / 批量的学校通道必失败（合并带来）。
2. [x] “页面仍在卖这篇”误判（“Get access through your institution”、推荐文章的 Purchase PDF）；随“先看页面状态再决定”一起改，见 DECISIONS「出版商官网：先看页面说什么」。
3. [x] 最终失败原因取最后一条通道，不按 `_FAILURE_ORDER` 选最说明问题的一条。
4. [x] 同一篇重试时，上一轮迟到的通道把步骤和错误写进新的 `DownloadAttempt`（按 DOI 反查登记表）。
5. [x] app 的大批量任务（>30 篇，走车道）拿不到失败原因和“尝试经过”（MCP 出口剥掉 `attempts` 时一起剥了）。
6. [x] `main.py publisher-batch` 读不存在的 `summary["results"]`，永远报 0 篇。
7. [x] 还有三处开浏览器不带所属文献：`_batch_institutional_phase`、`pipeline._inst_fetch_chunk`、`pipeline._si_one`。
8. [x] Sci-Hub 池线程复用一个浏览器，按篇的所属与共享冲突：跳过 A 可能关掉 B 正在用的浏览器。
9. [x] `paywall` 规则匹配到 Unpaywall（没填邮箱被说成需要订阅）；`download exception` 等内部原因补文案。
10. [x] 合并后学校登录窗口跟随 `browser_headless`，改为始终可见。
11. [x] `test_login_no_access` 会真的联网。
12. [x] 回归测试补齐（随各项）；`institutional_download` 成功后清“学校没有订阅”的记录（2026-10-19）。
13. [~] 小问题：重复的 `if not pdf_bytes` 块（已删）；`_SESSION_LOCKS` 超过 50 个时清掉空闲的（已改）；下载成功时清掉跳过标记（已改）；`instsci_bridge.try_institutional` 已无调用方（随“去掉 publisher_batch 这条路”删）；`not_entitled_after_login` 只记事件、没写进失败原因（同上，这条路之后去掉）。

- [x] 下载页“跳过这篇”“取消下载”点了立即显示“正在跳过…”“正在停止…”（2026-10-19 用户提出：原来要等几秒才有变化）。
- [x] 逐篇下载排队时如实说明（2026-10-19 用户发现：没查 Sci-Hub 的新文献也写“Sci-Hub 未找到”）：查过没找到写“Sci-Hub 未找到”，按年份跳过的写“发表较新，不查 Sci-Hub”。
- [ ] **去掉 `publisher_batch` 这条路**（2026-10-19 用户同意记下、之后做）：MCP 批量下载非车道模式的第二阶段（`_batch_institutional_phase`）改用 app 在用的下载引擎（学校通道、登录状态、失败原因都能用上）；`litloop publisher-batch` 改为调用同一引擎或删除；`instsci_bridge` 已无调用方，一并删。原因见 DECISIONS「publisher-batch 验收」。
- [x] Agent / 命令行的下载在 app 下载页也看得到（2026-10-19 用户定：只做这一步，随后用户要求把旧的“LitLoop · 进度”小窗口整个删掉，已删）：`/api/downloads` 的 `external`，下载页顶部显示任务、进度、当前文献和登录提示，只显示不能控制。
- [x] Springer 选择机构页搜学校约 30 秒（11:47:26 → 11:47:57）：改为填完学校名后每 0.5 秒看一次结果、出来就点，并记录每个输入框用了多久；下次实测看效果。
- [x] “app 的登录提示晚 36 秒”是误读：提示的 `since` 每次心跳都被刷新，11:48:39 只是读文件那一刻的心跳；提示 11:48:03 就有了。`since` 改为只记第一次出现。
- [x] “粘贴 DOI”认 PDF 里复制来的 Unicode 连字符和不换行空格；认不出的行（整段参考文献、只有标题）点「按参考文献查找 DOI」用 Crossref `query.bibliographic` 查，标题词 85% 以上出现在这一行才算，列出标题供核对（2026-10-19，盘点残留代码时由 `normalize_doi_unicode`、`search_by_title` 得到的启发）。
- [x] 删除没人用的代码（2026-10-19，清单见 DECISIONS「删除没人用的代码」）。
- [ ] 以后用得上的现成代码（2026-10-19 盘点）：`deps.is_feature_available` / `embedded_tor.is_tor_installed` 可做首次引导里一直没做的“可选组件”一步；`extractors.extract_figures` 留给“分析归纳”；`progress_reporter.elapsed_sec` 可给 app 里“Agent 正在下载”加已用时间。
- [x] Sci-Hub 一轮前不重复探测镜像（2026-10-19）：测速有新鲜结果时先试它选的镜像，探测放后台、同时只跑一个。
- [x] “粘贴 DOI”进来的文献没有年份（2026-10-19）：任务开始时向 OpenAlex 补查（每 50 篇一次，最多等 10 秒，查不到就不管），写回任务文件并交给 Sci-Hub 的年份判断，Sci-Hub 按年份跳过不起作用：解析时顺便查年份（Crossref / OpenAlex）。

**还没做的（从 2026-10-17 的计划里留下）**
- [ ] 批量引擎：浏览器下载超过竞速时限后“迟到的成功”没算进车道结果，冷却重试又下了一遍（ceramint.2024.08.002）。（2026-10-18 从 DECISIONS 移回）
- [ ] 下载慢：开始前用 Crossref / doi.org 验证 DOI（不存在的 DOI 跑完了所有车道）；车道不必等整批走完；Sci-Hub 镜像找到 PDF 但传输慢时被 45 秒窗口判失败；arXiv 进度用编号汇报、下载任务对不上 DOI。（2026-10-18 从 DECISIONS 移回）
- [ ] 大清单（>30 篇）：先摸底分组（开放获取 / Sci-Hub 有 / 需学校权限，后者按出版商细分），app 里分成几个队列，每个队列写明怎么下，用户逐个队列点下载。
- [ ] 可视化 app 1 期继续：学校认证（选学校、弹窗登录、试下载一篇订阅论文）；之后深度链接、完成通知、安装包与自动更新（见待办池 12）。
- [ ] 阶段 2 剩余：速度（每轮 30–55 秒主要花在补摘要上，先从这里下手：扩展与补摘要并行、OpenAlex 按参考文献缓存）；深度检索 → 批量下载 → 按分类推送 Zotero 走通一次。
- [ ] 类别多、彼此引用少的课题怎么照顾到每一类（见待办池 11）。

### 待办池

**代码评审改进（2026-10-18，DeepSeek 通读代码后的评审；用户同意按下面顺序穿插进行，主线下载实测不中断）**
已抽查属实：2（降级检索不分档）、7（实际只有一个检索源）、13（写死路径、User-Agent 四种版本）、1（两套 publisher_batch，3079 / 2460 行）。
1. [x] **常量漂移 + README 检索源表述**（评审 13、7）：User-Agent 只剩一处、发布检查查写死路径。详见 DECISIONS「代码评审改进（第一轮）」。
2. [x] **降级检索质量断层**（评审 2）：两条退路都经过 `search._tidy`。详见 DECISIONS「代码评审改进（第一轮）」。
3. [x] **下载状态显式化**（评审 3）：每篇一个 `DownloadAttempt`，浏览器归属到文献。详见 DECISIONS「代码评审改进（第一轮）」。
4. [~] **失败原因让用户看得到**（评审 4；随 3 的第④步实现，待真实失败验收）：浏览器和学校通道的失败常只剩一行日志；每个来源为什么失败统一到 `error_text.py` 分类，写进下载任务的 `items[].error_text`，app 详情页说清“哪条路、为什么、下一步”。借下载实测的失败样本验收（无权限、超时、验证码各一）。和 3 一起做。
5. [x] **CI 加前端和 Rust 检查**（评审 10）。详见 DECISIONS「代码评审改进（第一轮）」。
6. [x] **app 与后端类型对齐**（评审 9）。详见 DECISIONS「代码评审改进（第一轮）」。
7. [~] **合并两套出版商下载模块**（评审 1；2026-10-18 代码已合并（93d2245 + 下一提交，见 DECISIONS「合并两套出版商下载模块」），待真实单篇、批量各下一次验收）：`publisher_batch.py` 与 `institutional/publisher_batch.py`、两份 `publisher_profiles.py`，调用交叉；以根目录为唯一实现，把 `institutional/` 独有的学校登录判断、等待用户逻辑并进来，分两次提交（先合并行为 + 测试，再删文件）。不能直接删 `institutional/`，两边各有独有修复。验收：全部测试 + 真实单篇、批量各下一次，`test_checkout_sync` 不报漂移。
8. [x] **排序增量计算**（评审 6；2026-10-18 完成，结论见 DECISIONS「排序增量计算」：每轮 30–55 秒的大头是补摘要，排序本身只有几秒；检索词命中和分词改为按文章缓存）：`deep_search._score` / `_features` 每轮全池重算分词、拼写归一、TF-IDF，池子 1800–7400 篇时排序 30–55 秒；缓存进 pool state 只算增量。验收：回放耗时降一半、找到目标的曲线不变。
9. [x] **app→Agent 协议**（评审 11）：会话 ID 只认会话工具，空闲停止。详见 DECISIONS「代码评审改进（第一轮）」。
10. [~] **补测试空洞**（评审 14；2026-10-18 第一批完成（Antigravity，已审）：`test_schools`、`test_resolver`、`test_session_broker`、`test_pdf_ownership` 共 44 个纯函数测试，不联网、不读本机设置；其余模块待补）：`schools`、`resolver`、`session_broker`、`publisher_access`、`publisher_pdf_router`、`session_store` 等约 20 个模块测试里没出现；先补四个纯函数级的：学校列表解析、标题→DOI、会话状态机、PDF 归属校验。
11. [ ] **类别多的课题建池**（评审 5）：稀土测试集漏的 7 篇里 3 篇不在候选池，是建池问题不是排序问题；离线对比“每个子方向单写检索词”和“按类别配额出批”，看读到第 60 篇找到几篇目标。
12. [ ] **安装包与自动更新**（评审 12）：`tauri.conf.json` 的 updater 为空；按 CHARTER 定的 PyInstaller sidecar + 安装包 + 自动更新做，不换方案。
13. [~] **停止规则校准**（评审 8；2026-10-18 开始攒数据：每轮记下规则和估计（`stop_checks`），`scripts/stop_calibration.py` 汇总，评测工具加 `--past-stop` 读过停止点；现有 2 个停止点，见 DECISIONS「停止规则校准」）：1/6 拐点和 `remaining_estimate` 未验证；先把每次“建议停止”时的估计和之后实际又找到的篇数记下来，攒够十几次再调，现在不改。
- [x] README 改版（2026-10-18 用户定：以桌面 app 为主角）：README 475 → 255 行，写为什么用它、一次完整的流程、app 四个页面、深度检索怎么查全（附验收结果）、下载怎么拿到全文（附 10-18 实测）、安装与启动；详细内容移到 `docs/AGENT.md`、`docs/DOWNLOAD.md`、`docs/CONFIG.md`；四张 2x 截图在 `assets/screenshots/`（筛选用稀土正式检索，设置截网络页，不含邮箱和 Key）。下载、Zotero 两张里的会话名是“下载测试”，用户下次正式下载后可重截。
14. [x] **TODO 分家**（评审 15；2026-10-18：TODO 338 → 69 行，已完成的实验结论、用户决定和「已完成」一节移到 `docs/DECISIONS.md`，按主题和日期排列；AGENTS.md 同步）：已完成的实验结论和用户决定移到 `docs/DECISIONS.md`（带日期），TODO 只留正在做 / 接下来 / 待办池。
- 评审建议不做的：不重写下载引擎；不为统一直接删 `institutional/`；不把排序换成大模型打分；没有测试集不调排序参数。

**评审修改的复核（2026-10-18，DeepSeek Harness 复核 `af88c10..3366aaa`；已逐条核实，按此顺序改）**
1. [x] **常见失败显示“出现意外错误”**（2026-10-18 完成，见 DECISIONS「复核 1–3」）：`no PDF found`、Cloudflare、`no PDF link on page` 不在 `error_text._RULES` 里（已复现，三条都翻成“出现意外错误”）；浏览器通道失败返回 None，`attempts` 里没有原因。改：补规则和 `_FAILURE_ORDER`；`_try_source` 结束时把本线程的 `get_last_error()` 写进这一步；未知原因显示“下载失败”并保留原文。
2. [x] **一篇的错误成了另一篇的失败原因**（2026-10-18 完成）：下载线程自己没跑过浏览器策略，`get_last_error()` 回退到进程级 `_LAST_ANY_ERROR`（已复现），影响最终原因和下一步建议。改：每篇最后一次通道错误存进 `DownloadAttempt`，下载线程从那里读；补两篇并发的测试。
3. [x] **“学校没有订阅”判得太宽、只管一次**（2026-10-18 完成）：官网机构登录走完后，任何失败（没找到链接、下载截断）都记进 `LOGIN_NO_ACCESS`；用一次就 `discard`，成功也不清。改：只有明确无权限（付费墙、NOT_ENTITLED）才记；成功时清；保留到成功或加期限。
4. [x] **线程池里开的浏览器没有所属文献**（2026-10-18 完成：`browser_backend.carry_owner`，Sci-Hub 提交任务经 `scihub._submit`；启动守卫也认继承的所属文献）：Sci-Hub 镜像竞速在 `_RACE_POOL` 里开浏览器，`OWNER()` 为 None，「跳过这篇」关不掉、结束时也不清。改：提交任务时带上 owner（contextvars）；补“池线程开 → 跳过能关”的测试。
5. [x] **登记表清理**（2026-10-18 完成：`_SETTLED` 只留最近 2000 篇；跳过一次就用掉，重试照常下载；登记的浏览器里已死的在下次登记时清掉）：`_SETTLED` 只增不减（字符串，量小但无上限）；`_SKIPPED` 只有 app 任务会清；`_LAUNCHED` 里 owner 为 None 的条目清不掉（同 4）。
6. [x] **排序缓存的内存**（2026-10-18 完成：分词缓存只留当前会话，命中数留 4 个会话；同一会话的 `next` 加锁）：实测 7309 篇约 37 MB（评审估 100 MB 偏高），5 万篇约 270 MB，最多留 4 个会话。改：分词缓存只留最近 1 个会话或按篇数设上限，命中数照旧缓存；同一会话的 `next` 加会话级锁。
7. [x] **不变量测试偏弱**（2026-10-18 完成：晚到结果走完整 `download()`；取消后、被取消的还在收尾时新开的一篇照常下载（取消按任务算，在途的都属于被取消的任务）；池线程复用；看门狗断言只关本篇）：晚到结果没走 `download()`；取消测试没有并发的另一篇；浏览器错误没测全局回退；看门狗测试没断言 owner。各补一条。
8. [x] **失败原因测试**（2026-10-18，随 1 完成）：用 `fail(...)` 调用点的真实字符串做参数化测试（随 1 一起）。
9. [x] **类型对齐测试只查 `Summary`**（2026-10-18，Antigravity，已审：加 `DownloadItem`、`DownloadStep`、`SessionRecord`，`SessionRecord` 补 4 个字段）：加 `DownloadItem`、`DownloadStep`、`SessionRecord`；正则不依赖两空格缩进。
10. [x] **源码卫生检查没进 CI**（2026-10-18，Antigravity，已审：规则在 `_source_hygiene.py`，脚本和测试共用；CI 跑发布检查）：CI 的 test 任务加 `check_release_consistency.py`；UA、写死路径的规则抽成一处，脚本和测试共用，给路径规则补测试。
11. [x] **TODO 分家不彻底**（2026-10-18 完成：3 条没做的移回 TODO；第一轮评审已完成的 6 项在 TODO 里各留一句，详细移到 DECISIONS）：DECISIONS 里还有 3 条没做的（批量引擎迟到的成功、下载前验证 DOI 等、学校认证实测）要移回 TODO；评审 1/2/3/5/9/10/15 补 DECISIONS 记录，TODO 里压成一句加链接（第 3 项一行 1186 字）。
12. [x] **停止规则记录**（2026-10-18 完成：`_stop` 返回 `stop_rule`；回放的估计偏大，汇总时只比记录下来的；“之后找到”不为负）：`_stop` 直接返回 `rule`，不靠中文文案反推；回放用的是最终候选池，估计偏大，输出里注明；“之后找到”在用户改评分时会失真，注明下限。
13. [x] **MCP 批量结果带 `attempts`**（2026-10-18 完成：`server._without_attempts`，单篇下载照旧带）：30 篇约多 20 KB，Agent 用不上；MCP 返回前去掉，app 的任务文件保留。
14. [x] **app→Agent 边角**（2026-10-18，Antigravity，已审）：`tool_use_id` 对不上时退回“最近一次 tool_use 是会话工具”；`agent_idle_minutes` 设 0 被当成 15，定为 0 = 关闭并写进文档。


### 检索（分阶段路线见 CHARTER）
- [ ] 阶段 3：系统综述支持（PRISMA 式统计、纳入排除理由，中断后可续跑）。
- [ ] 阶段 4：定期追踪（保存检索式，只推送新文章）。
- [ ] 中文文献（知网、万方）。
- [ ] 快速检索提速：扩大候选池后单组 5–30 秒，目标 15 秒以内（用户 2026-10-15：不急）。

### 代码审查遗留（2026-10-15 外部审查意见，已逐条核实）
- [~] **`institutional/` 与根目录两套重复模块**（2026-10-18：publisher_batch、publisher_profiles 已合并为根目录一份；`models.py`、`publisher_access.py`、`session_broker.py`、`flaresolverr.py`、`cloakbrowser_compat.py` 的小差异待查）（publisher_batch、publisher_profiles、fetcher 等，都继承自原项目）：根目录版有测试覆盖，但 `sources/__init__.py:1494` 的浏览器兜底下载、`main.py`（fetch、publisher-batch、浏览器配置检查）和 `pipeline.py:582` 实际走 `institutional/`，另有 10 个测试引用它。先比对差异、确认哪套新，再统一，最后做真实下载验证。不能直接删。
  - 初步比对（2026-10-15）：`fetcher.py`、`profile_health.py` 是转发到根目录的薄壳；`http_utils.py`、`publisher_pdf_router.py`、`session_store.py` 两边相同；`carsi_client.py`、`config_adapter.py`、`instsci_bridge.py` 只在 `institutional/`。真正分叉的是 `publisher_batch.py`（根目录 136K 多了页面池、代理槽、Wiley 登录入口等；`institutional/` 107K 却独有 `_is_school_login_host`、`_user_waiting`，可能是学校登录的修复）和 `publisher_profiles.py`（`institutional/` 版多一段机构配方说明），以及 `models.py`、`publisher_access.py`、`session_broker.py`、`flaresolverr.py`、`cloakbrowser_compat.py` 的小差异。统一时要把两边独有的修复合并，不能简单二选一。
- 不做：拆分 `server.py`、`_publisher_strategies_core.py` 两个大文件（继承自原项目，风险大、收益不直接）。

### 可视化 app（2026-10-15 用户确定为后续开发方向，设计见 CHARTER）
- [ ] 术语表（2026-10-16 用户提议并确定，筛选页之后做；设计见 CHARTER）：用户在 app 里增删缩写和同义词，设作用范围；Agent 可建议、用户确认；检索时自动展开并写明用到的展开。可先做配置文件 + MCP 动作，再做 app 页面。
- [ ] 之后：~~下载队列与 Zotero 状态页~~（2026-10-17 已完成）；分析归纳页。

### 分析归纳
- [ ] 从全文抽取要点、做对比表、起草综述。

### 期刊分区插件
见 [litloop-journal-rank 的 TODO](https://github.com/dysprosium231/litloop-journal-rank/blob/main/TODO.md)（机构数据、公开发布前移除分区数据等）。

</details>

