# MCP 目录与社区提交素材

`litloop` 已于 2026-11-22 发布至 [PyPI](https://pypi.org/project/litloop/)（`pip install litloop` / `uvx litloop run`），本文件整理了提交各大 MCP 目录时可直接复用的信息。

## 基础元数据

- **Name**: `LitLoop`
- **Package (PyPI)**: `litloop`
- **Repository**: `https://github.com/dysprosium231/litloop-paper-agent`
- **License**: `Apache-2.0`
- **Website**: `https://litloop.net/`
- **One-liner**: `Search, screen, download, synthesize, verify citations, and file papers into Zotero — 22 MCP tools`
- **Category / Tags**: `research`, `academic`, `literature-review`, `systematic-review`, `zotero`, `pdf`, `mcp-server`
- **Server Config (`server.json` / `smithery.yaml`)**: 已放在仓库根目录。

## 标准客户端配置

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

## 目录提交清单

1. **Smithery**（https://smithery.ai/new）
   - 关联仓库 `dysprosium231/litloop-paper-agent`，自动读取根目录 `smithery.yaml`。
2. **Glama**（https://glama.ai/mcp/servers）
   - 提交仓库 URL `https://github.com/dysprosium231/litloop-paper-agent`。
3. **mcp.so / PulseMCP**
   - 项目名：`LitLoop`，安装方式：`uvx litloop run`（PyPI `litloop`）。
4. **awesome-mcp-servers** PR 条目模板

```markdown
- [dysprosium231/litloop-paper-agent](https://github.com/dysprosium231/litloop-paper-agent) 🐍 🏠 - Search, screen, download (open access, publisher & institutional WebVPN/CARSI/EZProxy), synthesize with provenance, verify citations, and file academic papers into Zotero (22 MCP tools).
```

## 90 秒演示 GIF 分镜脚本（README 顶部用）

录制规格：1280×720、20 fps、加速至 1.5–2×、最终导出 ≤ 8 MB GIF（或 MP4 + GIF 双版）。

| 时间段 | 画面 | 字幕要点 |
|---|---|---|
| 0–12 s | 打开 LitLoop 桌面端「新建检索」，输入课题并点「预览检索方案」 | 一句话生成纯英文检索词与核心词，无需命令行 |
| 12–28 s | 并发评分进度条推进，筛选页逐批出结果 | AI 读摘要打分给理由，保留撤稿与分区标记 |
| 28–42 s | 键盘 `↑`/`↓` + `1`–`4` 改判，打开 `Ctrl+L` 悬浮助手触发批量改判确认卡 | 你拍板改判，悬浮助手随时配合 |
| 42–58 s | 切到「下载」页点「全部下载」，展示 OA → 出版商 → 学校通道流水线 | 开放获取优先，订阅全文自动走学校认证 |
| 58–74 s | 切到「分析归纳」点单元格，右侧抽屉精准高亮原 PDF 页码；切换「引用核查」导入 `.docx` | 可溯源对比表 + SI / 图注联合抽取 + 引用核查 |
| 74–90 s | 切到「Zotero」页一键推送至分类并「检查附件」；结尾定格 `litloop.net` 标语 | 一键入库 Zotero，数据全部留在本机 |
