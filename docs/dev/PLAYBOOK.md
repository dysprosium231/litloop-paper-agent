# 反爬、镜像状态墙与 Elsevier 权益维护手册（PLAYBOOK）

> **职责边界**：本文件仅供开发者与编码 Agent 在修改 **`sources/scihub*.py`、`browser/` 生命周期或 `sources/elsevier_*.py`** 时查阅底层机制与历史踩坑教训。
> 仓库日常开发总约定见 [AGENTS.md](../../AGENTS.md)；面向用户的下载与排障说明见 [DOWNLOAD.md](../reference/download-routes.md)。

## 维护铁律（每条均对应历史真实故障）

1. **改前先查既有实现，严禁平行重造状态存储**：镜像健康与验证墙状态曾出现多套平行缓存，现已统一收敛至 `sources/scihub_domains.py` 的 SQLite `wall_state` 表。
2. **修复必须沉淀为离线回归测试**：没有对应单测覆盖的边界修复极易在后续迭代中回退。
3. **跨工作区 / 可编辑安装必须字节同步**：若本机同时存在主开发仓库与独立插件可编辑安装副本，`tests/test_checkout_sync.py` 会逐文件校验 `src/litloop/*.py` 字节一致，防止“改了仓库却测了旧副本”。
4. **多文件复制必须显式指定目标子目录路径**：禁止把子包模块误拷到包顶层平面。
5. **Playwright 同步对象严格遵守线程亲和与进程树回收**：跨线程调用 `close()` 会失败；Windows 下杀父进程不自动杀浏览器子进程，退出回收与看门狗（`browser/engine.py`、`browser/backend.py`）必须做进程树清理（`taskkill /F /T` 配合 `proc.kill()` 兜底）。
6. **用户文献清单与状态产物永不入库**：真实测试产生的 PDF、Cookie、清单 JSON 只放在 `~/.litloop/` 或忽略目录中，提交前务必核对 `git status`。

## 镜像健康：唯一权威存储

**所有验证墙与结构性冷却状态统一存于 `sources/scihub_domains.py` 的 `wall_state` 表**（`domain_stats.db`，SQLite + WAL），由 `sources/scihub.py` 的 `_wall_guard` / `_wall_pace` / `_note_wall` / `_note_wall_success` / `_note_structural` 读写，**禁止另建内存字典或 JSON 健康表**。

- 数据库连接采用**每操作短开短闭**，不要改回线程本地长连接（否则 Windows 文件句柄锁会导致测试临时目录清理失败）。
- 过期剪枝条件基于 `last_solve`（超过一天未更新），**不要误用 `cooldown_until`**（`0` 代表合法的健康可用态）。

## 页面响应签名分类与节奏参数

| 页面特征签名 | 分类判定 | 引擎处理策略 |
|---|---|---|
| `challenges.cloudflare.com/turnstile` 或标题 `Verification - Sci-Hub` | Turnstile 交互验证门 | 可见浏览器下等待人工点击一次（整批复用会话）；无头模式下记结构性冷却 2 小时 |
| 请求 `/<DOI>` 却返回标题含 `search proxy to download` 的首页壳 | 镜像路由失效 | 结构性冷却 2 小时（`_MIRROR_STRUCTURAL_COOLDOWN_SEC = 7200`） |
| `你是机器人吗` / `altcha` | ALTCHA PoW 门 | 自动求解并遵守最小求解间隔（`_WALL_MIN_SPACING_SEC = 25`）；求解后仍在墙页则按 `_WALL_COOLDOWN_BASE_SEC = 90` ×3 指数退避（上限 900s） |
| `iframe` / `/downloads/` / `embed` | 正常文献页 | 提取 PDF 直链并校验文件头与 DOI 归属 |
| `не найден` / `article not found` | 该源未收录 | 立即换下一通道，不在同源重试 |

**按域直连经验**：部分镜像按共享代理出口 IP 限流极严，直连独立出口反而畅通；`network.select_proxy_for_url` 支持按域名控制直连或走 `host_proxy_url`，Tor 开启时优先级最高。

**浏览器常驻池**：批量竞速复用 `_race_pool`（并发数 `scihub_browser_workers`），**禁止在单篇 `finally` 中销毁共享浏览器实例**（会导致窗口闪烁并丢失已通过的验证会话）；超长批次通过 `browser_restart_every` 做平滑上下文轮换，单篇卡死超过看门狗阈值（默认 `210s`）时由 `close_browsers_since` 定向回收。

## Elsevier 全文 API 节奏与 403 根因判定

### 1. 请求速率与瞬时限流
- 高并发突发请求（>1.5 篇/秒）易触发瞬时限流；冷却重试车道 `_transient_retry`（`fast_retry_delay_sec=15`，单 worker 串行）可稳定收回瞬时限流条目。`HEAD` 权限探测不消耗全文下载配额。

### 2. 全文权益三要素与 403 排查顺序
Elsevier `view=FULL` 全文接口同时校验三件事：**Key 绑定了机构身份** + **该机构已在 Elsevier 侧开通 API 全文权限** + **请求从机构注册 IP 段（校园网/学校 VPN）发出**（仅当额外持有 `insttoken` 时才可脱离校园 IP）。

1. **申请环节常见死因**：使用个人邮箱注册，或在非校园网环境下创建 Key，导致 Key 自创建起未关联机构订阅。必须在**校园网下用机构邮箱**在 `dev.elsevier.com` 创建，并用 `litloop elsevier-check` 验证（无 Key 基线返回 406、知名订阅大刊返回 200 即绑定成功）。
2. **`403 Requestor configuration settings insufficient` 的两种分支**：
   - **未走校园网出口**（如被个人代理抢走流量或校外直连）：修正代理分流或接入校园网后重试；
   - **已在校园网出口仍返回该 403**：学校虽订了 ScienceDirect 网页版，但未在 Elsevier 侧开启机构级 API 全文（TDM）开关。程序会自动将该 Key 的 sha256 前缀记入 `elsevier_no_fulltext.json` 避让 30 天（保留 Scopus 摘要能力），避免每篇白等一次 403。

## 补充材料（SI）抓取边界

- 在线抓取模块位于 `publishers/supplementary.py`（对应 `litloop get --si`）；灰色源仅存单篇主 PDF、不含 SI，因此在线 SI 获取率取决于出版商文章页可达性。
- 本地解析模块位于 `extractors/si_parser.py`：支持对已存放在主 PDF 同目录或 `SI/` 子目录中的 `.xlsx` / `.docx` / `.pdf` / `.csv` / `.tsv` 做坐标锚点解析（带 ZIP 解压字节上限防护），供阶段 3「分析归纳」联合抽取。
