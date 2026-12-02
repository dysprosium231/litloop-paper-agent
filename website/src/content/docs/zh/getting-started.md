---
title: 快速上手
description: 安装 Windows 桌面端、走完首次引导，并在 5 分钟内完成第一次检索、筛选与下载。
order: 1
lang: zh
slugName: getting-started
---

## 安装桌面端

LitLoop 目前提供面向 Windows 10/11（64 位）的独立桌面安装包，可在 [下载页](/download) 获取：

- **NSIS 安装包（`*_x64-setup.exe`，推荐）**：一步安装，支持每用户或本机安装。
- **MSI 安装包（`*_x64_zh-CN.msi`）**：支持自定义安装目录与覆盖升级。

> 安装包目前未购买商业代码签名证书。首次运行若 Windows SmartScreen 提示「已保护你的电脑」，点击 **更多信息 → 仍要运行** 即可。

macOS 与 Linux 用户可通过命令行安装 CLI 与 MCP 服务：

```bash
pip install -U litloop
```

## 走完初次引导

首次打开 LitLoop 时会自动进入引导流程，按步骤覆盖核心配置（每步均可先点击「检测」，也可跳过，之后随时在「设置」中修改）：

1. **内置 Agent 模型**：从 9 家常见服务商一键预设中选择（如 DeepSeek、通义千问、Kimi、智谱 GLM、硅基流动、OpenAI、Anthropic、OpenRouter 或本地 Ollama），填入 API Key 并测试工具调用。
2. **文献检索接口**：填写免费的 OpenAlex API Key（无 Key 每天约 1000 积分，有免费 Key 为 10000 积分）和联系邮箱；可选填 Elsevier / Springer Key 用于补摘要。
3. **翻译与筛选**：选择摘要自动翻译范围与翻译服务（可使用内置模型、DeepSeek 或 DeepL）。
4. **下载与保存目录**：指定 PDF 输出文件夹与命名格式（默认 `作者年份_标题_DOI.pdf`）。
5. **网络与分流**：勾选是否处于校园网环境，运行「15 站学术分流测速」自动生成 `host_proxy_hosts` 推荐规则。
6. **高校认证**：按高校名称或中文简称选择学校 WebVPN，或启用 CARSI / EZProxy。
7. **Zotero 7 归档**：一键隔离安装 `zotero-mcp` 并完成本地写入授权。
8. **外部 Agent（可选）**：如需与 Claude Code、Codex CLI、WorkBuddy、DeepSeek Harness 联动，可一键同步 MCP 配置。

## 完成第一次检索与下载

1. 打开左侧 **筛选** 页，点击右上角 **新建检索**。
2. 输入研究课题与纳入标准（例如材料体系、实验条件、年份范围），点击 **预览检索方案** 检查并微调英文检索词。
3. 启动检索后，在左侧列表中用 `↑` / `↓` 切换文献、`1`–`4` 修改相关度评分、`空格` 加入待下载队列。
4. 切到左侧 **下载** 页点击 **全部下载**；若某篇需要校内登录或人机验证，顶部会出现琥珀色提示并等待你完成操作。
5. 下载完成后切到 **Zotero** 页，选择目标分类即可一键归档。
