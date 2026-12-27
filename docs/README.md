# 文档与脚本导航

本目录集中存放仓库的深水区参考、工程契约、历史决策记录与发版备忘。每份文档只管一件事，**不跨文件复制同一段内容**。

## 四层文档职责边界

### 1. 门面与在线用户指南（仓库根目录 + `website/`）

| 文件 / 目录 | 读者 | 单一职责 | 不写什么 |
|---|---|---|---|
| [../README.md](../README.md) · [../README.zh-CN.md](../README.zh-CN.md) | 访客、新用户 | 项目定位、核心界面导览、快速安装与 CLI 速查、延伸文档入口 | 完整 `config.json` 键表、详细反爬参数、历史待办流水账 |
| `../website/src/content/docs/{zh,en}/` | 普通终端用户 | 发布于 `litloop.net/docs/` 的双语分步入门与使用教程 | 内部 Schema 细节、源码布局、开发规范 |
| [../CHANGELOG.md](../CHANGELOG.md) | 用户 | 按版本归纳面向用户的新增功能、改进与修复 | 尚未开始的计划、内部重构推理过程 |
| [../PRIVACY.md](../PRIVACY.md) | 用户 | 本地数据存储位置、联网请求触发边界、日志与诊断包脱敏范围 | 配置项教程、接口限额数字 |

### 2. 深水区用户与高级配置参考（`docs/`）

| 文件 | 读者 | 单一职责 | 不写什么 |
|---|---|---|---|
| [AGENT.md](AGENT.md) | 外部 Agent / CLI 用户 | 外部 Agent（Claude Code / Codex / WorkBuddy / DSH 等）接入、22 个 MCP 工具速查、检索过滤与防超时参数 | 产品整体愿景、测试集实验得分历史 |
| [DOWNLOAD.md](DOWNLOAD.md) | 用户 | 多通道下载分层、Elsevier API / WebVPN / CARSI / EZProxy 配置、TUN 代理直连规则、19 家出版商路由表（自动生成）、被封 IP 应对与排障 | 全量 `config.json` 键表 |
| [CONFIG.md](CONFIG.md) | 高级用户、运维 | `~/.litloop/config.json` 全部常用配置键、默认值与作用说明 | 与 `DOWNLOAD.md` 重复的排障教程 |

### 3. 工程契约与专项维护规范（给开发者与编码 Agent 看）

| 文件 | 单一职责 | 关联检查 / 代码入口 |
|---|---|---|
| [../AGENTS.md](../AGENTS.md) | 仓库开发总约定、文档边界、提交前门禁与代码复用铁律 | `CLAUDE.md` 引用此文件 |
| [LAYOUT.md](LAYOUT.md) | `src/litloop/` 各子包与顶层模块的归属契约 | `scripts/check_release_consistency.py` 自动校验 |
| [APP_DATA.md](APP_DATA.md) | `~/.litloop/` 下桌面端与 Agent 共享的文件 / SQLite 格式与 `store.SCHEMA` 契约 | `src/litloop/store.py` · `src/litloop/db.py` |
| [API_LIMITS.md](API_LIMITS.md) | 各外部学术数据库的官方限额、核对日期与 LitLoop 自身节流参数 | `src/litloop/quota.py` · `src/litloop/network.py` |
| [UI_COPY.md](UI_COPY.md) | 桌面端界面中文文案、术语表、标点与错误提示规范 | `app/` 下 `npm run lint:copy` |
| [PLAYBOOK.md](PLAYBOOK.md) | 反爬机制、镜像状态墙（`wall_state`）与 Elsevier 全文权益排查专项维护备忘 | 修改 `sources/scihub*.py`、`browser/`、`elsevier_*.py` 前必读 |

### 4. 项目治理、进度与发版运营备忘

| 文件 | 单一职责 | 不写什么 |
|---|---|---|
| [../CHARTER.md](../CHARTER.md) | 项目纲领：目标、原则、各环节验收标准与**当前有效的设计** | 进度、“已做 / 下一步”、历史修订日期流水账 |
| [../TODO.md](../TODO.md) | **唯一活跃进度表**：路线图状态、正在做、待用户决定、待实测、待办池、推广待办 | 已完成功能的实现细节与实验过程（归档至 `DECISIONS.md`） |
| [DECISIONS.md](DECISIONS.md) | **只追加**的历史决策、设计变更原因与测试集实验记录（带日期与提交号） | 未执行的计划；不改写旧条目 |
| [SIGNING.md](SIGNING.md) | Windows 安装包代码签名方案对比、申请材料与 CI 接入备忘 | 日常使用说明 |
| [DIRECTORIES.md](DIRECTORIES.md) | MCP 社区目录提交元数据与 90 秒演示 GIF 分镜脚本 | 代码规范 |

---

## `scripts/` 脚本用途索引

| 类别 | 脚本 | 用途 |
|---|---|---|
| **提交前与 CI 门禁** | `check_release_consistency.py` | 校验全仓版本号一致、22 个 MCP 工具面、技能生成同步、模块布局登记与源码卫生 |
| | `build_skills.py` | 从唯一源 `skills-src/` 生成 `skills/litloop/*` 与 `zcode-plugin/skills/litloop/SKILL.md` |
| | `import_smoke.py` | 验证仅安装 `pyproject.toml` 基础依赖时全部核心模块可正常导入（CI `base-install`） |
| | `smoke_app.py` | 验证打包后的桌面端嵌入式 Python 环境与核心依赖可用 |
| **打包与发版** | `prepare_release.py` · `build_release.py` | 版本号同步、打 Windows 安装包、精简运行时与生成签名更新清单 |
| | `make_installer_images.py` | 生成 NSIS / MSI 安装向导品牌位图 |
| | `deploy.py` · `install-litloop.ps1` | 面向外部 Agent 客户端的一键本地虚拟环境部署与 MCP/技能注册 |
| **代码表生成** | `gen_publisher_table.py` | 扫描出版商策略自动更新 `docs/DOWNLOAD.md` 中的出版商路由表 |
| | `build_element_table.py` · `build_spelling_table.py` | 生成内置元素符号与英美拼写对照数据表 |
| **检索评测与校准** | `eval_deep_search.py` · `eval_synergy.py` | 在 `tests/acceptance/` 与 SYNERGY 数据集上评测深度检索召回与排序曲线 |
| | `replay_batching.py` · `stop_calibration.py` | 离线重放候选池分批策略与校准停止规则 |
| **运维与批处理辅助** | `canary.py` · `science_login.py` · `sync_checkouts.py` · `update_star_history.py` · `sort_*.py` | 下载通道巡检、双工作区同步与超大规模清单分拣批处理辅助脚本 |
