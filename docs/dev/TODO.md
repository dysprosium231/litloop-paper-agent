# 进度与待办

> **职责边界**：这是项目**唯一的活跃进度表，只留没做完的事**。
> - 不写：长期目标/验收标准/不做边界（见 [CHARTER.md](CHARTER.md)）、已完成功能的实现细节与实验数据（全部归档在 [decisions/2027.md](decisions/2027.md) 与 [decisions/2026-archive.md](decisions/2026-archive.md)）。
> - 每完成一项就从这里删掉或改为一行现状，并把过程与结论追加到 `decisions/2027.md`；与对应代码放在同一个提交里。日期一律写绝对日期。

## 路线图缺口表

状态：✅ 已达标 · 🔶 已实现，待实测或待提效 · ⬜ 尚未开始。

| 对应 CHARTER 的部分 | 状态 | 还差什么 |
|---|---|---|
| 检索 A 快速检索 | 🔶 | 首次无缓存请求 5–30 秒，目标是稳定 15 秒内 |
| 检索 B 深度检索 | 🔶 | 多分支弱互引课题（稀土药物载体测试集 2/9）仍待优化 |
| 检索 C 系统综述 | 🔶 | 待按需细化验收标准 |
| 检索 D 定期追踪 | ✅ | 已达标 |
| 中文文献 | ⬜ | 底层 `sources/chinese.py` 待接入下载路由；合规元数据获取待调研 |
| 下载 | 🔶 | 待实测 1–4、6–9、14 |
| Zotero | 🔶 | 待实测 5 |
| 分析归纳 | 🔶 | 待实测 13 |
| 引用核查 | 🔶 | 待实测 13 |
| app：地基 | ✅ | 已达标 |
| app：筛选页 | 🔶 | 待实测 `litloop://session/<id>` 深度链接唤起与本轮完成通知（待实测 10） |
| app：内置 Agent | 🔶 | 待多模型评分基准对比（见待办池） |
| app：外部 Agent 与 MCP | 🔶 | 待实测 5、14 |
| app：初次引导与设置 | 🔶 | 待真机完整走一遍新版引导 |
| app：术语表 | 🔶 | 待实测 7（真实检索自动建议词条质量） |
| app：下载队列与 Zotero | 🔶 | 待实测 1–5 |
| 发布：Windows 安装包与自动更新 | 🔶 | 待发 `v1.19.0` 实测端到端签名自动更新 |
| 完整流程总验收 | 🔶 | 待真实课题从深度检索连跑到 Zotero 与分析归纳 |

## 当前焦点

- **2027-01-02 `v1.19.0` 发版前统一真机实测**：离线功能与文档整理已就绪，集中执行下方「待实测」，通过后发布 `v1.19.0`。

## 待用户决定

（当前无阻塞待决定项。）

## 待实测（需真实网络、学校账号与桌面环境）

1. [ ] **重测「下载测试 · 新文献（2024–2026，20 篇）」剩余 17 篇**：按 `[timing]` 日志核对各段用时、先判页再等待、窗口弹前台与会话保持、机构选择页快填、跳过/取消响应、SAGE 避让、新文献跳过 Sci-Hub、以及界面失败原因展示。
2. [ ] **系统通知**：新的登录/人机验证提示与整批完成各通知一次。
3. [ ] **大清单（>30 篇）分队列**：开放获取与 Sci-Hub 轮结束后，剩余篇目按出版商分队列启动。
4. [ ] **MCP 真实批量下载**：含 Elsevier 订阅文献，验证当前管线的真实表现。
5. [ ] **外部 Harness 真实检索、Zotero 写入与摘要翻译**。
6. [ ] **学校认证引导**：在 app 里选学校、弹窗登录并试下一篇订阅文献（同时顺带验证 BUCM / SISU 入口）。
7. [ ] **术语表自动建议**：真实深度检索后检查 Schwartz–Hearst 自动建议词条质量。
8. [ ] **预印本与正式版优先级**：用 `10.1038/s41598-024-67653-y` 验证优先拿正式版，仅给预印本来源时验证 `_preprint` 后缀与提示。
9. [ ] **晚到落盘与慢速镜像续等**：验证超时后落盘的 PDF 正常收下不重下，以及 `.part` 续等与单篇最坏耗时。
10. [ ] **arXiv 裸编号任务行与单轮完成通知**：粘贴裸 arXiv 编号核对任务状态；后台跑完一轮深度检索验证只弹一次通知。
11. [ ] **下载后 PDF 轻量核验与 TLS 自签开关**：真机抽查 `pdf_verified` / `pdf_verify_warning`、Elsevier Gold OA `/pdfft` 命中率、以及默认严格 TLS 校验下校内网关兼容性。
12. [ ] **初次引导与 `litloop://` 深度链接**：完整走一遍新引导，验证可选组件安装与深度链接唤起。
13. [ ] **阶段 3「分析归纳」与「引用核查」**：自定义 Schema、SI 与 PDF 图注联合抽取、单元格回跳高亮、`read_paper_pdf` 单篇问答、Word `.docx` 引用核查，以及 CLI `litloop synthesize` / `litloop check-citations`。
14. [ ] **22 工具 MCP 高压回归**：`litloop_batch_download(async_mode=true)` + `litloop_batch_status`（含重启 `interrupted` 修正）、WebVPN `auth_warning`、210 秒浏览器看门狗、历史 PDF 三级兜底推 Zotero、`SiC/Al` 检索、`time_budget_s=90` 与 `compact`/`abstract_chars` 裁剪。

## 待办池

### 检索
- [ ] **阶段 2 速度评估与端到端串联**：下次真实深度检索查看 `abstracts_wait_seconds`，决定是否加 OpenAlex 按参考文献缓存。
- [~] **多分支少互引课题召回（稀土药物载体）**：待重跑测试集后评估「按子方向单写检索词」。
- [ ] **停止规则持续校准**：攒够真实会话 `stop_checks` 数据后用 `scripts/stop_calibration.py` 与 `eval_synergy.py` 复核。
- [~] **快速检索提速**：若首次无缓存仍偏慢，再评估外部源并发裁剪。
- [~] **中文文献数据源**：将 `sources/chinese.py` 接入下载源路由，并调研知网、万方、维普合规元数据获取方式。

### 下载
- [~] **超长清单（>30 篇）车道流水线**：视实测 3 体验决定是否与短清单按篇推进模式合并。

### app 与评估
- [ ] **内置模型评分质量基准对比**：用 `tests/acceptance/` 对比常见内置模型的评分一致率与召回曲线。
- [ ] **端到端签名自动更新实测**：发布 `v1.19.0` 后验证应用内下载签名更新并自动重启。
- [ ] **可选化学/材料实体抽取**：按需评估独立子进程接入 `ChemDataExtractor2`（Python ≤ 3.12）。

### 工程债
- [~] **历史大文件控制只减不增**：`publishers/strategies/_core.py`、`sources/__init__.py`、`server.py`（其余已完成项见 [decisions/2026-archive.md](decisions/2026-archive.md)）。
- [ ] **期刊分区插件**：独立维护于 `litloop-journal-rank`，公开发布前剥离有版权分区数据。

## 推广

1. [ ] **README 顶部 90 秒真机演示 GIF**（分镜见 [release/DIRECTORIES.md](release/DIRECTORIES.md)）并在 GitHub Settings 上传社交预览图。
2. [ ] **提交 MCP 目录**：Smithery、Glama、mcp.so、PulseMCP、`awesome-mcp-servers`（文案见 [release/DIRECTORIES.md](release/DIRECTORIES.md)）。
3. [ ] **中文科研社区实测内容**：小红书、B 站、知乎、科研公众号（用真实课题数据说话，说明灰色源默认关闭）。
4. [ ] **安装包代码签名**：待关注度积累后重申 SignPath Foundation 或评估商业方案（见 [release/SIGNING.md](release/SIGNING.md)）。
5. [ ] **长期可引用性**：发布 Zenodo DOI 或工具预印本。
