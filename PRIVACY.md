# 隐私说明

LitLoop 是纯本地运行的软件：检索、筛选、下载、Zotero 归档、分析归纳与引用核查都在你自己的电脑上完成。**没有账号系统，没有中转服务器，不上报遥测，也不收集任何使用统计。**

## 保存在你电脑上的数据

- **`~/.litloop/`（可通过环境变量 `LITLOOP_DATA_DIR` 更改）**：
  - `config.json`：所有配置项与你填写的数据库 / 模型 API Key；
  - `litloop.db`（SQLite）与 `screening/`、`syntheses/`、`downloads/`、`mcp_batches/`：筛选会话、定期追踪、对话记录、对比表结果与下载进度（详细结构见 [docs/APP_DATA.md](docs/dev/APP_DATA.md)）；
  - `glossary.json`、`cache/`、`logs/litloop.log`：术语表、检索/下载缓存与本地轮转日志；
  - 学校或出版商登录产生的本地会话 cookie（权限设为仅当前用户可读；**LitLoop 从不经手或保存学校账号密码**）。
  - 删除 `~/.litloop/` 即可彻底清空全部本地设置与记录。
- **下载的文献文件**：PDF 与补充材料保存在你指定的 `output_dir`（默认 `~/.litloop/papers`），目录下通过 `.doi_index.json` 记录本地 DOI 与文件路径映射。
- **日志与诊断包自动脱敏**：本地轮转日志（`litloop.log`）与一键导出的排障诊断包（`litloop diagnose`）会自动将 API Key、Bearer Token、`X-LitLoop-Token`、Cookie 以及代理地址中内嵌的账号密码（`http://user:pass@host`）替换为 `***`，且诊断包绝不包含任何 PDF 或 Zotero 库文件。

## 会发往外部网络的数据

只有在你主动发起对应操作（或打开 app 触发你已保存的定期追踪与版本检查）时，LitLoop 才会从你的本机直接向目标接口发请求：

| 你执行的操作 | 直接请求的目标服务 | 发送的内容 |
|---|---|---|
| 快速检索 / 深度检索 / 定期追踪 | OpenAlex、Crossref、Semantic Scholar、Scopus、Springer Meta 等学术数据库 | 英文检索词、年份/类型过滤条件、种子或候选文献 DOI、你填写的联系邮箱（Polite Pool） |
| 下载全文 PDF 与补充材料 | 开放获取仓库、出版商官网/API、你配置的高校 WebVPN / CARSI / EZProxy | 目标文献 DOI 或文章页请求（携带你在本机浏览器完成的登录会话） |
| 内置 Agent 规划、摘要评分与对话 | **你自行配置**的模型服务商接口（若配本地 Ollama / vLLM，数据不出本机） | 检索问题、纳入标准、候选文献标题与摘要、你在对话栏输入的消息 |
| 分析归纳对比表 / 单篇 PDF 问答 | **你自行配置**的模型服务商接口 | 本地提取的带页码论文文本、图注或补充材料片段，以及对比表列定义 |
| 引用核查（Citation Checker） | Crossref / OpenAlex（第 1 层题录核验）；你配置的模型接口（启用第 2 层时） | 手稿中的参考文献题录与 DOI；启用第 2 层时包含带引用的正文句子与对应本地文献片段 |
| 摘要按需翻译（启用时） | 你选择的翻译接口（内置 Agent 模型、DeepSeek 或 DeepL） | 待翻译的英文摘要文本 |
| 学术站点分流测速（手动点击时） | 15 个常用学术出版商/预印本首页 | 仅发起轻量连通性与延迟探测，不携带任何论文内容或账号数据 |
| 检查版本更新（可设 `update_check_days: 0` 关闭） | GitHub Releases / PyPI | 读取公开的最新版本号清单 |

## 你不主动开启就不会发生的事

- **Sci-Hub、LibGen 与 Tor 默认关闭**，仅在你明确开启对应配置或下载策略时才会被调用。
- **内置 Agent 未填模型前不会向任何大模型发请求**：桌面端默认以内置 Agent 为工作流后端，但模型厂商、接口地址与 API Key 完全由你自己选择和填写（也可随时切换为本地 Ollama 或外部 CLI Agent）。
- **不会自动上传任何诊断日志**：诊断包仅在你点击「导出诊断包」或运行 `litloop diagnose` 时生成在本机磁盘，由你自行检查后决定是否分享。

## 联系与反馈

发现隐私或安全相关问题请提交 Issue：<https://github.com/dysprosium231/litloop-paper-agent/issues>
