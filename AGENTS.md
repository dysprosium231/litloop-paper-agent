# LitLoop 开发约定

给在这个仓库里工作的 Agent（Claude Code、Codex 等）看的。

## 进度与文档边界

全仓文档按**读者身份**物理分层，完整导航见 [docs/README.md](docs/README.md)。核心治理三份文件都在 `docs/dev/` 下，按**时间维度**严格分工，不要混写：

| 文件 | 时间维度 | 回答 | 写什么 | 不写什么 |
|---|---|---|---|---|
| [docs/dev/CHARTER.md](docs/dev/CHARTER.md) | 长期不变 | 要做成什么样、不做什么、怎样算做好 | 目标、原则、验收标准、测试集角色、明确不做边界 | 进度、“已做 / 下一步”、色号/预设数等实现细节、改动历史 |
| [docs/dev/TODO.md](docs/dev/TODO.md) | 现在与未来 | 还差什么、先做什么 | 路线图缺口、当前焦点、待用户决定、待实测、待办池、推广待办 | 已完成项的实现细节、实验过程、已勾选旧项（只留缺口或删掉） |
| [docs/dev/decisions/2027.md](docs/dev/decisions/2027.md) | 已经发生 | 发生过什么、为什么 | 做了什么、为什么、实验数据、用户决定，带日期与提交号 | 未执行的计划；旧条目不改，只追加（2026 年归档于 [2026-archive.md](docs/dev/decisions/2026-archive.md)） |

其余文档写之前先对准目录，不要跨文件复制同一段内容：
- **门面与在线教程**：`README.md`（中文主版） / `README.en.md` 只做总览、快速开始与导航；面向普通用户的分步教程写在 `website/src/content/docs/{zh,en}/`；发版记录写 `CHANGELOG.md`；本地数据与脱敏边界写 `PRIVACY.md`。
- **进阶用户查表（`docs/reference/`）**：`config.md`（`config.json` 全表）、`download-routes.md`（下载通道、代理与被封 IP 排障）、`api-limits.md`（外部 API 官方限额）、`mcp-cli.md`（外部 Agent / MCP / CLI）。
- **开发者工程契约（`docs/dev/`）**：`LAYOUT.md`（代码布局）、`APP_DATA.md`（`~/.litloop/` 共享数据格式）、`UI_COPY.md`（界面文案规范）、`PLAYBOOK.md`（反爬与 Elsevier 权益维护铁律）、`release/SIGNING.md`、`release/DIRECTORIES.md`。

- 开始工作前，先读 [docs/dev/TODO.md](docs/dev/TODO.md) 的「当前焦点」和「待用户决定」，从那里接着做。
- 每完成一步，就在 `docs/dev/TODO.md` 里更新；和对应的代码放在同一个提交里。做完的事追加到 `docs/dev/decisions/2027.md`，TODO 里删掉或只留一句现状。日期写绝对日期。
- `CHARTER.md` 里还没达到验收标准的部分，`TODO.md` 的路线图缺口表里都要有一行。
- 改 `CHARTER.md` 里的设计原则或验收标准要用户同意；原来的写法和理由记进 `decisions/2027.md`，`CHARTER.md` 只留现在有效的。

## 提交前

- 每次都运行 `python scripts/check_release_consistency.py`。
- 只改文档（`TODO.md`、`README.md`、`docs/` 等）时不用跑 pytest。
- 改代码时，改的过程中只跑相关的测试文件；几项小改动攒成一次提交，提交前运行一次全部测试：`python -m pytest -q`。
- 改了 `app/` 的界面，在 `app/` 里运行 `npm run build` 和 `npm run lint:copy`。
- MCP 工具描述不超过 200 个字符（Python 3.13 以前的版本会把文档字符串的缩进也算进去）。

## 测试集

- 检索验收用的测试集放在 `tests/acceptance/`，每个 JSON 写明问题、种子、目标和来源。
- 用户 Zotero 里对应的分类在「LitLoop 测试」下。

## 外部接口的限额

- 限额、并发、配额只写官方文档里明确写着的数字，附链接和核对日期；实测、自定、未核对的分别标明，不凭印象填。
- 集中记录在 [docs/reference/api-limits.md](docs/reference/api-limits.md)；改了 `quota.py` 或 `network.py` 里的限速，同步改这份文档。

## app 与 Agent 共用的文件

- 筛选记录、深度检索概况、进度文件的格式写在 [docs/dev/APP_DATA.md](docs/dev/APP_DATA.md)；改了字段就同步改它，改字段含义或删字段时把 `store.SCHEMA` 加一。
- 这些文件只通过 `store.py` 读写（加锁、整份替换），不要直接 `write_text`。

## 技能文档

- `skills/litloop/SKILL.md`、`skills/litloop/reference.md`（完整参考）由 `skills-src/` 生成：改 `skills-src/` 里的模板或 `shared/` 片段，再运行 `python scripts/build_skills.py`；不要直接改生成的文件（`check_release_consistency.py` 会报出来）。

## 代码放在哪

- 模块按领域分子包，布局和每个子包管什么写在 [docs/dev/LAYOUT.md](docs/dev/LAYOUT.md)。新函数、新模块放进对应的子包；几个子包都要用的才放顶层。新增或挪动模块时同步改 `docs/dev/LAYOUT.md`。
- 写之前先找现成的，不要另写一份：
  - 文本归一化（大小写、各种连字符、英美拼写、单复数、截词、停用词）、元素符号、判断两条记录是不是同一篇文献：用 `terms/text.py`；
  - 缩写、同义词、拼写的展开：用 `terms/glossary.py`（`in_use`、`query_variants`、`alternatives`）；
  - DOI 的解析和规范化：用 `identifiers.py`。
- 现成的不够用，就在原模块里扩展，不在调用处另写一版。
- `check_release_consistency.py` 会报出在 `terms/text.py` 之外另写的停用词表、连字符集合、标题键和元素猜测（`_source_hygiene.py`），以及没写进 `docs/dev/LAYOUT.md` 的模块。
- 排序模型的词特征用 `RANKING_STOPWORDS`，不用 `STOPWORDS`；改它会改变深度检索的排序，改之前和改之后都跑 `scripts/eval_synergy.py`。

## 其他

- 文本文件一律 LF（`.gitattributes` 里是 `eol=lf`）：写文件时显式 `newline="\n"`，不要用会整份转成 CRLF 的默认写法，否则 `git diff` 会变成整文件重写。
- 与用户交流用简体中文；提交信息可以用英文。
- 项目要给别人用：功能要能自动探测、靠配置驱动，不写死某台电脑的路径。
