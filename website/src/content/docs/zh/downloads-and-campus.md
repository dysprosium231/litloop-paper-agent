---
title: 下载通道与高校网络
description: 理解多通道下载顺序、15 站学术分流测速、高校 WebVPN / CARSI / EZProxy 与代理规则配置。
order: 4
lang: zh
slugName: downloads-and-campus
---

## 多通道下载顺序

LitLoop 下载全文按「低摩擦、合规优先」的顺序自动衔接，优先获取正式发表版本（若先获取到预印本会暂存并继续等待正式版，所有通道均无正式版时才保留预印本并标记 `_preprint`）：

1. **开放获取（OA）与 API 快车道**：OpenAlex、Unpaywall、Semantic Scholar、PMC / EuropePMC、CORE、arXiv、MDPI CDN、SciOpen，以及已配置 Key 的 Elsevier / Springer TDM 接口。
2. **出版商官网通道**：在校园网 IP 环境下或已登录会话下直接访问出版商页面。
3. **高校认证通道**：依次尝试已启用的 WebVPN、CARSI（Shibboleth）或 EZProxy。

当页面需要输入学校账号密码或通过人机验证时，LitLoop 会在你的浏览器中打开页面并在下载页顶部弹出琥珀色提示等待操作。**LitLoop 不保存学校密码，也不绕过验证码。** 不想等待的条目可随时点「跳过」，整批任务可随时「取消」。

## 15 站学术分流测速

校园网透明加速网关（如部分高校提供的国际学术资源加速）与个人代理混用时，不同出版商的连通性差异很大：

- **校园网权限敏感站点**（如 ScienceDirect、Springer、Wiley、ACS、IEEE 等）：在校园网下走直连才能保留机构 IP 订阅权限。
- **公共检索/预印本站点**（如 arXiv、OpenAlex 等）：直连较慢时走代理可明显提速。

在「设置 → 网络」或首次引导中点击 **学术站点分流测速**，LitLoop 会并发测试 15 个常用学术站点的直连与代理延迟，自动保护校园网直连出版商，并生成可一键写入的 `host_proxy_hosts` 推荐清单。

## 高校支持与代理软件提示

- 可前往 [高校支持页](/schools) 搜索当前内置收录的高校列表（支持「北航」「哈工大」「中科大」「清华」等简称）。未收录的高校仍可在客户端手动填写或使用 CARSI / EZProxy。
- 若本机同时运行 Clash / v2rayN / `sing-box` 的 TUN 模式，建议按设置页提示将校园网与出版商域名配置直连规则，避免机构 IP 权限丢失。
