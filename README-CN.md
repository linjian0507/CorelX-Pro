# CorelX-Pro（合一版超级 CorelDRAW MCP）

[![Offline tests](https://img.shields.io/badge/CorelDRAW-v17--v26-218739)](https://github.com/linjian0507/CorelX-Pro)
[![Tools](https://img.shields.io/badge/MCP%20Tools-128%20(20%20Read%20%2F%20108%20Write)-0E6B15)](https://github.com/linjian0507/CorelX-Pro)
[![License: MIT](https://img.shields.io/badge/License-MIT-218739)](https://github.com/linjian0507/CorelX-Pro/blob/main/LICENSE)

[English README](https://github.com/linjian0507/CorelX-Pro/blob/main/README.md) · **简体中文**

**CorelX-Pro** 是基于 [`TheJarv1s/CorelX`](https://github.com/TheJarv1s/CorelX) 深度魔改并融合 [`Asaad-Siddiqui/corel-mcp`](https://github.com/Asaad-Siddiqui/corel-mcp) 核心优势的 **单一进程 CorelDRAW MCP 服务器（共 128 个工具：20 只读 / 108 写入）**。

---

## 核心升级亮点（相比原版 CorelX & corel-mcp）

1. **多版本 CorelDRAW 智能适配（v17–v26）**
   - 放开原版硬编码 `VersionMajor != 26` 限制，支持 **CorelDRAW X7–2025（v17–v26）**；
   - 三级 COM 连接策略：ROT 运行对象表 → **`running_process_factory`（解决 CorelDRAW 2018/2022 常不注册 ROT 的问题）** → `activate` 启动；
   - 通过环境变量 `CORELX_PROGID` 自由切换指定版本（如 `CorelDRAW.Application.20` 或 `CorelDRAW.Application.24`）。
2. **新增 6 个合一版工具（总计 128 个操作）**
   - `attach_active_document`：直接附着当前正在打开的 CorelDRAW 文档进行交互修改（**退出绝不关闭用户文档**，自动记录/恢复文档单位）；
   - `attach_open_document`：按索引、文件名或完整路径附着已打开文档；
   - `detach_document`：安全解绑会话并恢复原文档单位；
   - `save_attached_document`：原位保存或另存为 `.cdr`；
   - `compare_images`：纯本地 Pillow 计算两图逐像素 RGB 差异、8×8 最大误差区块并生成伪彩差异热力图 PNG（无需 CorelDRAW COM）；
   - `design_guide`：内置精炼设计/排版/批处理/附着/校对/v20 兼容指南（`overview` / `typography` / `batch` / `attach` / `proof` / `v20_notes`）。
3. **毫秒级 Windows GDI 字体加载**
   - 通过 `gdi32.EnumFontFamiliesExW` 替代 COM 逐项读取 `App.FontList`，将 `list_fonts` 首次加载耗时从 **~32 秒降至约 20 毫秒**（提升 1000+ 倍），并保留未命中时的 COM 兜底校验（可设 `CORELX_FONT_SOURCE=com` 切回纯 COM）。
4. **CorelDRAW 2018 (v20) 专项热修**
   - `corelx/batch.py`：`VersionMajor < 25` 下 `import_shapes` 改用 `layer.Import(path, 0, app.CreateStructImportOptions())`，实测 **100 个样式矩形仅需 1.82 秒**；
   - `corelx/draw.py`：`export_pdf` 兼容保护 `settings.UsePageBoundingBox`。

---

## 环境要求与安装

- Windows 10/11 + CorelDRAW（v17–v26 任意已安装版本，已在 **CorelDRAW 2018 `20.1.0.708`** 全面实测）
- Python 3.12（推荐使用 [`uv`](https://docs.astral.sh/uv/)）

```powershell
git clone https://github.com/linjian0507/CorelX-Pro.git
cd CorelX-Pro
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -e .
```

---

## MCP 客户端配置（Antigravity / Claude Desktop / Cursor）

```json
{
  "mcpServers": {
    "corelx-pro": {
      "command": "C:\\path\\to\\CorelX-Pro\\.venv\\Scripts\\python.exe",
      "args": [
        "-m",
        "corelx.mcp_server",
        "--activate",
        "--allow-test-write",
        "--discard-tests"
      ],
      "env": {
        "PYTHONIOENCODING": "utf-8",
        "CORELX_PROGID": "CorelDRAW.Application.20"
      }
    }
  }
}
```

> 将 `CORELX_PROGID` 改为 `CorelDRAW.Application.24` 即可切换到 CorelDRAW 2022；不设置时优先自动附着当前正在运行的 CorelDRAW 实例。

---

## 已知注意事项（CorelDRAW 2018 实测）

- **段内富文本 `format_text_range`**：对于 `思源黑体 CN Heavy` 这类独立粗体字族，请**不要**额外传 `bold: true`，否则 CorelDRAW 回读 `Bold` 为 `False` 会触发回读校验。
- **`export_pdf`**：纯矢量文档正常导出精确尺寸单页 PDF；包含 `思源黑体 CN Heavy` 等部分 OTF/CFF 中文字体时，CorelDRAW 2018 的 `PublishToPDF` 可能返回 `E_FAIL`（建议转曲副本或导出 PNG/SVG）。

---

## 开源协议与致谢

- 本项目遵循 [MIT License](https://github.com/linjian0507/CorelX-Pro/blob/main/LICENSE)。
- 底座与 122 个原生 CorelDRAW 操作来自 [`TheJarv1s/CorelX`](https://github.com/TheJarv1s/CorelX)（MIT）。
- 交互附着工作流、视觉差异热力图思路及设计指南结构参考了 [`Asaad-Siddiqui/corel-mcp`](https://github.com/Asaad-Siddiqui/corel-mcp)（Apache-2.0）。
