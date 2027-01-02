# 下载分层、高校通道与网络排障

> 全量配置项默认值速查见 [CONFIG.md](config.md)；反爬机制与 Elsevier 权益底层排查备忘（供开发者维护用）见 [PLAYBOOK.md](../dev/PLAYBOOK.md)。

下载单篇文献时，默认采用按历史成功率排序的**错峰对冲竞速（`race_mode=hedge`）**，分层推进、首个拿到有效正式版 PDF 即返回（若先拿到预印本会暂存并继续等待正式版，所有通道均无正式版时才保留预印本并标记 `_preprint`）：

```
第 1 层 (4s)   出版商直链与 CDN（开放获取 / 校园网 IP / MDPI CDN / Gold OA /pdfft）
第 2 层 (5s)   OpenAlex / Unpaywall / DOAJ / OpenAIRE（短超时探测）
第 3 层 (8s)   EuropePMC / CORE / PMC / arXiv / Elsevier & Springer TDM API
第 4 层 (25s)  LibGen / Sci-Hub（默认关闭，仅在用户主动开启时参与）
第 5 层 (20s+) 高校认证级联（WebVPN HTTP → WebVPN 浏览器 → CARSI → EZProxy）
```

批量下载默认启用**车道调度（`batch_default_lanes=true`）**：先走 API 与开放获取 HTTP 快车道并发落盘（每篇完成即时写入缓存与原子化 `.doi_index.json`），未命中的订阅文献再串行进入浏览器与高校认证通道，避免多窗口争抢与触发风控。

---

## 四类高校与出版商授权通道

### 1. Elsevier API（校园网 + 免费 Key，推荐）

ScienceDirect 与 Cell Press 文献在「绑定了机构的 Key + 校园网出口」下可经 API 直接取回全文（1–2 秒/篇，免开浏览器），同一个 Key 同时用于 Scopus 摘要补全：

1. 在校园网环境下使用**学校邮箱**登录 [Elsevier Developer Portal](https://dev.elsevier.com/) 创建 API Key。
2. 在桌面端「设置 → 检索接口」填写，或执行 `litloop elsevier-setup --api-key <KEY> --validate`（MCP：`litloop_elsevier_setup`）。
3. 返回 `NOT_ENTITLED` 表示当前不在校园网出口或学校未订阅该刊；若返回 403 `Requestor configuration settings insufficient`（该 Key 未开通全文 API 权限），LitLoop 会自动记录 Key 哈希前缀并在 30 天内跳过全文 API（不影响 Scopus 摘要），也可手动设 `elsevier_api_fulltext: false`。

### 2. 高校 WebVPN

内置支持 144 所高校（可在桌面端「设置 → 学校认证」、官网 [litloop.net/schools](https://litloop.net/schools) 或 `litloop schools <关键词>` 查询）：

```text
litloop_schools(action="search", query="北航")
litloop_schools(action="set", school="北京航空航天大学")
litloop_login(kind="webvpn")                        # 在弹出的本机浏览器中完成统一身份认证
litloop_channel_status(kind="webvpn_test")          # 验证会话有效
```

### 3. CARSI（教育网联邦认证）

```text
litloop_config(key="carsi_enabled", value="true")
litloop_config(key="carsi_idp_name", value="你的学校名称")
litloop_login(kind="carsi", publisher="sciencedirect")
```

支持 `sciencedirect`、`springer`、`wiley`、`ieee`、`tandfonline`、`nature`、`science`、`sage-cn` 等主流出版商。

### 4. EZProxy

```text
litloop_config(key="ezproxy_enabled", value="true")
litloop_config(key="ezproxy_login_url", value="https://libproxy.你的学校.edu.cn/login?url={url}")
litloop_login(kind="ezproxy")
```

同时兼容前缀拼接式与域名重写式（如 `https://{host_dashed}.lib.ezproxy.example.edu`）。

---

## 校园透明加速、代理软件与 15 站分流测速

1. **自动信任操作系统根证书**：部分高校国际学术透明加速网关（如校内学术加速服务）会下发校方根证书。LitLoop 启动时通过 `truststore` 自动信任操作系统证书库，无需手动导出 PEM 证书。
2. **15 站学术分流测速（推荐）**：校园网与个人代理软件并存时，ScienceDirect / Springer / Wiley / ACS / IEEE 等权限敏感站点**必须直连**以保留校园 IP 身份，而 arXiv / OpenAlex 等公共站点走代理可能更快。在桌面端「设置 → 网络」点击**「学术站点分流测速」**，可一键实测 15 个站点的直连与代理延迟，自动保护校园网直连出版商并生成 `host_proxy_hosts` 分流名单。
3. **代理软件模式注意事项**：
   - **系统代理模式**：无需额外设置。LitLoop 默认忽略系统代理环境变量（`trust_env=False`），启动的专用浏览器带 `--no-proxy-server`，不会误走个人代理导致校内权限丢失。
   - **TUN（虚拟网卡）模式**：需在代理软件中把 LitLoop 的 Python 进程（`python.exe`）与专用浏览器（`litloop-chrome.exe`）设为直连（`DIRECT`）：
     - **v2rayN**：「路由设置」新建规则 →「进程名」填进程名 → 出站选 `direct` 并移至最上方（不生效时改填完整可执行路径）。
     - **Clash Verge**：「编辑规则」前置规则添加 `PROCESS-NAME,python.exe,DIRECT` 与 `PROCESS-NAME,litloop-chrome.exe,DIRECT`（不生效时在扩展配置加入 `find-process-mode: always`）。
   - `network_proxy` 配置项**只填学校提供的校园出口代理**，切勿填写个人代理软件端口。

---

## 支持的出版商路由表（19 家，自动生成）

<details>
<summary><strong>展开查看 DOI 前缀与域名映射</strong>（由 <code>scripts/gen_publisher_table.py</code> 生成）</summary>

<!-- publisher-table:start -->
| 策略 | DOI 前缀 | 域名 |
|---|---|---|
| ACM | `10.1145/` | `dl.acm.org` |
| ACS | `10.1021/` | `pubs.acs.org` |
| AIP | `10.1063/` | `pubs.aip.org` |
| APS | `10.1103/` | `journals.aps.org` |
| ASCE | `10.1061/` | `ascelibrary.org` |
| Copernicus | `10.5194/` | `copernicus.org` |
| Elsevier | `10.1016/`, `10.1016/j.` 等 18 个 | `sciencedirect.com` |
| Generic | — | `—` |
| IEEE | `10.1109/` | `ieeexplore.ieee.org` |
| IOP | `10.1088/` | `iopscience.iop.org` |
| Nature | `10.1038/` | `nature.com` |
| Oxford | `10.1093/` | `academic.oup.com` |
| Royal Society | `10.1098/` | `royalsocietypublishing.org` |
| RSC | `10.1039/` | `pubs.rsc.org` |
| SAGE | `10.1177/` | `journals.sagepub.com` |
| Science | `10.1126/` | `science.org` |
| Springer | `10.1007/`, `10.1023/` | `link.springer.com` |
| Tandfonline | `10.1080/` | `tandfonline.com` |
| Wiley | `10.1002/`, `10.1111/` | `onlinelibrary.wiley.com` |
<!-- publisher-table:end -->

</details>

---

## 批量下载被封 IP 怎么办

连续 3 次检测到出版商封锁响应（封禁提示页、连续 403 / 429）时，批量任务会自动熔断停止以保护校园网共享出口。降低触发风控的方法：

```bash
litloop config-cmd batch_workers 2
litloop config-cmd request_delay_min 5
litloop config-cmd request_delay_max 12
```

若 ACS 提示 “IP Address Blocked”，说明该校园出口 IP 已被出版商侧临时封禁，程序侧无法绕过（可联系图书馆或发邮件至 `ipblock@acs.org` 说明情况，通常 1–3 个工作日解封）。校园网出口为全校共用，请务必克制大批量并发速度。

## 常见故障排查

| 现象 | 排查步骤 |
|---|---|
| 单篇或批量下载失败 | 先运行 `litloop check`；怀疑机构会话过期时运行 `litloop session-doctor` 或重新登录 |
| 检索接口 / 数据源连不上 | 在桌面端「设置」点击对应分组「检测」，或调用 `litloop_diagnostics(check="network")` |
| 明明在校园网却提示无订阅权限 | 检查代理软件是否开启了 TUN 模式抢走了流量（见上文代理分流一节），再测 `litloop_channel_status` |
| Elsevier API 报 403 | 运行 `litloop elsevier-check --doi <DOI>` 区分是“未走校园出口”还是“Key 未绑定机构全文权限” |
| 浏览器通道卡在验证页或内核过旧 | 运行 `litloop browser-doctor` 查看本机 Chrome / 驱动状态 |
| 需要立即停止正在运行的下载 | 桌面端点击「取消」，或调用 `litloop_cancel` |
