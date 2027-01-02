# 文档与脚本导航

本仓库按**读者是谁**做物理分层，每份文档只管一件事，不跨文件复制内容。

## 物理目录结构

### 1. 仓库根目录（门面 + 编码 Agent 自动发现入口）

| 文件 | 读者 | 单一职责 |
|---|---|---|
| [../README.md](../README.md) · [../README.en.md](../README.en.md) | 访客、新用户 | 项目定位、核心能力、快速开始与导航（中文主版） |
| [../CHANGELOG.md](../CHANGELOG.md) | 用户 | 按版本归纳面向用户的变更记录 |
| [../PRIVACY.md](../PRIVACY.md) | 用户 | 本地数据位置、联网边界与日志脱敏 |
| [../AGENTS.md](../AGENTS.md) · [../CLAUDE.md](../CLAUDE.md) | 编码 Agent | 开发总约定、提交前门禁与代码复用规则 |

> 普通终端用户的双语分步教程发布于 `litloop.net/docs/`（源文件位于 `website/src/content/docs/{zh,en}/`）。

### 2. `docs/reference/`（给进阶用户查表）

| 文件 | 单一职责 |
|---|---|
| [reference/config.md](reference/config.md) | `~/.litloop/config.json` 配置键、默认值与作用全表 |
| [reference/download-routes.md](reference/download-routes.md) | 多通道下载、高校认证、TUN 代理规则、19 家出版商路由表（自动生成）与被封 IP 排障 |
| [reference/api-limits.md](reference/api-limits.md) | 各外部学术数据库官方限额、核对日期与 LitLoop 自身节流参数 |
| [reference/mcp-cli.md](reference/mcp-cli.md) | 外部 Agent 接入、22 个 MCP 工具速查、防超时参数与 CLI 命令 |

### 3. `docs/dev/`（给开发者与维护者）

| 文件 | 单一职责 | 回答的时间维度 |
|---|---|---|
| [dev/CHARTER.md](dev/CHARTER.md) | 目标、原则、验收标准与明确不做的边界 | **长期不变**（宪法） |
| [dev/TODO.md](dev/TODO.md) | **唯一活跃进度表**：路线图缺口、待实测、待办池、推广 | **现在与未来**（看板） |
| [dev/decisions/2027.md](dev/decisions/2027.md) · [dev/decisions/2026-archive.md](dev/decisions/2026-archive.md) | **只追加**的历史决定、设计变更理由与实验数据 | **已经发生**（档案） |
| [dev/LAYOUT.md](dev/LAYOUT.md) | `src/litloop/` 子包与顶层模块归属契约（由 `check_release_consistency.py` 校验） | 工程契约 |
| [dev/APP_DATA.md](dev/APP_DATA.md) | `~/.litloop/` 下桌面端与 Agent 共享的文件 / SQLite 格式与 `store.SCHEMA` | 工程契约 |
| [dev/UI_COPY.md](dev/UI_COPY.md) | 界面与官网文案、术语表、标点与错误提示规范（`app/` 下 `npm run lint:copy`） | 工程契约 |
| [dev/PLAYBOOK.md](dev/PLAYBOOK.md) | 反爬机制、镜像状态墙与 Elsevier 全文权益排查维护铁律 | 专项运维 |
| [dev/release/SIGNING.md](dev/release/SIGNING.md) | Windows 安装包代码签名方案与 CI 接入备忘 | 发版运营 |
| [dev/release/DIRECTORIES.md](dev/release/DIRECTORIES.md) | MCP 社区目录提交元数据与 90 秒演示 GIF 分镜脚本 | 发版运营 |

---

## `scripts/` 脚本用途索引

| 类别 | 脚本 | 用途 |
|---|---|---|
| **提交前与 CI 门禁** | `check_release_consistency.py` | 校验版本号一致、22 个 MCP 工具面、技能同步、模块布局登记与源码卫生 |
| | `build_skills.py` | 从 `skills-src/` 生成 `skills/litloop/SKILL.md` 与 `skills/litloop/reference.md` |
| | `import_smoke.py` · `smoke_app.py` | 验证基础依赖导入与桌面端嵌入式 Python 环境可用 |
| **打包与发版** | `prepare_release.py` · `build_release.py` | 版本号同步、打 Windows 安装包、精简运行时与生成更新清单 |
| | `make_installer_images.py` · `deploy.py` | 生成安装包向导位图；外部 Agent 一键部署与 MCP/技能注册 |
| **数据表生成** | `gen_publisher_table.py` | 扫描出版商策略自动更新 `docs/reference/download-routes.md` 路由表 |
| | `build_element_table.py` · `build_spelling_table.py` | 生成内置元素符号与英美拼写对照数据表 |
| **检索评测与校准** | `eval_deep_search.py` · `eval_synergy.py` | 在 `tests/acceptance/` 与 SYNERGY 数据集上评测深度检索召回曲线 |
| | `replay_batching.py` · `stop_calibration.py` | 离线重放分批策略与校准停止规则 |
| **运维与批处理** | `canary.py` · `science_login.py` · `sync_checkouts.py` · `update_star_history.py` | 下载通道巡检、双工作区同步与辅助维护脚本 |
