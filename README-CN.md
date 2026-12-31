# CorelX-Pro（全功能合一版 CorelDRAW MCP）

[![CorelDRAW](https://img.shields.io/badge/CorelDRAW-v17--v26-218739)](https://github.com/linjian0507/CorelX-Pro)
[![MCP Tools](https://img.shields.io/badge/MCP%20Tools-160%20(25%20Read%20%2F%20135%20Write)-0E6B15)](https://github.com/linjian0507/CorelX-Pro/blob/main/docs/FULL_FEATURES_CN.md)
[![Offline Tests](https://img.shields.io/badge/Tests-229%2F229%20OK-218739)](https://github.com/linjian0507/CorelX-Pro)
[![License: MIT](https://img.shields.io/badge/License-MIT-218739)](https://github.com/linjian0507/CorelX-Pro/blob/main/LICENSE)

[English README](https://github.com/linjian0507/CorelX-Pro/blob/main/README.md) · **简体中文** · [完整 160 工具手册](https://github.com/linjian0507/CorelX-Pro/blob/main/docs/FULL_FEATURES_CN.md)

**CorelX-Pro** 是融合了 6 个开源 CorelDRAW MCP 项目优势的 **单一进程、全功能 CorelDRAW MCP 服务器**：共暴露 **160 个工具（25 只读 / 135 写入）**，同时支持 **本地 STDIO**、**远程 Streamable HTTP（Bearer Token 鉴权）** 与 **崩溃 5 秒自重启守护进程**，兼容 **CorelDRAW X7–2025（v17–v26）**。

---

## 一、12 大核心功能模块总览（完整清单见 [FULL_FEATURES_CN.md](https://github.com/linjian0507/CorelX-Pro/blob/main/docs/FULL_FEATURES_CN.md)）

| 功能域 | 工具数 | 核心亮点 |
| --- | :---: | --- |
| 1. 连接、文档与会话管理 | 17 | 多版本自动发现、`attach_active_document` / `open_document`（**退出绝不关闭用户文件**）、`save_attached_document`（支持 `cdr_version` 降版本存 X4/X7）、`undo_redo`、`zoom_view`、`design_guide` |
| 2. 页面与图层管理 | 12 | 增删改页面、排序/缩放、增删改图层、锁定/可见/可打印、水平/垂直/斜向辅助线增删 |
| 3. 基础绘图与批量矢量 | 12 | 矩形、椭圆、贝塞尔路径、多边形、螺旋线、网格、标注、连接线、**`create_shapes_batch` v3（原生支持圆角、多色标渐变、透明度、投影，一次导入 70+ 复合元素）**、**`run_batch` v4 事务引擎（支持内联 `steps` 或本地 `steps_file` JSON、上限 500 步、O(1) 缓存、连续收尾零重复 flush、毫秒级 `timing`）**、`import_file` |
| 4. 对象选择、变换、排列与删除 | 22 | 按规则筛选、选中控制、锁定/解锁、移动/缩放/旋转/斜切/镜像、**`clone_shape` 链接克隆**、跨页复制、对齐分布、群组/解组、删除对象、俄/中/英名称行排序 |
| 5. 布尔运算、曲线节点与结构加工 | 24 | 焊接/修剪/相交、节点增删移与手柄编辑、**圆角/`chamfer_shape` 倒斜角/`scallop_shape` 扇贝角**、偏移轮廓、边界提取、PowerClip、图框裁剪内容提取、符号系统 |
| 6. 富文本排版与字体管理 | 22 | **毫秒级 GDI `list_fonts`（~5ms）**、**`create_paragraph` v4 复合富文本一次成型（支持 `fill`/`outline`/`vertical_alignment`/`line_spacing`/`first_line_indent_mm`/`char_spacing`/`ranges`/`defer_overflow_check`，批内单次溢出检查与轻量返回）**、`format_text_range`、`replace_text`、分栏/项目符号/首字下沉/OpenType、路径文字、`place_text_inside` |
| 7. 色彩、填充、描边与箭头 | 14 | **`convert_colors`（Corel 色彩管理 RGB↔CMYK）**、专色/渐变多色标、**`list_arrowheads`（115 种原生箭头）/`set_outline_arrow`**、叠印控制、**`copy_properties` 属性吸管**、色调调整、渐变透明 |
| 8. 交互式实时特效 | 9 | **零克隆极速 `set_drop_shadow`（消除整文档 `doc.Clone()`，实测 `0.02s` 创建阴影）**、封套、调和、实时轮廓图、透镜、**`extrude_shape` 3D 立体化挤出**、**`distort_shape` 推拉/扭转/拉链扭曲**、**`clear_effect` 清除/分离特效** |
| 9. 位图处理与矢量化 | 5 | 栅格化副本、位图特效、重采样（DPI/像素）、色彩模式转换（灰度/RGB/CMYK/Lab）、PowerTRACE 描摹转矢量 |
| 10. 二维码、条形码与数据合并 | 4 | **`generate_qrcode` 纯矢量二维码（segno）**、**`generate_barcode` 纯矢量条形码（Code128/EAN13/Code39 等）**、**`read_table_data` 离线读 CSV/XLSX**、**`batch_merge_data` 模板批量套版出稿** |
| 11. 诊断、预检、差异比对与拼版 | 11 | 印前预检、页面范围/图层/文本流/PowerClip/色彩/位图链接/曲线指标诊断、**`diff_page` 语义级 JSON 差异对比**、**`compare_images` 伪彩像素差异热力图**、`impose_grid` 网格拼版 |
| 12. 预览与全格式生产导出 | 8 | **`preview_inline` MCP 内联图片预览**、**`export_file`（cdr/ai/dxf/dwg/eps/pdf/png/jpg/tif/bmp/gif/webp/psd/wmf/emf/plt/svg/svgz）**、**`batch_export` 按页批量导出**、PDF/X 发布 |

---

## 二、安装与部署方式

### 环境要求
- **Windows 10 / 11**（CorelDRAW COM 仅限 Windows）
- **CorelDRAW X7–2025（v17–v26）**（已在 **CorelDRAW 2018 `20.1.0.708`** 完成全套真机实测）
- **Python 3.12**（推荐 [`uv`](https://docs.astral.sh/uv/)）

### 1. 克隆并安装依赖

```powershell
git clone https://github.com/linjian0507/CorelX-Pro.git
cd CorelX-Pro
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -e .
```

### 2. 部署方式 A：本地 STDIO（推荐 Antigravity / Claude Desktop / Cursor / VS Code）

将以下条目合并进客户端的 `mcp_config.json` / `claude_desktop_config.json`：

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

- 将 `CORELX_PROGID` 设为 `CorelDRAW.Application.24` 即可切换到 CorelDRAW 2022；留空则自动优先附着当前正在运行的 CorelDRAW 实例。
- 常用环境变量：
  - `CORELX_PROGID`：指定精确版本 COM ProgID（如 `CorelDRAW.Application.20`）。
  - `CORELX_MIN_VERSION`：最低允许主版本（默认 `17`）。
  - `CORELX_FONT_SOURCE`：`fast`（默认，Windows GDI ~5ms）或 `com`（原始 COM `App.FontList`）。
  - `CORELX_MCP_TOKEN`：HTTP 模式 Bearer Token。

### 3. 部署方式 B：远程 Streamable HTTP 服务（支持多客户端 / 豆包 / 反代）

```powershell
$env:CORELX_PROGID = "CorelDRAW.Application.20"
$env:CORELX_MCP_TOKEN = "换成你自己的随机长密钥"
.\.venv\Scripts\python.exe -m corelx.mcp_http --host 127.0.0.1 --port 8780 --activate --allow-test-write --discard-tests
```

- 健康检查：`GET http://127.0.0.1:8780/health`（免鉴权，返回 `{"ok": true, "service": "CorelX-Pro", "tools": 160}`）
- MCP 端点：`POST http://127.0.0.1:8780/mcp`（必须携带 `Authorization: Bearer <token>` 与 `Accept: application/json, text/event-stream`）
- 如需公网访问，请在前面挂 Nginx / Caddy / FRP 并启用 HTTPS，切勿直接将未加密端口暴露到公网。

### 4. 部署方式 C：崩溃 5 秒自重启守护进程（常驻后台 / 可配任务计划开机自启）

```powershell
.\.venv\Scripts\python.exe scripts\run_guard.py --host 127.0.0.1 --port 8780 --activate --allow-test-write --discard-tests
```

- 服务端异常退出后会在 **5 秒内自动拉起**；可在 Windows“任务计划程序”中配置“登录时运行”实现开机常驻（必须运行在当前交互式桌面会话中，不可跑在 Session 0 服务里）。

---

## 三、关键使用注意事项（必读）

1. **安全与备份**：操作重要 `.cdr` 源文件前请先另存备份。`attach_active_document` / `open_document` 附着的用户文档在断开或退出时**绝不会被关闭**（即使启用 `--discard-tests`），但 `save_attached_document` 不传 `destination_path` 时会**原位覆盖保存**。
2. **段内富文本 `format_text_range`**：针对 `思源黑体 CN Heavy` / `Bold` 等独立粗体字族，**不要额外传 `bold: true`**，否则 CorelDRAW 回读 `Bold` 为 `False` 会触发回读校验。
3. **CorelDRAW 2018 的 `export_pdf` 限制**：纯矢量文档导出 PDF 完全正常；若页面包含 `思源黑体 CN Heavy` 等部分 OTF/CFF 中文字体，CorelDRAW 2018 的 `PublishToPDF` 可能抛 `E_FAIL`，建议先转曲副本或改用 `svg` / `png` / `eps`。
4. **位图导出 `bmp` / `tif` / `webp` / `gif`**：内部已实现自动兜底——若 CorelDRAW 当前版本未提供对应滤镜或未产出文件，会自动导出无损 PNG 再由 Pillow 按精确 DPI 转码生成目标格式。
5. **`replace_text` 在富文本混排中的微偏**：在 CorelDRAW 2018 上原生 `Story.Replace` 对包含中英文混排局部样式的文本替换后，局部样式范围偶尔可能偏移 ±1 个字符；执行后建议调用 `preview_inline` 核对一眼。
6. **单线程 COM 约束**：同一个 CorelDRAW 实例不要被多个 MCP 服务同时并发写入；如使用 `run_batch` 可在单次请求内串行执行并自动衔接 `revision`。
7. **坐标系约定**：全部工具统一使用 **页面左上角为原点 `(0, 0)`、X 向右、Y 向下、单位毫米（mm）**；页码与图层索引均从 `1` 开始。

---

## 四、测试与致谢

- 离线单元测试：`229/229` 全部通过（`.venv\Scripts\python.exe -m unittest discover -s tests -q`）。
- 性能与稳定性演进（CorelDRAW 2018 `20.1.0.708` 完整多卡片宣传单真机实测）：
  - **v0**（原始逐调用 + `Clone()`）：`304 s`（第 83 步中断） → **v1**：`~182 s` → **v2**：`373.87 s` 墙钟 / `279.28 s` CPU → **v3（`6120703`）**：**纯引擎 `87.06 s`（71 复合图形 `11.13 s`）/ CPU `98.20 s`**。
- **v4 通用极速引擎升级**：
  - **`run_batch` 支持 `steps_file`**：直接从本地 JSON 文件加载剧本（数组或 `{"steps": [...]}`），消除超大内联 JSON 的往返传输开销；连续收尾操作（`save_attached_document` / `export_file` / `zoom_view` / `detach_document`）仅执行 **1 次** `flush_batch`。
  - **`create_paragraph` 极速路径 + `defer_overflow_check`**：消除原版双倍 `Overflow` 读回，默认仅在样式全应用完后读 **1 次**；批内传 `defer_overflow_check: true` 可将排版校验延后至 `inspect_text_flow` 统一执行；批内跳过默认 `Bold=False`/`Italic=False` 写入、`story.Text` 读回与完整 `row()` COM 查询。
  - **`inspect_text_flow(overflow_only=True)` 前置早退**：先做 `IsArtisticText` / `Overflow` 轻量筛选，未溢出文本框跳过 `Story.Length` / `Frame.Range` / `Layer.Name` 等高开销读取。
  - **`import_file` 批内去重嵌套命令组 + 修复 `zoom_view` 缩放百分比单位**（不再误乘/误除 100）。
  - 保留全部 v3 / v2 能力：复合 `create_shapes_batch`（计入顶层阴影组并透出失败摘要）、O(1) `StaticID` 形状缓存、外层单次命令组去重、`set_rectangle_corners` 按需自愈刷新、内置毫秒级 `timing`、`RPC_E_CALL_REJECTED` 自动退避重试与 `worker.py` 排队超时防误停 `STOPPED`。
- 底座与 122 个原生 CorelDRAW 操作源自 [`TheJarv1s/CorelX`](https://github.com/TheJarv1s/CorelX)（MIT）。
- 交互附着、视觉对比热力图及设计指南结构参考 [`Asaad-Siddiqui/corel-mcp`](https://github.com/Asaad-Siddiqui/corel-mcp)（Apache-2.0，同源 [`CubicDev1/corel-mcp`](https://github.com/CubicDev1/corel-mcp)）。
- 降版本保存、色彩引擎转换、撤销重做、全局替换、跨页复制与视图缩放思路参考 [`lucasbennett7294-bit/coreldraw-mcp`](https://github.com/lucasbennett7294-bit/coreldraw-mcp)。
- 多格式导出、原生箭头、属性吸管、文字置入图形、3D 挤出、扭曲、倒角/扇贝角、链接克隆、清除特效与内联预览思路参考 [`pefedotov/coreldraw_mcp`](https://github.com/pefedotov/coreldraw_mcp)。
- 二维码/条形码、Excel/CSV 批量合并与语义级页面 Diff 思路参考 [`wuguirongsg/coreldraw-mcp`](https://github.com/wuguirongsg/coreldraw-mcp)。
- Streamable HTTP 远程接入与自重启守护思路参考 [`lichong94/cdr-mcp-connector`](https://github.com/lichong94/cdr-mcp-connector)。
