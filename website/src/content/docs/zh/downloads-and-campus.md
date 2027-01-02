---
title: 下载通道与学校认证
description: 理解多通道下载顺序、15 站学术分流测速、WebVPN、CARSI、EZProxy 与代理规则配置。
order: 4
lang: zh
slugName: downloads-and-campus
---

## 多通道下载顺序

LitLoop 按「低摩擦、合规优先」的顺序衔接各来源，优先获取正式发表版本。先拿到预印本时会暂存并继续等待正式版，所有来源都无正式版时才保留预印本并标记 `_preprint`：

1. **开放获取与 API 快车道**：OpenAlex、Unpaywall、Semantic Scholar、PMC、EuropePMC、CORE、arXiv、MDPI CDN、SciOpen，以及已配置 Key 的 Elsevier、Springer Nature TDM 接口。
2. **出版商官网**：在校园网 IP 环境或已登录会话下直接访问出版商页面。
3. **学校认证**：依次尝试已启用的 WebVPN、CARSI（Shibboleth）或 EZProxy。

当页面需要输入学校账号密码或通过人机验证时，LitLoop 会在你的浏览器中打开页面，并在下载页顶部弹出琥珀色提示等待操作。**LitLoop 不保存学校密码，也不绕过验证码。** 不想等待的文献可随时选择「跳过」，整批任务可随时「取消」。

## 15 站学术分流测速

校园网透明加速网关与个人代理混用时，不同出版商的连通性差异很大：

- **校园网权限敏感站点**（ScienceDirect、Springer、Wiley、ACS、IEEE 等）：在校园网下走直连才能保留机构 IP 订阅权限。
- **公共检索与预印本站点**（arXiv、OpenAlex 等）：直连较慢时走代理可降低延迟。

在「设置 → 网络」或首次引导中选择「学术站点分流测速」，LitLoop 会并发测速 15 个常用学术站点的直连与代理延迟，自动保护校园网直连出版商，并生成可直接写入的 `host_proxy_hosts` 推荐清单。

## 高校支持与代理软件提示

- 前往 [高校支持页](/schools) 搜索内置收录的高校列表（可用「北航」「哈工大」「中科大」「清华」等简称）。未收录的高校仍可在客户端手动填写或改用 CARSI、EZProxy。
- 如果本机同时运行 Clash Verge、v2rayN 或 `sing-box` 的 TUN 模式，按设置页引导将校园网与出版商域名配置直连规则，避免机构 IP 权限丢失。
