---
title: 快速上手
description: 安装 Windows 桌面端、完成首次引导，在 5 分钟内跑通检索、筛选与下载。
order: 1
lang: zh
slugName: getting-started
---

## 安装桌面端

Windows 10/11（64 位）独立桌面安装包可在 [下载页](/download) 获取：

- **NSIS 安装包（`*_x64-setup.exe`，推荐）**：按默认设置一步安装，适合个人电脑。
- **MSI 安装包（`*_x64_zh-CN.msi`）**：可自定义安装目录并覆盖升级。

> 安装包暂未签名。首次运行若 Windows SmartScreen 提示「已保护你的电脑」，选择「更多信息 → 仍要运行」即可。

macOS 与 Linux 用户可通过命令行安装 CLI 与 MCP 服务：

```bash
pip install -U litloop
```

## 完成首次引导

首次打开 LitLoop 时会自动进入引导流程，按步骤完成核心配置。每步都可先选择「检测」，也可跳过，之后随时在「设置」中修改：

1. **内置 Agent 模型**：从 9 家常见服务商预设中选择（DeepSeek、通义千问、Kimi、智谱 GLM、硅基流动、OpenAI、Anthropic、OpenRouter 或本地 Ollama），填入 API Key 并检测工具调用。
2. **文献检索接口**：填写免费的 OpenAlex API Key（无 Key 每天约 1,000 积分，有免费 Key 为 10,000 积分）和联系邮箱；可选填 Elsevier、Springer Nature Key 用于补摘要。
3. **翻译与筛选**：选择摘要自动翻译范围与翻译服务（内置模型、DeepSeek 或 DeepL）。
4. **下载与保存位置**：指定 PDF 保存位置与文件名格式（默认 `作者年份_标题_DOI.pdf`）。
5. **网络与分流**：勾选是否处于校园网环境，运行「15 站学术分流测速」生成 `host_proxy_hosts` 推荐规则。
6. **学校认证**：按高校名称或中文简称选择学校 WebVPN，或启用 CARSI 或 EZProxy。
7. **Zotero 7 归档**：隔离安装 `zotero-mcp` 并完成本地写入授权。
8. **外部 Agent（可选）**：要与 Claude Code、Codex CLI、WorkBuddy 或 DeepSeek Harness 联动时，同步写入 MCP 配置。

## 完成第一次检索与下载

1. 打开左侧「筛选」页，选择右上角「新建检索」。
2. 输入检索问题与纳入标准（例如材料体系、实验条件、年份范围），选择「预览检索方案」检查并微调英文检索词。
3. 启动检索后，在左侧列表中用 `↑` / `↓` 切换文献、`1`–`4` 修改评分、`空格键` 加入待下载。
4. 切到左侧「下载」页选择「全部下载」。如果某篇需要学校认证或人机验证，顶部会出现琥珀色提示并等待你完成操作。
5. 下载完成后切到「Zotero」页，选择目标分类即可推送。
