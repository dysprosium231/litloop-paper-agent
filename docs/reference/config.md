# 配置项参考（`config.json`）

所有设置保存在 `~/.litloop/config.json`（可通过环境变量 `LITLOOP_DATA_DIR` 修改根目录），可通过桌面端「设置」页、MCP 工具 `litloop_config` 或命令行 `litloop config-cmd <key> [value]` 查看与修改。

> 下载分层、高校认证、TUN 代理规则以及**批量下载被封 IP 的应对方法**见 [DOWNLOAD.md](download-routes.md)；各外部接口的官方限额与节流依据见 [API_LIMITS.md](api-limits.md)。

## 路径、命名与缓存

| 配置项 | 默认值 | 说明 |
|---|---:|---|
| `output_dir` | `~/.litloop/papers` | 下载的 PDF 与补充材料默认保存目录 |
| `rename_format` | `author_year_title_doi` | 重命名格式：`author_year_title_doi`、`author_year_title`、`zotero`、`year_author_title`、`title`、`doi`、`off`（保持原文件名） |
| `cache_ttl_hours` | `168` | 下载状态缓存有效期（小时），设 `0` 关闭 |
| `search_cache_ttl_hours` | `168` | 快速检索结果缓存有效期（默认 7 天，`sort="date"` 与定期追踪自动绕过），设 `0` 关闭 |
| `abstract_cache_ttl_hours` | `2160` | 跨会话 DOI 摘要本地缓存有效期（默认 90 天，仅缓存非空摘要），设 `0` 关闭 |
| `package_index_url` | 空 | 安装可选组件（版面分析、隔离版 `zotero-mcp` 等）使用的 PyPI 源，可填国内镜像 |
| `update_check_days` | `7` | 检查新版本的间隔天数（仅提示或供应用内更新使用），设 `0` 关闭 |

## 内置 Agent 与外部 Harness

| 配置项 | 默认值 | 说明 |
|---|---:|---|
| `agent_backend` | `builtin` | 桌面端任务执行后端：`builtin`（默认，内置 Agent 直连模型 API）或 `command`（调用外部 CLI Harness） |
| `builtin_agent_preset` | 空 | 内置 Agent 服务商预设 ID（`deepseek`、`qwen`、`kimi`、`glm`、`siliconflow`、`openai`、`anthropic`、`gemini`、`openrouter`、`ollama`） |
| `builtin_agent_provider` | `openai` | 接口协议：`openai`（OpenAI 兼容接口）或 `anthropic`（Anthropic Messages 原生接口） |
| `builtin_agent_base_url` | 空 | 模型接口地址；留空使用对应服务商默认地址（本地 Ollama 如 `http://127.0.0.1:11434/v1`） |
| `builtin_agent_api_key` | 空 | 内置 Agent 的 API Key（本地 Ollama / vLLM 无需填写） |
| `builtin_agent_model` | 空 | 默认主模型名（同时用于对话、阶段 3 对比表抽取与引用核查第 2 层审查） |
| `builtin_agent_plan_model` | 空 | 可选：专用于检索词规划与复杂推理的模型名（留空跟随 `builtin_agent_model`） |
| `builtin_agent_rate_model` | 空 | 可选：专用于大批量摘要并发打分的轻量模型名（留空跟随 `builtin_agent_model`） |
| `builtin_agent_reasoning_effort` | `off` | 对话抽屉思考深度：`off`、`low`、`medium`、`high` |
| `agent_harness` | `auto` | 外部 Harness 选择：`auto`、`claude`、`workbuddy`、`dsh`、`codex`、`builtin`、`custom` |
| `agent_command` / `agent_args` | `claude` / `...` | `agent_harness="custom"` 时启动的外部命令与参数 |
| `agent_idle_minutes` | `15` | 外部 Harness 连续无输出空闲超时（分钟），`0` 为不限 |

## 检索、翻译与定期追踪

| 配置项 | 默认值 | 说明 |
|---|---:|---|
| `email` | 占位值 | 联系邮箱，用于进入 Crossref / OpenAlex / Unpaywall 的 Polite Pool（Unpaywall 必须填写真实邮箱） |
| `openalex_api_key` | 空 | OpenAlex API Key（免费申请，每日 10,000 积分；支持环境变量 `OPENALEX_API_KEY`） |
| `elsevier_api_key` | 空 | Elsevier API Key（用于 ScienceDirect 全文与 Scopus 摘要；支持环境变量 `ELSEVIER_API_KEY`） |
| `springer_api_key` | 空 | Springer Nature TDM 全文 API Key（需机构订阅与 TDM 授权） |
| `springer_meta_api_key` | 空 | Springer Nature Meta API Key（用于补全摘要，免费额度 500 次/日；支持环境变量 `SPRINGER_META_API_KEY`） |
| `core_api_key` | 空 | CORE 开放获取检索 API Key（可选） |
| `search_fill_abstracts` | `true` | 检索结果缺失摘要时自动向 Semantic Scholar / Scopus / Crossref 并发补全 |
| `deep_exact_queries` | `true` | 深度检索额外执行短语 AND 检索并对标题命中整短语加分 |
| `abstract_translation` | `高` | 自动翻译摘要的范围：`高`、`高中`、`all`、`off` |
| `translation_provider` | `builtin` | 摘要翻译服务：`builtin`（复用内置 Agent 模型）、`deepseek`、`deepl`、`agent` |
| `deepseek_api_key` / `deepl_api_key` | 空 | 单独选用 DeepSeek 或 DeepL 翻译时的 API Key |
| `watch_check_days` | `7` | 打开桌面 app 时自动检查定期追踪的间隔天数 |

## 下载策略、高校通道与网络分流

| 配置项 | 默认值 | 说明 |
|---|---:|---|
| `download_strategy` | `fastest` | 下载策略：`fastest`、`oa_first`、`legal_only`（排除灰色源）、`scihub_first`、`scihub_only` |
| `race_mode` / `hedge_delay_seconds` | `hedge` / `1.5` | 单篇竞速模式：`hedge`（按评分错峰对冲级联，显著降低请求量）或 `full`（同时齐发） |
| `batch_default_lanes` | `true` | 批量下载默认启用预分拣与车道调度 |
| `batch_workers` | `10` | 快车道 HTTP 批量并发数（遇到出版商限流或封 IP 时建议调低至 `2`） |
| `request_delay_min` / `request_delay_max` | `2.0` / `5.0` | 请求间随机抖动延迟（秒） |
| `elsevier_api_fulltext` | `true` | 是否通过 Elsevier API 请求全文（遇无全文权限 403 时会自动避让 30 天，摘要仍正常使用） |
| `vpnsci_enabled` / `vpnsci_school` | `false` / 空 | 高校 WebVPN 开关与学校名称 |
| `carsi_enabled` / `carsi_idp_name` | `false` / 空 | 高校 CARSI（Shibboleth）开关与学校名称 |
| `ezproxy_enabled` / `ezproxy_login_url` | `false` / 空 | 高校 EZProxy 开关与登录前缀模板 |
| `institutional_order` | `["webvpn_http", "webvpn_browser", "carsi", "ezproxy"]` | 机构通道依次尝试顺序（未启用的自动跳过） |
| `institutional_step_seconds` | `240` | 单个机构通道最长等待秒数（用户正在登录时自动顺延） |
| `auto_relogin` | `true` | 已有机构 cookie 明确过期时自动打开浏览器引导重新登录 |
| `school_routes_after_publisher_login` | `false` | 已用学校身份登录出版商官网仍无权限时，是否继续尝试 WebVPN / CARSI |
| `publisher_site_skip_prefixes` | `["10.1201", "10.4324"]` | 第一阶段跳过出版商官网直抓、改走学校通道的 DOI 前缀（如 T&F 图书章节） |
| `is_campus_network` | `false` | 当前电脑是否直连校园网（影响出版商直连与分流测速推荐策略） |
| `network_proxy` | 空 | 校园出口代理地址（**仅填学校提供的校园代理**，切勿填写个人代理软件端口） |
| `host_proxy_url` / `host_proxy_hosts` | 空 / `[]` | 分域名代理地址与域名白名单（可在「设置 → 网络」通过 15 站学术分流测速一键生成） |
| `institutional_allow_self_signed` | `false` | 是否允许校园/机构网关使用自签 TLS 证书（默认严格校验；亦可通过环境变量 `LITLOOP_ALLOW_SELF_SIGNED=1` 开启） |
| `browser_backend` / `browser_executable` | `patchright` / 空 | 浏览器驱动后端（`patchright`、`ego-lite` 或已弃用的 `cloakbrowser`）与自定义浏览器路径（留空自动探测本机 Chrome 私有副本） |
| `ego_lite_cdp_url` | `http://127.0.0.1:9222` | EGO Lite CDP 调试地址（仅 `browser_backend="ego-lite"` 时生效，支持端口、`host:port`、`http(s)`、`ws(s)`） |
| `ego_lite_executable` | 空 | EGO Lite 可执行文件路径（留空自动探测） |
| `ego_lite_auto_launch` | `false` | CDP 不可达时是否自动拉起 EGO Lite（仅允许回环地址 `127.0.0.1` / `localhost` / `::1`） |
| `ego_lite_user_data_dir` | 空 | 自动拉起 EGO Lite 时可选传入的 `--user-data-dir` |
| `ego_lite_launch_timeout` | `15.0` | 自动拉起 EGO Lite 后等待 CDP 就绪的超时秒数 |
| `race_grace_seconds` / `race_grace_browser_seconds` | `15` / `180` | 单篇竞速窗口结束后，非浏览器与活跃浏览器通道的晚到宽限秒数 |

## 可选灰色源与 Zotero 归档

| 配置项 | 默认值 | 说明 |
|---|---:|---|
| `scihub_enabled` | `false` | 是否允许 Sci-Hub / LibGen 等来源（**默认关闭**，需用户自行判断合规性并主动开启） |
| `scihub_skip_from_year` | `2024` | 该年份及之后发表的新文献跳过 Sci-Hub 查询（`0` 表示不按年份跳过） |
| `scihub_route` | `direct` | 灰色源网络线路：`direct`、`proxy`（走 `host_proxy_url`）或 `auto`（批量前自动测速选最快线路） |
| `zotero_auto_push` | `false` | 桌面端下载任务完成后是否自动推送至 Zotero |
| `zotero_collection_root` | `LitLoop` | Zotero 默认根分类名（各检索课题子分类建在此分类下） |
| `zotero_mcp_python` | 空 | `zotero-mcp` 所在 Python 路径（留空自动探测本机环境与 `<数据目录>/components/zotero_mcp` 隔离目录） |
| `zotero_push_timeout` | `900` | 单批 Zotero 推送超时秒数 |
