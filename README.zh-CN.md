[English](README.md) · [简体中文](README.zh-CN.md)

<div align="center">
  <img src="assets/brand/litloop-icon.png" width="88" alt="LitLoop" />
  <h1>LitLoop</h1>
  <p><strong>内置 AI Agent 的独立桌面文献研究工作台</strong> · 检索、筛选、下载、归档 Zotero、分析归纳与引用核查一体完成（可选联动外部 Agent / MCP）</p>

  <a href="https://pypi.org/project/litloop/"><img alt="PyPI" src="https://img.shields.io/pypi/v/litloop?style=flat-square" /></a>
  <a href="./LICENSE"><img alt="License" src="https://img.shields.io/badge/license-Apache--2.0-0F766E?style=flat-square" /></a>
  <a href="https://modelcontextprotocol.io"><img alt="MCP" src="https://img.shields.io/badge/MCP-22%20tools-111827?style=flat-square" /></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square" />
  <img alt="Status" src="https://img.shields.io/badge/%E7%8A%B6%E6%80%81-%E5%BC%80%E5%8F%91%E4%B8%AD-F59E0B?style=flat-square" />

  [官网](https://litloop.net/) · [下载](https://litloop.net/download/) · [文档](https://litloop.net/docs/getting-started/) · [截图](#截图) · [为什么用它](#为什么用它) · [一次完整的流程](#一次完整的流程) · [app 的五个页面](#app-的五个页面) · [深度检索](#深度检索怎么查全) · [下载](#下载怎么拿到全文) · [安装与启动](#安装与启动) · [可选：搭配外部 Agent 与 MCP 使用](#可选搭配外部-agent-与-mcp-使用) · [项目状态](#项目状态) · [更新日志](CHANGELOG.md)
</div>

> **项目还在开发中。** LitLoop 是一个**独立桌面文献工具**：检索、筛选、下载、存进 Zotero、分析归纳（自定义 Schema 对比表 + SI / 图注联合抽取 + 单篇 PDF 问答）与两层引用核查（含 Word `.docx` 导入）全流程可在桌面端独立走完；内置 Agent 支持 Anthropic / OpenAI 兼容接口及分任务选模，Windows 安装包已接通自动更新。如需在 Claude Code、WorkBuddy、DeepSeek Harness 或 Codex 等外部 Agent 中使用，也保留了可选的 MCP（22 个工具，含异步批量进度查询）与 CLI 联动。详见[项目状态](#项目状态)。
>
> LitLoop 是 [Rimagination/scansci-pdf](https://github.com/Rimagination/scansci-pdf)（Apache-2.0）的独立衍生项目，由 [dysprosium231](https://github.com/dysprosium231) 维护，与原作者无隶属关系。下载和机构通道的大部分能力来自原项目，LitLoop 的改动见 [NOTICE](NOTICE)。

## 截图

| 筛选：Agent 的评分和理由，你来拍板 | 下载：待下载队列，逐篇显示进度 |
|:---:|:---:|
| ![筛选](assets/screenshots/screening.png) | ![下载](assets/screenshots/downloads.png) |
| **Zotero：按下载批次推送到分类** | **设置：每组设置都能检测** |
| ![Zotero](assets/screenshots/zotero.png) | ![设置](assets/screenshots/settings.png) |

## 为什么用它

做一个课题的文献调研，通常卡在五个地方。LitLoop 分别这样处理：

| 卡在哪里 | LitLoop 怎么做 |
|---|---|
| **检索结果又多又杂**，前几页一半离题 | 去重、去掉离题标题和垃圾记录，预印本并入正式版；每条带清洗过的完整摘要、真实被引数，标出撤稿和关注声明 |
| **读不过来**，几百篇摘要不知道先看哪篇 | Agent 读摘要，逐篇评为高 / 中 / 低 / 不相关并写一句理由；深度检索按你的评分持续重新排序，最可能相关的排在前面 |
| **下载难**，开放获取、出版商、学校 WebVPN、CARSI 一个个试 | 一次点击：先拿开放获取，再试出版商官网，最后逐个走学校通道；需要你登录或过人机验证时，app 会提醒并等你 |
| **整理费事**，一篇篇拖进 Zotero、改文件名 | 按 `作者年份_标题_DOI.pdf` 命名，按下载批次推送到 Zotero 分类，库里已有的复用，并检查附件是否为空 |
| **归纳与核对易出错**，手工从正文和补充材料抄数据、逐条核对草稿引用 | 按自定义 Schema 联合正文 PDF、SI 补充材料与图注/表注抽取对比表，单元格绑定逐字摘录并可点击回跳高亮原 PDF 页码；写作草稿支持 Markdown / LaTeX / Word `.docx` 两层引用核查 |

几条原则：

- **你拍板。** Agent 只给评分和理由，选哪篇、下哪篇由你决定；你改过的评分覆盖 Agent 的。
- **登录在你自己的浏览器里完成。** 学校账号、密码、人机验证都由你操作，LitLoop 不保存密码，也不绕过验证。
- **数据都在本机。** 筛选记录、下载记录、PDF 都在 `~/.litloop/` 和你选的文件夹里；Zotero 走本机写入。
- **用多少接口额度看得见。** 各接口的官方限额集中写在 [docs/API_LIMITS.md](docs/API_LIMITS.md)，app 的设置页显示今天的用量。

## 一次完整的流程

以“稀土掺杂的非晶纳米材料作药物载体”为例：

1. **提出问题。** 在「设置 → 内置 Agent」填好模型接口（如 DeepSeek、通义千问、Claude 或本地 Ollama）并选为执行后端，然后在「筛选」页点「新建检索」填写问题和纳入标准、预览检索方案并开始，无需安装任何外部命令行工具。如果你习惯用外部 Agent（Claude Code、WorkBuddy、DeepSeek Harness、Codex 等），也可以在对话里直接说：“把稀土掺杂非晶纳米载体做药物递送的文献尽量查全，分批给我筛”。
2. **Agent 检索和评分。** 快速检索几秒出结果；深度检索先建候选池（几千篇），每批推给你 30 篇，Agent 先评一遍。
3. **你在 app 里筛。** 左边是本批列表，右边是摘要（可译成中文）、期刊分区、被引数和 Agent 的理由。键盘上 `↑`/`↓` 换篇、`1`–`4` 评分、`空格` 加入下载。评完点「继续检索」生成下一批，不用回到对话。
4. **下载。** 「下载」页汇总了各次检索里选中、还没下到的文章，点「全部下载」。每篇显示它正在做什么、最后从哪里下到；需要你登录学校账号或点人机验证时，页面顶部出现琥珀色提示。
5. **进 Zotero。** 「Zotero」页按下载批次列出待推送的文献，选好分类点「推送」。
6. **归纳、核查与回看。** 在「分析归纳」页对已下载的 PDF 与伴随 SI 文件生成可溯源对比表，或导入 `.docx` / `.md` / `.tex` 草稿执行引用核查。「筛选」页右上角的「历史」按课题列出每次检索的「检索流程」（命中、去重、纳入、排除）并支持导出 Markdown / BibTeX / RIS / DOI 列表；把检索式加入「追踪」后，app 每次打开会检查有没有新文章。

## app 的五个页面

在任意页面按 `Ctrl+L`（或点右下角悬浮按钮）即可呼出内置 AI 助手抽屉，用于对话问答、单篇原文定位问答（`read_paper_pdf`）与检索方案确认卡。

### 筛选

- **本批列表**：标题、期刊、年份、Agent 的评分和一句理由；可只看本批、列表内筛选、搜索标题和期刊，支持批量操作与多步撤销（`Ctrl+Z`）。
- **检索计划与断点续跑**：快速检索支持 7 天结果缓存（带安全绕过规则）；发起深度检索前可先预览并修改检索计划，深度检索中断后也可继续运行。
- **排除**：排除一篇时可以顺手选一个理由（主题不相关、不是研究文献、材料或体系不符、数据不可靠、重复文献），也可以不写；写了会出现在「检索流程」的排除理由里，导出时一并带上。
- **详情**：完整摘要、期刊分区（中科院、JCR，需配套插件）、被引数、DOI；摘要可自动译成中文。
- **翻译**：在「设置 → 筛选」选范围（评为高、高和中、全部或不自动翻译）和服务（默认 `builtin` 按需复用内置 Agent 模型；DeepSeek、DeepL 可填独立 Key；选 `agent` 则在评分时顺带翻译）。
- **继续检索**：Agent 停下后，按目前全部评分生成下一批；这一批你先评，回到对话后 Agent 会补上它的评分。
- **深度检索进度**：顶部显示已评篇数 / 候选池大小、每批高相关比例的小柱图、各阶段进度和预计剩余时间；到了建议停止的时候会提示。
- **历史**：按课题分组，每次检索读了多少、选了哪些；每个课题展开后有一行「检索流程」：检索命中、去重后、已筛、纳入、排除、低相关未定，可以导出成 Markdown（贴进综述的方法部分）。可导出清单或一键加入下载，也可以把这次检索的检索式加进「追踪」。
- **追踪**：保存检索式后，app 打开时自动检查（间隔在设置里改，默认 7 天），有新文章发一条系统通知，列表里显示每个课题新增了几篇。
- **术语表**：同一个意思的几种写法（如 `PDC = polymer-derived ceramic`），检索时一起搜，每次检索写明展开了什么。深度检索会从读过的摘要里找出常见缩写作为建议，你确认后才生效；英美拼写（aluminium / aluminum）和元素符号与名称（Al / aluminum）内置，可以搜索，展开不对时可单条停用。

### 下载

- **待下载**：跨检索汇总、去重、编号；可以按检索分别开始，也可以全部下载。
- **每篇的状态**：正在做什么（如“正在打开 Elsevier 的页面”“正在走学校通道：WebVPN 浏览器”）、最后的来源和文件；失败时写明原因和下一步（如“学校没有订阅：已用学校身份登录出版商网站，仍没有全文”）。
- **需要你时**：登录学校账号、通过人机验证时页面顶部出现琥珀色提示，程序会一直等你；不想等的那篇点「跳过」，整个任务可以「取消」。
- **结果**：打开 PDF、打开所在文件夹、重试没下到的。

### Zotero

- 显示 Zotero、zotero-mcp 是否就绪和写入方式；不是本地写入时可一键授权（本地写入几秒一篇）。
- **推送队列**：按下载批次列出已下载、还没进 Zotero 的文献，选分类后推送，不存在的分类自动新建。
- **附件检查**：找出某个分类里缺失或为空的 PDF 附件，确认后用本机的 PDF 重新附加，或加入下载。
- **推送记录**：逐篇回看结果（新建、库里已有、PDF 没附上、失败）。

### 分析归纳

- **文献对比表**：可先自定义 JSON Schema（列名、单位、实验条件）或使用默认 6 列材料/化学模板，联合正文 PDF（`[p.N]`）、同目录补充材料（`.xlsx`、`.docx`、`.pdf`、`.csv`、`.tsv`）与 PDF 图注/表注自动抽取；原文未提及的字段严格填「文中未见」。
- **单元格级强溯源**：每个单元格保存归一化值、原文逐字摘录（`quote`）与精确坐标（页码、图表或 SI 工作表/单元格）；点击任意单元格即可在右侧抽屉打开并高亮对应原 PDF 页，结果支持导出 Markdown、CSV、JSON。
- **引用核查**：顶部切换到「引用核查」，支持粘贴 Markdown / LaTeX / BibTeX 或直接导入 Word（`.docx`）手稿执行两层核查——第 1 层经 Crossref / OpenAlex 校验题录真伪与年份/作者偏差，第 2 层绑定本地 PDF 审查被引原文是否真正支撑草稿中的论断。

### 设置

- 检索接口 Key、筛选与翻译、接口额度、下载、网络、学校认证、Agent、Zotero，每组都有「检测」按钮。
- **内置 Agent（核心能力）**：不装任何外部 Agent 命令即可独立使用。填 Anthropic 或 OpenAI 兼容接口（DeepSeek、通义千问、Kimi、智谱 GLM、OpenRouter、Ollama、vLLM 等）的地址、Key 和模型名，支持分别指定规划模型与打分模型；点「检测」会当场验证模型会不会发起工具调用——不会发起的模型不能用来跑任务。切为内置 Agent 后，app 里发起的检索直接由它执行，启动前可预览并修改检索计划。
- **外部 Agent 联动（可选）**：在「设置 → Agent」中自动探测本机已安装的 Claude Code、WorkBuddy、DeepSeek Harness、Codex CLI，支持一键同步 MCP 配置与技能文档，并在后台启动与原对话续接。
- **可选组件**：版面分析（约 65 MB，只影响 PDF 转 Markdown 的排版）默认不装，需要时在同一组点「安装」，下载慢可以填国内镜像。
- **接口额度**：各接口今天的用量和官方限额。
- **诊断包导出**：在设置页一键导出脱敏诊断包用于排障（CLI 与 API 同样支持）。
- **网络**：识别 v2rayN、Clash 等代理软件是否开了 TUN 模式，并给出直连规则的设置步骤；“电脑连在校园网上”打开后直接按学校 IP 下载。
- **首次引导**：第一次打开时逐步填写检索接口、翻译、下载、网络、学校认证、Zotero，每步可检测、可跳过，之后可在设置页重新运行。
- 浅色和深色主题跟随系统；左侧导航可收起只留图标。

## 深度检索：怎么查全

要把一个课题查全时用深度检索。Agent 给出问题、4–8 组英文检索词、核心词和几篇种子文章；你在 Zotero 里已经有这个课题的分类时，也可以把整个分类当种子。

1. **建候选池**：每组检索词各取 100 条，再加上和种子共同引用较多、且标题或摘要含核心词的文章。核心词可以写几条，每条都必须出现；同一概念的不同写法用 `|` 连起来，如 `Al|aluminum|aluminium`。
2. **分批筛选**：每批 30 篇。第一批按“共同引用 + 检索词匹配”排序；之后由一个轻量模型按你和 Agent 的全部评分重新排序（系统综述筛选常用的持续主动学习）。
3. **滚雪球**：评为“高”的文章自动成为新种子，再往外扩展；你给的种子权重最高，避免越滚越偏。
4. **补摘要**：缺摘要的候选同时问 Semantic Scholar、Scopus、Crossref，先答先用，没有摘要的文章也不会被埋没。
5. **建议停止**：最近一批的高相关比例降到最好一批的 1/6 以下，或已筛满 200 篇时提示停止，并估计还剩多少相关文章没读到。

**自测结果**（测试集和判断标准在 `tests/acceptance/`，可用 `scripts/eval_deep_search.py` 重放）。测试集只有 3 个，目标 9–26 篇，取自作者自己的 Zotero 分类和一篇综述，评分由 Agent 给出：只说明在这几个课题上的表现，不代表一般水平。

| 测试集 | 读了多少篇 | 找到目标 |
|---|---|---|
| SiC/Al 无压浸渗 | 150 | 19 篇中的 17 篇 |
| PDC 陶瓷气凝胶 | 120 | 26 篇中的 24 篇 |
| 稀土药物载体 | 150 | 9 篇中的 2 篇（分支多、彼此少引用，还在改进） |

详细的参数和额度控制见 [docs/AGENT.md](docs/AGENT.md#检索异步批量与防超时要点)。

## 下载：怎么拿到全文

点「全部下载」后，30 篇以内的清单按下面的顺序走（更大的清单走批量车道）：

```
① 开放获取     开放获取直链、MDPI / SciOpen 等按 DOI 拼出的地址，几篇同时下
② Sci-Hub      仅在你开启时；2024 年及以后发表的跳过（基本没收录）；线路设为“谁快用谁”时先测速
③ 逐篇下载     免费来源和出版商官网同时尝试 → 没拿到再逐个走学校通道
               学校通道：WebVPN 直接下载 → WebVPN 浏览器 → CARSI → EZProxy
```

- **出版商官网**：Elsevier、Wiley、Springer、ACS、RSC、T&F、SAGE、IOP、IEEE 等约 30 家有专门的处理，其余用通用的官网浏览器。学校 IP 有权限时，官网这一步就能下到，不用登录。
- **学校通道**：支持 100 多所高校的 WebVPN、CARSI 联邦认证、EZProxy。一次只开一个窗口等你登录；每一步最多 4 分钟（你正在登录时自动顺延），卡住就进入下一条。
- **不做无用功**：用学校身份登录出版商网站后仍没有全文的，判定为学校没订，不再走学校通道；Sci-Hub 说没收录的，一小时内不再问。
- **文件**：按 `作者年份_标题前几个词_DOI.pdf` 命名，文件名和论文一一对应；下载前会核对 PDF 是不是这篇论文。只能拿到预印本时，会先等出版商和学校通道的正式版，实在没有才存预印本，文件名加 `_preprint`，下载记录里也写明。
- **记录**：日志里每一段都有耗时（`[timing]`），慢在哪一步一看便知。

实测（2026-10-18，一份 2024–2026 年的新文献清单，14 篇，不在校园网，经 WebVPN/CARSI）：11 篇成功；Elsevier、T&F、ACS 的官网一般 20–70 秒一篇，开放获取 10–25 秒。失败的 3 篇里，一篇是学校没订的会议论文集章节，一篇是 SSRN 预印本。

各出版商和机构通道的配置、代理设置和故障排查见 [docs/DOWNLOAD.md](docs/DOWNLOAD.md)。Sci-Hub、LibGen 默认关闭，是否使用由你决定；使用机构通道时请遵守学校和出版商的使用条款。

## 安装与启动

桌面 app 可以直接下载安装包，也可以从源码运行，或自己打一个。**最新安装包：[Releases](https://github.com/dysprosium231/litloop-paper-agent/releases/latest)**（`v1.18.4`：NSIS `LitLoop_1.18.4_x64-setup.exe` 约 96 MiB，或 MSI `LitLoop_1.18.4_x64_zh-CN.msi` 约 121 MiB；均自带 Python 运行时且未签名，首次运行需要过 SmartScreen「更多信息 → 仍要运行」）。

安装包目前没有签名：向 [SignPath Foundation](https://signpath.org/) 申请的开源免费签名在 2026-11-07 被拒，理由是这个计划要求项目已有足够的公开关注度（stars、fork、外部引用与讨论），仓库还太新；等社区规模起来可以重新申请，在那之前考虑改用付费证书（见 [docs/SIGNING.md](docs/SIGNING.md)）。隐私说明见 [PRIVACY.md](PRIVACY.md)：程序在本机运行，没有遥测，数据只在你主动操作时才发往对应的文献数据库或出版商。

从源码运行需要：Python 3.11+、Git、Node.js、Rust（Windows 上用 MSVC 工具链）。

1. **装 Python 后台与 MCP 服务。** 已上架 PyPI，可直接安装或用 `uvx` 免安装运行：

   ```bash
   pip install litloop
   ```

   在 Claude Desktop、Cursor、Codex 等 MCP 客户端里使用（`uvx` 方式）：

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

   或者直接在 Claude Code、Codex、ZCode 里对 Agent 说：

   ```text
   帮我安装或更新这个插件：https://github.com/dysprosium231/litloop-paper-agent
   ```

   手动源码安装的步骤见 [docs/AGENT.md](docs/AGENT.md#接入-mcp-server)。

2. **启动 app。** 在仓库的 `app` 目录：

   ```bash
   npm install
   npm run tauri dev
   ```

   第一次编译 Rust 需要几分钟，之后约半分钟出窗口。环境变量 `LITLOOP_PYTHON` 可指向装了 LitLoop 的 Python。开发说明和重启脚本见 [app/README.md](app/README.md)。

3. **走一遍首次引导。** 至少填 OpenAlex Key 和联系邮箱；要下订阅论文就在「学校认证」里选学校。什么都不填也能先试：空配置下快速检索会退回 Crossref，2026-11-05 实测一个 5 条结果的查询用 5 秒。

### 自己打一个安装包

```bash
python scripts/build_release.py --bundle
```

先装配嵌入式 Python 运行时（`build/runtime`：官方 embeddable 发行版 + 核心依赖 + `uv.exe`），再调用 `npm run tauri build`。产物两个，任选一个安装：

- **NSIS（`app/src-tauri/target/release/bundle/nsis/LitLoop_<版本>_x64-setup.exe`）**，约 96 MiB（1.18.4 实测 96.0 MiB）：双击即装，支持仅当前用户或所有用户安装（`installMode: both`）。卸载时会弹窗询问是否同时删除 `~/.litloop`（默认选「**否**」，即保留检索记录、已下载的 PDF 与配置）。
- **MSI（`app/src-tauri/target/release/bundle/msi/LitLoop_<版本>_x64_<语言>.msi`）**，约 121 MiB（1.18.4 实测 120.8 MiB）：Windows Installer 格式，安装时可以自选安装路径，按机器安装（需要管理员权限，适合批量部署）。卸载时默认保留 `~/.litloop`。

两个包都自带 Python 和依赖，目标机器不用装任何东西。

- **管理员权限**：按机器安装（装进 `Program Files` 或使用 MSI）需要管理员权限（`installMode: both`）。
- **SmartScreen 拦截通过步骤**：安装包**没有签名**，首次运行 Windows 会弹 SmartScreen「Windows 已保护你的电脑 / 已阻止不认识的应用」，点「**更多信息**」→「**仍要运行**」即可；若公司或学校电脑策略禁止绕过，请联系管理员放行或改用源码运行。
- **卸载与用户数据**：个人数据保存在 `~/.litloop`；NSIS 卸载前会弹窗确认（默认保留），MSI 卸载默认保留该目录。
- **版面分析（可选）**（约 65 MB，只影响 PDF 转 Markdown 的排版）：不在安装包里，设置 → 可选组件里点「安装」按需下载；下载慢可在同一处填国内镜像。

### 依赖与 Key

| 组件 | 必需吗 | 用来做什么 | 没有时 | 怎么获取 |
|---|---|---|---|---|
| Python 3.11+、Git | 必需 | 运行和更新 LitLoop | 无法运行 | Windows：`winget install Python.Python.3.12 Git.Git` |
| OpenAlex API Key | **强烈推荐** | 快速检索和深度检索的主要数据源 | 每天约 1000 积分，一次深度检索就可能用完 | [openalex.org](https://openalex.org) 免费申请；填进设置或环境变量 `OPENALEX_API_KEY` |
| Elsevier API Key | **强烈推荐** | 从 Scopus 补摘要；有全文权限时下载 ScienceDirect 全文 | Elsevier 文章常缺摘要，深度检索只能按标题排序 | [dev.elsevier.com](https://dev.elsevier.com) 免费申请；环境变量 `ELSEVIER_API_KEY` |
| Springer Nature Meta API Key | 推荐 | 补 Springer、Nature、BMC 文章的摘要 | 只能靠 Scopus 和 Crossref，缺得多一些 | [dev.springernature.com](https://dev.springernature.com)；环境变量 `SPRINGER_META_API_KEY` |
| 联系邮箱 | 推荐 | 发给 Crossref、OpenAlex、Unpaywall，便于联络和提额 | Crossref 按公共池限速 | 填进设置 |
| scansci-find（发现引擎） | 推荐 | 快速检索和深度检索的关键词路线 | 自动退回内置检索，较慢 | 安装时加 `--with-find` |
| Zotero 7+、zotero-mcp | 可选 | 把文献和 PDF 写进本机 Zotero | 只能下载到文件夹 | 在 app 的 Zotero 页授权本地写入 |
| 本机 Chrome | 可选 | 打开出版商页面、学校登录 | 依赖浏览器的通道不可用，开放获取不受影响 | 装普通 Chrome 即可，LitLoop 会自动建隔离副本 |
| 学校账号 | 可选 | 经 WebVPN / CARSI / EZProxy 下载订阅论文 | 只能下开放获取和公开的版本 | 见 [docs/DOWNLOAD.md](docs/DOWNLOAD.md) |
| Semantic Scholar API Key | 可选 | 加进检索来源，补摘要更快 | 不影响核心功能 | [semanticscholar.org/product/api](https://www.semanticscholar.org/product/api)；环境变量 `SEMANTIC_SCHOLAR_API_KEY` |
| litloop-journal-rank | 可选（未公开） | 期刊分区、预警名单、本地撤稿库 | 没有分区信息，撤稿标记改用 OpenAlex 的数据 | 暂未公开 |

全部配置项见 [docs/CONFIG.md](docs/CONFIG.md)。

## 可选：搭配外部 Agent 与 MCP 使用

面向已经在使用外部 AI 编程工具的用户，LitLoop 仍完整保留 MCP 服务器（22 个工具，含异步批量下载与 `litloop_batch_status`）与命令行接口。在「设置 → Agent」一键同步（或手动配置）进 Claude Code、WorkBuddy、DeepSeek Harness、Codex 后，也可以不打开 app 或与 app 配合，用一句话走完流程：

```text
找一下近五年城市热岛和绿地降温的论文，只要中科院 2 区以上，排除撤稿
这 30 篇按和我课题的相关度筛一遍，说明理由，我来挑
以这 3 篇为种子，把 SiC/Al 无压浸渗的文献尽量查全，分批给我筛
把我选中的这些下载下来，推送到 Zotero 的「热岛」分类
这个清单有 3000 篇，先分出哪些能直接下、哪些要走学校权限，再分批下载
这篇下载失败了，帮我诊断一下
```

app 和 Agent 用的是同一份数据：Agent 存下的评分在 app 里看得到，你在 app 里改的评分和选择 Agent 也看得到（格式见 [docs/APP_DATA.md](docs/APP_DATA.md)）。

Agent 还可以把会话链接给你：`litloop://session/<会话 id>`。点开直接跳到那次筛选，app 没开就打开它，已经开着就把链接送到当前窗口。

命令行：

```bash
litloop search "urban heat island" --year-from 2021 --sort cited   # 检索
litloop search "carbon cycle" --out q.txt                         # 检索结果存成下载队列
litloop get 10.1038/nature12373                                   # 下载单篇
litloop batch q.txt --lanes                                       # 批量下载（支持 xlsx/csv/bib/队列文件）
litloop synthesize --dir ./papers -q "SiOC 气凝胶" -o table.md    # 可溯源对比表（联合正文、SI 与图注）
litloop check-citations draft.docx --strict                       # 引用核查（支持 .md/.tex/.docx）
litloop check                                                     # 检查依赖和环境
```

MCP 工具全表、手动配置 MCP（Claude Desktop、Cursor、Cline 等）、检索的过滤参数见 [docs/AGENT.md](docs/AGENT.md)。

## 更多文档

完整的四层文档职责地图与 `scripts/` 脚本索引见 [docs/README.md](docs/README.md)。

| 文档 | 单一职责 |
|---|---|
| [docs/README.md](docs/README.md) | 四层文档职责边界总地图与 `scripts/` 脚本用途索引 |
| [PRIVACY.md](PRIVACY.md) | 本机数据存储位置、联网请求触发条件、日志与诊断包脱敏范围 |
| [docs/DOWNLOAD.md](docs/DOWNLOAD.md) | 下载分层、Elsevier API、WebVPN / CARSI / EZProxy、TUN 代理直连规则、出版商路由表、被封 IP 应对与排障 |
| [docs/CONFIG.md](docs/CONFIG.md) | `~/.litloop/config.json` 全部配置项和默认值 |
| [docs/AGENT.md](docs/AGENT.md) | 外部 Agent / MCP 接入（22 个工具）、异步批量轮询防超时、CLI 速查 |
| [docs/API_LIMITS.md](docs/API_LIMITS.md) | 各外部接口的官方限额（附来源和核对日期）和 LitLoop 的节奏控制 |
| [docs/APP_DATA.md](docs/APP_DATA.md) | 桌面端与 Agent 共享的 `~/.litloop/` 文件及 SQLite 格式契约 |
| [docs/UI_COPY.md](docs/UI_COPY.md) · [docs/PLAYBOOK.md](docs/PLAYBOOK.md) | 桌面端界面文案规范（`npm run lint:copy`） · 反爬、镜像 `wall_state` 与 Elsevier 权益排查备忘 |
| [docs/SIGNING.md](docs/SIGNING.md) · [docs/DIRECTORIES.md](docs/DIRECTORIES.md) | Windows 安装包签名方案对比与 CI 接入 · MCP 社区目录提交元数据与演示分镜 |
| [app/README.md](app/README.md) · [CHANGELOG.md](CHANGELOG.md) | 桌面 app 的开发与调试方式 · 各版本面向用户的更新日志 |
| [AGENTS.md](AGENTS.md) · [docs/LAYOUT.md](docs/LAYOUT.md) | 仓库开发总约定 · `src/litloop/` 各子包与顶层模块归属契约 |
| [CHARTER.md](CHARTER.md) · [TODO.md](TODO.md) · [docs/DECISIONS.md](docs/DECISIONS.md) | 目标、原则与验收标准 · 唯一活跃路线图与待办清单 · 只追加的历史决策与实验记录 |

## 项目状态

2026 年 12 月：开发中，维护者自己在用，也欢迎试用和反馈。每次改动都在 Linux、Windows、macOS × Python 3.11–3.13 上跑全部测试。

### 已经可用

在真实课题（先驱体陶瓷 SiBCN 的隔热与吸波）上完整跑过“检索 → 筛选 → 下载 → Zotero”：

| 环节 | 状态 |
|---|---|
| 检索 | 查 OpenAlex（没有 Key 时用 Crossref，设了 Key 可加 Semantic Scholar）；保护斜杠复合词（如 `SiC/Al`）；按术语表同时搜缩写、全称、英美拼写和元素符号；过滤离题结果和垃圾记录；预印本并入正式版；补全并清洗摘要；标出撤稿和关注声明；可按被引数或年份排序；快速检索支持 7 天结果缓存 |
| 筛选 | AI 逐篇给相关度和理由，你挑选，支持批量操作、列表内筛选、多步撤销、双人盲评包与 Cohen's κ 分歧仲裁；记录存在本机 SQLite，可直接生成下载队列 |
| 深度检索 | 多组检索词 + 共同引用建池，跨预印本二次去重，分批筛选（兼容中英文 `relevance` 别名），按评分持续重新排序，`time_budget_s` 软预算守卫，支持检索计划预览与中断续跑 |
| 下载 | 开放获取（含 Gold OA `/pdfft` 推导）、出版商官网、学校通道依次尝试；WebVPN、CARSI、EZProxy；文件名带 DOI；预印本加 `_preprint`；支持 MCP 异步批量下载 + `litloop_batch_status`、`download_results.json` 增量合并、WebVPN 失效预警与 210s 浏览器看门狗 |
| Zotero | 本地写入（支持一键隔离安装 `zotero-mcp`），几秒一篇；检查附件是不是空的；支持缓存 / `file_path` / `.doi_index.json` 兜底推送 |
| 分析归纳与引用核查 | 自定义 JSON Schema 对比表与单元格级逐字溯源、SI（`.xlsx`/`.docx`/`.pdf`/`.csv`/`.tsv`）与 PDF 图注/表注联合抽取、点单元格高亮原 PDF 页码、对话栏 `read_paper_pdf` 单篇问答，以及两层引用核查（Markdown / LaTeX / BibTeX / Word `.docx`） |
| 桌面 app | 筛选、下载、Zotero、分析归纳、定期追踪（一键并回评分）、学术站点分流测速、持久化轮转日志、Tauri v2 自动更新、内置 Agent（右下角 `Ctrl+L` 悬浮对话与确认卡）与诊断包导出已就绪；已上架 PyPI（`litloop`），提供 Windows NSIS（约 96 MiB）和 MSI（约 121 MiB）安装包 |

### 已知限制

- 一次快速检索约 6–10 秒，每组检索词只给前 10–20 条；要查全请用深度检索。
- 深度检索每出一批约 1 分钟（扩展候选池加补摘要）。
- 分支多、彼此少引用的课题（如稀土药物载体）深度检索还查不全。
- 期刊分区和本地撤稿库依赖配套插件 litloop-journal-rank，它还没公开。
- 还不支持中文文献（知网、万方）。

### 下一步重点

活跃进度、待真机实测项与待办池统一维护在 [TODO.md](TODO.md)（已完成里程碑与实验记录归档于 [docs/DECISIONS.md](docs/DECISIONS.md)）：

- **`v1.19.0` 发版前真机验收与发布**：统一实测新版引导、阶段 3 分析归纳/引用核查与 22 个 MCP 工具异步批量管线，发布 `v1.19.0` 并验证一次应用内自动更新。
- **模型评分与召回校准**：在测试集上评测各内置模型的评分质量，并持续校准深度检索停止规则。
- **中长期储备**：按需隔离接入 `ChemDataExtractor2` 化学/材料实体抽取、中文文献库（知网 / 万方）支持，以及 `litloop-journal-rank` 用户自带数据公开化。

## 致谢

LitLoop 基于 **[scansci-pdf](https://github.com/Rimagination/scansci-pdf)**（作者 [Rimagination](https://github.com/Rimagination)，Apache-2.0）开发。原项目参考过以下开源项目：[FlareSolverr](https://github.com/FlareSolverr/FlareSolverr)、[ref-downloader](https://github.com/ltczding-gif/ref-downloader)、[paper-fetch-skill](https://github.com/Dictation354/paper-fetch-skill)、[paper-fetcher](https://github.com/fermionoid/paper-fetcher)、[cloakbrowser](https://github.com/CloakHQ/CloakBrowser)。

原项目贡献者 [annsyun](https://github.com/annsyun) 实现了 SAGE 中国站的机构授权下载通道（[Rimagination/scansci-pdf#58](https://github.com/Rimagination/scansci-pdf/pull/58)）。

检索用到了 [OpenAlex](https://openalex.org)、[Semantic Scholar](https://www.semanticscholar.org)、[Crossref](https://www.crossref.org) 的公开数据。撤稿数据来自 [Retraction Watch](https://retractionwatch.com)，由 Crossref 公开发布。

## 许可证

[Apache License 2.0](LICENSE)。原项目的版权声明保留在 LICENSE 和 [NOTICE](NOTICE) 中。原项目通过 PyPI 分发的预编译扩展（`_core/*.pyd`、`*.so`）不在本仓库内，LitLoop 使用纯 Python 实现。
