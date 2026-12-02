---
title: Zotero 7 集成
description: 一键隔离安装 zotero-mcp、开启 Zotero 7 免 API Key 本地写入授权，以及空附件体检与修复。
order: 5
lang: zh
slugName: zotero-integration
---

## 一键隔离安装 `zotero-mcp`

LitLoop 通过本地 `zotero-mcp` 桥接写入 Zotero 7。无需手动折腾 Python 环境：

1. 打开桌面端 **设置 → 可选组件**（或直接进入 **Zotero** 页顶部提示）。
2. 点击 **安装 Zotero 桥接（zotero-mcp）**。
3. LitLoop 会使用内置 `uv` 将 `zotero-mcp-server` 隔离安装到 `<数据目录>/components/zotero_mcp`，不会污染主环境，安装完成后无需重启即可识别。

## 免 API Key 本地写入授权

Zotero 7 支持通过本机 Connector 接口直接写入条目与 PDF 附件，速度通常为数秒一篇，无需申请 Zotero 云端 API Key：

1. 启动桌面端 Zotero 7。
2. 在 LitLoop 的 **Zotero** 页点击 **授权本地写入**。
3. 在 Zotero 7 弹出的确认窗口中点击允许即可。

## 按批次推送与附件体检

- **按批次归档**：在 **Zotero** 页的推送队列中，选择已完成的下载任务与目标分类（默认 `<根分类>/<任务标题>`，不存在时自动新建）点击推送；库里已存在的 DOI 会自动复用条目而不产生重复项。
- **附件体检与修复**：选择 Zotero 中的任意分类执行体检，自动找出缺失或为空的 PDF 附件，并可一键用本机已有 PDF 重新附加，或把缺失篇目一键加入下载队列。
