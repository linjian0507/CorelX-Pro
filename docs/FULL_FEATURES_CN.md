# CorelX-Pro 全功能工具手册（160 个工具：25 只读 / 135 写入）

本手册由当前 `corelx.catalog.catalog()` 自动校验生成，完整覆盖 **CorelX-Pro** 全部 **160 个 MCP 工具**、高频实战示例、部署方式与 **CorelDRAW 2018 (`20.1.0.708`, v20)** 真机实测兼容性及注意事项。

---

## 一、12 大功能域完整清单（160 工具）

### 1. 连接、文档与会话管理（17 个）

| 工具名 | 类型 | 必填参数 | 功能说明 |
| --- | :---: | --- | --- |
| `health` | 只读 | 无 | Read connected CorelDRAW version and document count. |
| `list_documents` | 只读 | 无 | Page through open documents. Indices are for immediate reads only. |
| `inspect_document` | 只读 | `document_index` | Inspect one page and paginate its layers without changing document units. |
| `list_shapes` | 只读 | `document_index` | Paginate one page's top-level shapes. Bounds are mm from page top left. |
| `document_tree` | 只读 | `doc_id`, `revision` | Read pages, local layers and the parent IDs of grouped and clipped shapes. |
| `create_document` | 写入 | `width_mm`, `height_mm` | Create a new owned test page and return a process-scoped handle and revision. |
| `open_document` | 写入 | `path` | Open an arbitrary local .cdr file in CorelDRAW and attach it to this session (never closed on exit). |
| `open_template_copy` | 写入 | `asset` | Clone a CDR returned by save_as, or a saved local CDR approved by the operator via --cdr-file or manifest ID. |
| `attach_active_document` | 写入 | 无 | Attach the currently active open CorelDRAW document for live revision-guarded editing. User documents are never closed on exit. |
| `attach_open_document` | 写入 | 无 | Attach an open CorelDRAW document by document_index or name_or_path for live revision-guarded editing. User documents are never closed on exit. |
| `detach_document` | 写入 | `doc_id` | Release a document handle from this session and restore its original unit without closing the CorelDRAW document. |
| `save_as` | 写入 | `doc_id`, `revision`, `stem` | Publish a new CDR copy, reopen it to check pages, object nesting and geometry, and return a session template asset ID. |
| `save_attached_document` | 写入 | `doc_id`, `revision` | Save an attached CorelDRAW document in place or to a new .cdr destination_path (optionally downgraded via cdr_version 11..26). |
| `undo_redo` | 写入 | `doc_id`, `revision`, `action` | Undo or redo 1..20 history steps in the target document and refresh revision state. |
| `zoom_view` | 写入 | `doc_id`, `revision` | Zoom/fit the CorelDRAW viewport to page, all_objects, selection, or an explicit percent. |
| `design_guide` | 只读 | 无 | Return built-in CorelX-Pro workflow guidance by topic (overview, typography, batch, attach, proof, v20_notes). |
| `list_assets` | 只读 | 无 | List approved session asset IDs and kinds, including saved CDR templates. |

### 2. 页面与图层管理（12 个）

| 工具名 | 类型 | 必填参数 | 功能说明 |
| --- | :---: | --- | --- |
| `add_page` | 写入 | `width_mm`, `height_mm`, `doc_id`, `revision`, `name` | Append and activate a scratch page of the requested size in mm. |
| `activate_page` | 写入 | `doc_id`, `revision`, `page` | Select an explicitly numbered page in this owned document for later operations. |
| `resize_page` | 写入 | `width_mm`, `height_mm`, `doc_id`, `revision`, `page` | Resize a numbered page using native page sizing; reject printable artwork outside its resulting trim, preserve all object sizes. |
| `move_page` | 写入 | `doc_id`, `revision`, `page`, `target_page` | Move a numbered page to a final one-based page index, preserving names and artwork. |
| `delete_page` | 写入 | `doc_id`, `revision`, `page_index` | Delete a 1-based page index (preserves the last remaining page). |
| `create_layer` | 写入 | `doc_id`, `revision`, `name` | Create and activate a named editable layer on the current scratch page. |
| `delete_layer` | 写入 | `doc_id`, `revision`, `name` | Delete a named user layer on the active page (preserves the last editable layer). |
| `set_layer_state` | 写入 | `doc_id`, `revision`, `layer_name` | Set explicit visibility, printability and/or editability on one local layer; other flags stay unchanged. |
| `reorder_layer` | 写入 | `doc_id`, `revision`, `layer_name`, `reference_layer`, `position` | Move a local layer directly above or below a distinct reference layer, preserving flags and contents. |
| `create_guide` | 写入 | `doc_id`, `revision`, `orientation`, `position_mm` | Create a nonprinting page-local vertical guide measured from the left, or horizontal guide from the top, in mm. |
| `create_angled_guide` | 写入 | `doc_id`, `revision`, `x_mm`, `y_mm`, `angle_deg` | Create a nonprinting page-local angled guide through (x_mm, y_mm) at angle_deg CCW. |
| `delete_guides` | 写入 | `doc_id`, `revision` | Delete all, horizontal, or vertical guide lines on the active page. |

### 3. 基础绘图与批量矢量（12 个）

| 工具名 | 类型 | 必填参数 | 功能说明 |
| --- | :---: | --- | --- |
| `create_rectangle` | 写入 | `width_mm`, `height_mm`, `doc_id`, `revision`, `x_mm`, `y_mm` | Place a rectangle in mm from page top left in an owned test page. |
| `create_ellipse` | 写入 | `width_mm`, `height_mm`, `doc_id`, `revision`, `x_mm`, `y_mm` | Create an ellipse or circle in the specified bounding box in mm from page top left. |
| `create_path` | 写入 | `doc_id`, `revision`, `start`, `segments`, `closed` | Draw an open or closed path. Each segment has an end and optionally two cubic Bezier controls. All coordinates are absolute mm from page top left. |
| `create_polygon` | 写入 | `doc_id`, `revision`, `center_x_mm`, `center_y_mm`, `radius_mm`, `sides` | Create a native polygon or star centered at (center_x_mm, center_y_mm) with explicit sides, radius, angle, and optional style. |
| `create_spiral` | 写入 | `doc_id`, `revision`, `x_mm`, `y_mm`, `width_mm`, `height_mm` | Create a symmetric or logarithmic spiral in the given bounding box in mm from page top left. |
| `create_grid_boxes` | 写入 | `doc_id`, `revision`, `x_mm`, `y_mm`, `width_mm`, `height_mm`, `columns`, `rows` | Create a grouped grid of columns x rows boxes in mm from page top left after checking the page shape budget. |
| `create_dimension` | 写入 | `doc_id`, `revision`, `mode`, `point1`, `point2` | Create a native editable linear (horizontal, vertical, slanted) or angular dimension (type 14) on the active page. Note: CorelDRAW v26.2 COM ignores formatting parameters (prefix, suffix, precision, show_units, boxed_text) and uses document defaults. |
| `create_connector` | 写入 | `doc_id`, `revision`, `start`, `end` | Create a native straight, right-angle, B-spline, or Bezier connector (type 19) between shape anchors and/or free points. |
| `create_shapes_batch` | 写入 | `doc_id`, `revision` | Create up to 5000 styled shapes in one undo group on an owned page. Supply shapes or an approved JSON asset ID. |
| `import_asset` | 写入 | `width_mm`, `height_mm`, `doc_id`, `revision`, `x_mm`, `y_mm`, `asset` | Embed a locally approved PNG or restricted SVG by asset ID into the given box. |
| `import_file` | 写入 | `doc_id`, `revision`, `path` | Import a local image/SVG/AI/DXF/EPS/PDF file by absolute path with optional placement and sizing in mm. |
| `run_batch` | 写入 | `steps` 或 `steps_file` | Execute multiple CorelX-Pro tools sequentially in one request (inline steps or local steps_file JSON) with $prev.key / $0.key reference chaining and auto revision tracking. |

### 4. 对象选择、变换、排列与删除（22 个）

| 工具名 | 类型 | 必填参数 | 功能说明 |
| --- | :---: | --- | --- |
| `inspect_owned_shape` | 只读 | `doc_id`, `revision`, `shape_id` | Read geometry, stacking, fill, outline and type-specific details by shape ID in the current owned scratch document. |
| `find_shapes_by_rules` | 只读 | `doc_id`, `revision` | Filter owned shapes by Corel type, layer, effective visibility/lock and mm size ranges. All predicates are ANDed; groups/PowerClips traversed by default. |
| `select_shapes` | 写入 | `doc_id`, `revision` | Get, set, clear, or select all editable shapes in the CorelDRAW UI. |
| `set_locked` | 写入 | `doc_id`, `revision`, `shape_ids`, `locked` | Lock or unlock one or more shapes by StaticID. |
| `name_shape` | 写入 | `doc_id`, `revision`, `shape_id`, `name` | Assign a unique name for substitution on a working copy or in a publication series. |
| `move_shape` | 写入 | `x_mm`, `y_mm`, `doc_id`, `revision`, `shape_id` | Place a shape's bounding-box top left at absolute page coordinates in mm. |
| `resize_shape` | 写入 | `width_mm`, `height_mm`, `doc_id`, `revision`, `shape_id` | Set bounding-box width and height in mm while keeping the top left fixed. |
| `rotate_shape` | 写入 | `x_mm`, `y_mm`, `doc_id`, `revision`, `shape_id`, `angle_deg` | Set absolute counterclockwise rotation in degrees, then place the rotated bounding box by its top left in mm. |
| `skew_shape` | 写入 | `doc_id`, `revision`, `shape_id`, `axis`, `angle_deg` | Shear a plain rectangle, ellipse or curve by a relative angle on one axis. Keep the bounding box's top-left position. |
| `mirror_shape` | 写入 | `doc_id`, `revision`, `shape_id`, `axis` | Mirror an editable top-level object in its current bounding box. Horizontal swaps left and right. |
| `set_rotation_center` | 写入 | `doc_id`, `revision`, `shape_id`, `center_x_mm`, `center_y_mm` | Set a shape's rotation center in mm from page top left and optionally rotate around it via RotateEx. |
| `duplicate_shape` | 写入 | `x_mm`, `y_mm`, `doc_id`, `revision`, `shape_id` | Make an independent copy at absolute x/y in mm and return its new shape ID. |
| `clone_shape` | 写入 | `doc_id`, `revision`, `shape_id` | Create a linked clone of a shape offset by (offset_x_mm, offset_y_mm). |
| `repeat_shapes` | 写入 | `doc_id`, `revision`, `copies` | Step-and-repeat one shape or distinct shapes with signed mm offsets/spacing and optional page-bounds enforcement. |
| `copy_to_page` | 写入 | `doc_id`, `revision`, `shape_ids`, `from_page`, `to_page` | Copy native shapes to another page and optional layer while preserving page-relative mm coordinates. |
| `move_to_layer` | 写入 | `doc_id`, `revision`, `shape_id`, `name` | Move a top-level shape or group to a named editable layer on its page. |
| `arrange_shapes` | 写入 | `doc_id`, `revision`, `shape_ids`, `mode`, `reference` | Align objects to the first shape or page, or distribute equal gaps across their extent. |
| `order_shape` | 写入 | `doc_id`, `revision`, `shape_id`, `position` | Move a shape to the front or back of its layer. |
| `group_shapes` | 写入 | `doc_id`, `revision`, `shape_ids` | Group explicit top-level shape IDs on one local layer. |
| `ungroup_shapes` | 写入 | `doc_id`, `revision`, `shape_id` | Ungroup one group and return the new top-level member IDs. |
| `sort_named_groups` | 写入 | `x_mm`, `y_mm`, `doc_id`, `revision`, `columns` | Sort named top-level groups on one layer into a row-major grid by name. Preserve each group's geometry. |
| `delete_shape` | 写入 | `doc_id`, `revision`, `shape_ids` | Delete one or more shapes by StaticID on the active page. |

### 5. 布尔运算、曲线节点与结构加工（24 个）

| 工具名 | 类型 | 必填参数 | 功能说明 |
| --- | :---: | --- | --- |
| `boolean_shapes` | 写入 | `doc_id`, `revision`, `shape_id`, `target_id`, `operation` | Create weld, target-minus-source trim, intersection or compound path; preserve both originals. |
| `convert_to_curves_copy` | 写入 | `x_mm`, `y_mm`, `doc_id`, `revision`, `shape_id` | Create an independent editable curve from a plain rectangle, ellipse or single-line artistic text at x/y mm. Keep the source editable. |
| `outline_to_object_copy` | 写入 | `x_mm`, `y_mm`, `doc_id`, `revision`, `shape_id` | Make a filled curve from the stroke of a plain vector, positioned by its new top left in mm. Preserve the original stroke and fill. |
| `break_apart_curve_copy` | 写入 | `doc_id`, `revision`, `shape_id` | Split an independent copy of a compound curve into one top-level curve per subpath. Return part IDs and boxes; keep the compound original. |
| `reverse_curve` | 写入 | `doc_id`, `revision`, `shape_id` | Reverse winding direction of a curve or one one-based subpath on an owned page. |
| `join_subpaths` | 写入 | `doc_id`, `revision`, `shape_id` | Join touching open subpaths of a curve within tolerance_mm, optionally reversing subpaths. |
| `reduce_nodes_copy` | 写入 | `doc_id`, `revision`, `shape_id` | Create an independent node-reduced copy of a curve at (0, 0) offset, reporting metrics and enforcing optional max_deviation_mm. |
| `remove_overlaps_copy` | 写入 | `doc_id`, `revision`, `shape_id` | Create an independent overlap-free copy of a curve via Curve.RemoveOverlaps() at (0, 0) offset, keeping the original untouched. |
| `inspect_nodes` | 只读 | `doc_id`, `revision`, `shape_id` | Read curve subpaths and node coordinates in mm from page top left. |
| `move_node` | 写入 | `x_mm`, `y_mm`, `doc_id`, `revision`, `shape_id`, `node` | Move a curve node by its one-based index on the owned page. |
| `insert_curve_node` | 写入 | `doc_id`, `revision`, `shape_id`, `offset` | Insert a node on a one-based subpath or segment at an absolute (mm), relative, or parametric offset. |
| `set_bezier_handles` | 写入 | `doc_id`, `revision`, `shape_id`, `segment_index` | Set cubic Bezier control handles (mm from page top left) and/or endpoint node types on a one-based segment. |
| `round_curve_corners` | 写入 | `doc_id`, `revision`, `shape_id` | Apply fillet, scallop, or chamfer corner rounding to a whole curve or explicit one-based node indices. |
| `chamfer_shape` | 写入 | `doc_id`, `revision`, `shape_id`, `distance_mm` | Chamfer (bevel cut) the corners of a curve/rectangle in mm. |
| `scallop_shape` | 写入 | `doc_id`, `revision`, `shape_id`, `radius_mm` | Scallop (inward arc cut) the corners of a curve/rectangle in mm. |
| `set_rectangle_corners` | 写入 | `doc_id`, `revision`, `shape_id`, `style`, `radius_mm` | Apply one radius in mm and a round, scallop or chamfer style to all four corners of a native rectangle. |
| `offset_contour` | 写入 | `doc_id`, `revision`, `shape_id`, `direction`, `offset_mm` | Create a new closed offset curve from a vector shape, preserving its source. |
| `create_boundary_copy` | 写入 | `doc_id`, `revision` | Create a closed boundary curve copy around one or more editable shapes with DeleteSource hardcoded False. |
| `powerclip` | 写入 | `doc_id`, `revision`, `shape_id`, `target_id` | Place artwork inside a separate rectangle, ellipse or curve and center it. |
| `extract_powerclip_copy` | 写入 | `doc_id`, `revision`, `shape_id` | Extract independent copies of a PowerClip's contents to its layer; leave the original container intact. Offset in page mm (positive down). |
| `reposition_powerclip_content` | 写入 | `doc_id`, `revision`, `shape_id`, `offset_x_mm`, `offset_y_mm` | Translate direct PowerClip members by page millimetres without moving or resizing the container; positive Y is down. |
| `define_symbol` | 写入 | `doc_id`, `revision`, `shape_id`, `name` | Turn a plain vector or all-vector group into the first instance of a new named local symbol. The new instance ID is returned. |
| `place_symbol` | 写入 | `width_mm`, `height_mm`, `doc_id`, `revision`, `x_mm`, `y_mm`, `name` | Insert another linked instance of an existing document-local symbol in a specified box in mm. |
| `set_symbol_fill` | 写入 | `doc_id`, `revision`, `name`, `color` | Recolor all vector components of one local symbol definition with a uniform fill; all its instances update together. |

### 6. 富文本排版与字体管理（22 个）

| 工具名 | 类型 | 必填参数 | 功能说明 |
| --- | :---: | --- | --- |
| `list_fonts` | 只读 | 无 | Search installed Corel fonts by substring and paginate the matches. |
| `create_text` | 写入 | `doc_id`, `revision`, `x_mm`, `y_mm`, `text` | Place artistic text by its bounding-box top left in an owned test page. |
| `create_paragraph` | 写入 | `font`, `size_pt`, `bold`, `italic`, `alignment`, `width_mm`, `height_mm`, `doc_id`, `revision`, `x_mm`, `y_mm`, `text` | Create a paragraph text frame with explicit typography and report overflow. |
| `edit_text` | 写入 | `doc_id`, `revision`, `shape_id`, `text`, `size_pt` | Replace artistic text and set point size, retaining the bounding-box top left. |
| `format_text` | 写入 | `font`, `size_pt`, `bold`, `italic`, `alignment`, `doc_id`, `revision`, `shape_id` | Set font, size, weight, italic and paragraph alignment on a text object. |
| `format_word` | 写入 | `doc_id`, `revision`, `shape_id`, `word` | Style one exact case-sensitive whole word in editable text. Choose its occurrence (1-based); omitted style fields are retained. |
| `format_text_range` | 写入 | `doc_id`, `revision`, `shape_id`, `start`, `end` | Style a 0-based [start, end) Python character range inside editable text (converted to UTF-16 offsets for COM). |
| `replace_text` | 写入 | `doc_id`, `revision`, `find`, `replacement` | Find and replace text across the active page or entire document (including groups), preserving inline formatting when supported. |
| `replace_fields` | 写入 | `doc_id`, `revision`, `fields` | Replace uniquely named text fields on the owned working copy, retaining top-left placement. |
| `convert_text_kind` | 写入 | `doc_id`, `revision`, `shape_id`, `target` | Convert standalone editable text between artistic and paragraph kinds, preserving the complete story. |
| `fit_text_to_frame` | 写入 | `doc_id`, `revision`, `shape_id`, `min_size_pt` | Fit overflowing unlinked paragraph text using Corel's native sizing; never enlarge text or reduce it below the supplied minimum point size. |
| `extend_text_frame` | 写入 | `width_mm`, `height_mm`, `doc_id`, `revision`, `shape_id`, `x_mm`, `y_mm` | Continue the last paragraph frame into a new linked frame at x/y mm on the same page and layer. Both frames share one story. |
| `link_text_frames` | 写入 | `doc_id`, `revision`, `shape_id`, `target_id`, `mode` | Link a last frame to an empty standalone frame, or unlink an adjacent pair; preserve the shared story and both frame geometries. |
| `set_frame_columns` | 写入 | `doc_id`, `revision`, `shape_id`, `columns`, `gutter_mm` | Reflow one standalone paragraph frame into equal-width columns with a gutter in mm. One column with gutter 0 restores the full width. |
| `set_text_tracking` | 写入 | `doc_id`, `revision`, `shape_id`, `spacing` | Set native character spacing across one single-line artistic text object, retaining its top-left position and font size. |
| `set_paragraph_spacing` | 写入 | `doc_id`, `revision`, `shape_id` | Set line spacing, before/after paragraph spacing, and mm indents on a whole story or one 1-based paragraph. |
| `set_text_frame_alignment` | 写入 | `doc_id`, `revision`, `shape_id`, `alignment` | Set vertical alignment (top, center, bottom or full) on a plain paragraph text frame. |
| `set_opentype_features` | 写入 | `doc_id`, `revision`, `shape_id`, `features` | Set 4-character OpenType feature tags on a story or 0-based [start, end) range. Note: CorelDRAW v26.2 validates tags globally via App.GetSupportedOpenTypeFeatures() and does not verify per-font GSUB support. |
| `set_bullets` | 写入 | `doc_id`, `revision`, `shape_id` | Apply or remove paragraph bullet effects on a whole story or one 1-based paragraph frame. |
| `set_drop_cap` | 写入 | `doc_id`, `revision`, `shape_id` | Apply or remove paragraph drop-cap effects on a whole story or one 1-based paragraph frame. |
| `fit_text_to_path` | 写入 | `doc_id`, `revision`, `shape_id`, `path_id` | Fit editable text to a vector path (rectangle, ellipse, curve or polygon) and configure TextOnPath placement. |
| `place_text_inside` | 写入 | `doc_id`, `revision`, `text_id`, `container_id` | Place editable paragraph text inside a closed vector container shape. |

### 7. 色彩、填充、描边与箭头（14 个）

| 工具名 | 类型 | 必填参数 | 功能说明 |
| --- | :---: | --- | --- |
| `convert_colors` | 只读 | `values` | Batch convert #RRGGBB or cmyk:C,M,Y,K color specs via CorelDRAW's color management engine. |
| `set_fill` | 写入 | `doc_id`, `revision`, `shape_id`, `color` | Apply solid RGB (0..255) or CMYK (0..100) fill, or supply null for no fill. |
| `gradient_fill` | 写入 | `doc_id`, `revision`, `shape_id`, `start`, `end`, `kind`, `angle_deg` | Apply a two-stop linear or radial fountain fill and read both endpoint colors. |
| `set_gradient_stops` | 写入 | `doc_id`, `revision`, `shape_id`, `stops` | Replace all interior color stops in an existing linear or radial fountain fill. Keep endpoints and geometry. An empty list clears interior stops. |
| `set_spot_color` | 写入 | `doc_id`, `revision`, `shape_id`, `mode` | Apply a fixed-palette, named spot, or registration color to fill, outline, or both on a vector or text shape. Note: in by_name mode, palette_identifier expects a CorelDRAW palette GUID (PaletteIdentifier, e.g. fc6ccd74-10a8-4152-8901-a51facb47785 for PANTONE Coated), not a display name. |
| `set_outline` | 写入 | `doc_id`, `revision`, `shape_id`, `color` | Apply a solid-color outline with width in mm, or supply null color and omit width to remove it. |
| `set_pen_style` | 写入 | `doc_id`, `revision`, `shape_id`, `caps`, `join` | Set outline cap and join styles on an outlined vector shape. |
| `list_arrowheads` | 只读 | 无 | List native CorelDRAW outline arrowhead presets with index and name. |
| `set_outline_arrow` | 写入 | `doc_id`, `revision`, `shape_id` | Apply or remove native CorelDRAW start/end arrowheads on a shape's outline. |
| `set_overprint` | 写入 | `doc_id`, `revision`, `shape_id` | Set independent fill and outline overprints on vector artwork or text. False requests knockout. Omitted channels retain their state. |
| `copy_properties` | 写入 | `doc_id`, `revision`, `source_id`, `target_ids` | Eyedropper copy of fill, outline, and/or text properties from one source shape onto target shapes. |
| `adjust_color_tone` | 写入 | `doc_id`, `revision`, `shape_id`, `mode` | Apply native BCI, HSL, Color Balance, or Gamma color tone adjustment in place on a vector, text, or embedded bitmap shape. |
| `set_transparency` | 写入 | `doc_id`, `revision`, `shape_id`, `percent` | Apply uniform transparency from zero to one hundred percent. |
| `set_fountain_transparency` | 写入 | `doc_id`, `revision`, `shape_id` | Apply a native linear, radial, conical, or square fountain transparency with explicit blend mode and target channels. |

### 8. 交互式实时特效（9 个）

| 工具名 | 类型 | 必填参数 | 功能说明 |
| --- | :---: | --- | --- |
| `set_drop_shadow` | 写入 | `doc_id`, `revision`, `shape_id`, `offset_x_mm`, `offset_y_mm`, `opacity`, `feather`, `color` | Create or update a native flat drop shadow on a rectangle, ellipse, curve or artistic text. Address the source shape; positive Y is down. |
| `set_envelope` | 写入 | `doc_id`, `revision`, `shape_id`, `corners` | Map a vector or artistic text into four clockwise page points using a native putty envelope. Calling again edits the same envelope. |
| `create_blend` | 写入 | `doc_id`, `revision`, `shape_id`, `steps`, `target_id` | Create a live straight-line blend between shape_id and target_id on one layer. Return the group ID and Corel's actual start_id and end_id. |
| `set_blend_steps` | 写入 | `doc_id`, `revision`, `shape_id`, `steps` | Change the number of intermediate shapes in a live blend using the blend group's shape_id. |
| `create_contour_effect` | 写入 | `doc_id`, `revision`, `shape_id`, `offset_mm` | Create a live interactive contour effect on a plain vector shape or artistic text. Note: in to_center mode, CorelDRAW computes the step count automatically from shape geometry and offset_mm, ignoring the passed steps value. |
| `set_lens_effect` | 写入 | `doc_id`, `revision`, `shape_id` | Create, update, or remove a native live lens effect on a vector shape. |
| `extrude_shape` | 写入 | `doc_id`, `revision`, `shape_id` | Apply a native 3D extrude effect with configurable type, depth, vanishing point, and bevel. |
| `distort_shape` | 写入 | `doc_id`, `revision`, `shape_id` | Apply a native push/pull, twister, or zipper distortion effect. |
| `clear_effect` | 写入 | `doc_id`, `revision`, `shape_id` | Clear a specific or all interactive effects on a shape, or separate effects into independent objects. |

### 9. 位图处理与矢量化（5 个）

| 工具名 | 类型 | 必填参数 | 功能说明 |
| --- | :---: | --- | --- |
| `rasterize_copy` | 写入 | `doc_id`, `revision`, `shape_id`, `dpi`, `mode` | Rasterize an independent duplicate at explicit DPI and color mode. |
| `bitmap_effect_copy` | 写入 | `doc_id`, `revision`, `shape_id`, `effect` | Render one bitmap by ID and embed a new RGB bitmap with inverted or posterized pixels and preserved alpha. |
| `resample_bitmap` | 写入 | `doc_id`, `revision`, `shape_id` | Resample an embedded bitmap in place by pixel dimensions and/or DPI within the 16 MP pixel budget. |
| `convert_bitmap_mode` | 写入 | `doc_id`, `revision`, `shape_id`, `mode` | Convert an embedded bitmap's color mode in place to grayscale, rgb, cmyk, or lab. |
| `trace_bitmap_copy` | 写入 | `doc_id`, `revision`, `shape_id` | Vectorize an embedded bitmap into editable curves using PowerTRACE while preserving the original bitmap. |

### 10. 二维码、条形码与数据合并（4 个）

| 工具名 | 类型 | 必填参数 | 功能说明 |
| --- | :---: | --- | --- |
| `generate_qrcode` | 写入 | `doc_id`, `revision`, `data`, `x_mm`, `y_mm`, `size_mm` | Generate a vector SVG QR code (via segno) and place it accurately at (x_mm, y_mm, size_mm). |
| `generate_barcode` | 写入 | `doc_id`, `revision`, `data`, `x_mm`, `y_mm`, `width_mm`, `height_mm` | Generate a vector SVG barcode (via python-barcode: code128/ean13/code39 etc.) and place it accurately in mm. |
| `read_table_data` | 只读 | `path` | Read local .csv/.tsv/.xlsx table data (no CorelDRAW COM needed) with headers and pagination. |
| `batch_merge_data` | 写入 | `template_path`, `data_path`, `output_dir` | Merge rows from a local .csv/.xlsx table into a template .cdr replacing {{field}} placeholders and export cdr/png/jpg/pdf/svg. |

### 11. 诊断、预检、差异比对与拼版（11 个）

| 工具名 | 类型 | 必填参数 | 功能说明 |
| --- | :---: | --- | --- |
| `preflight_document` | 只读 | `doc_id`, `revision`, `minimum_dpi` | Report document profiles, fonts, colors, overflow and bitmap DPI against the supplied threshold. |
| `inspect_page_extents` | 只读 | `doc_id`, `revision` | Report Corel's native page artwork bounds and overflow on each trim/bleed edge. Coordinates in mm from page top left. |
| `inspect_layers` | 只读 | `doc_id`, `revision` | List local and master/special layers, printability, visibility, editability and shape counts, without changing active page. |
| `inspect_text_flow` | 只读 | `doc_id`, `revision` | Read text-frame links, page/shape IDs, character counts and terminal overflow. Use overflow_only to page through overflowing frames. |
| `inspect_powerclips` | 只读 | `doc_id`, `revision` | List nested PowerClip containers and lock state; report immediate child IDs/bounds (first 100) and full immediate-content extent. |
| `inspect_color_usage` | 只读 | `doc_id`, `revision` | Report Corel's native colors per vector/text/symbol object, with RGB/CMYK components and spot names/tints. Excludes bitmap pixel colors. |
| `inspect_bitmap_links` | 只读 | `doc_id`, `revision` | List bitmap link metadata, original/current stored pixel dimensions and effective native DPI, without opening any external source. |
| `inspect_curve_metrics` | 只读 | `doc_id`, `revision` | Read native curve length, closed area and each subpath's length/direction/node count. Open curves have no enclosed area or winding direction. |
| `diff_page` | 只读 | `doc_id`, `revision` | Capture a semantic snapshot of the active page or diff added/removed/moved/text-changed shapes. |
| `compare_images` | 只读 | `reference_path`, `proof_path` | Compare two aligned local PNG/JPEG images via Pillow (no CorelDRAW COM needed) and return error metrics plus a false-color diff heatmap PNG. |
| `impose_grid` | 写入 | `width_mm`, `height_mm`, `doc_id`, `revision`, `rows`, `columns`, `slots` | Copy pages onto separate editable CDR sheets at original scale. Explicit row-major slots and counterclockwise rotation. |

### 12. 预览与全格式生产导出（8 个）

| 工具名 | 类型 | 必填参数 | 功能说明 |
| --- | :---: | --- | --- |
| `export_preview` | 写入 | `doc_id`, `revision`, `stem`, `dpi` | Publish a new PNG preview at the requested DPI. |
| `preview_inline` | 只读 | `doc_id`, `revision` | Render the active page or selection to PNG and return it inline as an MCP image plus saved path. |
| `export_file` | 写入 | `doc_id`, `revision`, `path` | Export document/page/selection to cdr/ai/bmp/dxf/dwg/eps/jpg/pdf/png/svg/svgz/tif/gif/webp/psd/wmf/emf/plt. |
| `batch_export` | 写入 | `doc_id`, `revision`, `output_dir` | Batch export multiple pages (e.g. 'all' or '1-3,5') to an output directory in the requested format. |
| `export_svg` | 写入 | `doc_id`, `revision`, `stem` | Export the active page, or one explicit top-level shape, through Corel's native SVG filter. Use a new filename stem. |
| `export_pdf` | 写入 | `doc_id`, `revision`, `stem`, `preset` | Publish one test page using the synthetic-proof PDF settings. |
| `publish_pdf` | 写入 | `doc_id`, `revision`, `stem`, `profile` | Preflight and publish all pages with explicit document profiles, PDF color, bleed and font settings. |
| `publish_series` | 写入 | `doc_id`, `revision`, `profile`, `rows` | Publish a table of text substitutions with one shared profile. Check complete and each row's ok, path or error message. |

---

## 二、高频实战 JSON 示例

### 1. 一句话单段中文富文本混排（`format_text_range`）
```json
{
  "doc_id": "<doc_id>",
  "revision": 3,
  "shape_id": 5,
  "start": 3,
  "end": 8,
  "font": "思源黑体 CN Heavy",
  "size_pt": 18,
  "fill": {"r": 14, "g": 107, "b": 21}
}
```
> **注意**：对于 `思源黑体 CN Heavy` / `Bold` 这类独立字重家族，请**不要**额外传 `"bold": true`，否则 CorelDRAW 回读 `Bold=False` 会触发回读校验报错。

### 2. 多工具连环原子批处理（`run_batch`）
```json
{
  "steps": [
    {"op": "create_document", "args": {"width_mm": 120, "height_mm": 60}},
    {"op": "create_rectangle", "args": {"doc_id": "$0.doc_id", "x_mm": 8, "y_mm": 8, "width_mm": 104, "height_mm": 44, "fill": {"color": {"r": 25, "g": 120, "b": 35}}}},
    {"op": "create_text", "args": {"doc_id": "$0.doc_id", "x_mm": 16, "y_mm": 22, "text": "CorelX-Pro 批量生成"}},
    {"op": "export_preview", "args": {"doc_id": "$0.doc_id", "stem": "batch_demo", "dpi": 150}}
  ]
}
```

### 3. 矢量二维码 & Code128 条形码
```json
{"doc_id": "<doc_id>", "revision": 1, "data": "https://github.com/linjian0507/CorelX-Pro", "x_mm": 10, "y_mm": 10, "size_mm": 30, "error_level": "m", "dark_color": "#0E6B15"}
```
```json
{"doc_id": "<doc_id>", "revision": 2, "barcode_type": "code128", "data": "CORELX-PRO-160", "x_mm": 50, "y_mm": 14, "width_mm": 60, "height_mm": 24, "show_text": true}
```

### 4. Excel / CSV 模板批量套版出稿（`batch_merge_data`）
在模板 CDR 中放入占位符如 `{{room}}`、`{{name}}`，准备 CSV/XLSX 表头同名即可：
```json
{
  "template_path": "C:\\path\\to\\doorplate_tpl.cdr",
  "data_path": "C:\\path\\to\\rooms.xlsx",
  "output_dir": "C:\\path\\to\\output",
  "export_format": "png",
  "naming_pattern": "door_{room}_{name}",
  "dpi": 300,
  "overwrite": true
}
```

### 5. 降版本保存给印厂（`save_attached_document`）& 激光切割导出（`export_file`）
```json
{"doc_id": "<doc_id>", "revision": 5, "destination_path": "C:\\out\\print_x7.cdr", "cdr_version": 17, "overwrite": true}
```
```json
{"doc_id": "<doc_id>", "revision": 6, "path": "C:\\out\\cut.dxf", "format": "dxf", "scope": "page", "overwrite": true}
```

---

## 三、CorelDRAW 2018 (`20.1.0.708`, v20) 实测兼容性与避坑指南

| 类别 | 实测结论 | 备注 / 解决方式 |
| --- | :---: | --- |
| 离线单元测试 | ✅ **229/229 通过** | 含 MCP / HTTP / JSON CLI / AXI 四端契约、v4 `steps_file` 与连续收尾零重复 flush、`defer_overflow_check`、溢出早退、`zoom_view` 百分比单位、v3 复合批量样式（含阴影组计数与失败透出）及排队超时防误停验证 |
| 多版本连接 (`running_process_factory`) | ✅ 通过 | 支持 `CORELX_PROGID=CorelDRAW.Application.20` / `.24`，或默认自动附着 |
| 快速字体枚举 (`list_fonts`) | ✅ **5.2 ms** | Windows GDI `EnumFontFamiliesExW` 提速约 **6,178 倍**（原 COM ~32 s） |
| 附着/预检/解绑用户文档 | ✅ 通过 | 附着 2.26 s，退出（含 `--discard-tests`）**绝不关闭用户文档** |
| 单段中文富文本 (`format_text_range`) | ✅ 通过 | 独立粗体字族勿额外传 `bold: true` |
| 极速矢量批处理 (`create_shapes_batch`) | ✅ **v3 复合样式** | 原生支持 `gradient`/`stops`、`transparency`、`shadow` 与圆角一次导入，计入顶层阴影组数量并在异常时透出摘要；CDR 2018 实测 **71 个复合图形仅 `11.13 s`** |
| 复合段落创建 (`create_paragraph`) | ✅ **v4 极速路径** | 支持 `fill`/`outline`/`vertical_alignment`/`line_spacing`/`first_line_indent_mm`/`char_spacing`/`ranges`/`defer_overflow_check`；消除双倍 `Overflow` 读取，批内跳过默认 `Bold`/`Italic=False` 写入与 `story.Text`/`row()` 回读 |
| 多工具复合批处理 (`run_batch`) | ✅ **v4 事务引擎（上限 500 步）** | 支持内联 `steps` 或本地 **`steps_file` JSON**；连续收尾（`save`/`export`/`zoom`/`detach`）仅做 **1 次** `flush_batch`；批内 `Optimization=True`、外层单次命令组、O(1) 缓存、轻量回读与毫秒级 `timing`。CDR 2018 v3 实测整张传单纯引擎 **`87.06 s`** / CPU `98.20 s` |
| 圆角矩形设置 (`set_rectangle_corners`) | ✅ **按需自愈刷新** | 仅在 `Optimization=True` 首次读到旧缓存半径时执行一次 `Refresh()` 校验并恢复优化模式，避免无谓全页重绘与误报 `GEOMETRY` |
| 文本流与溢出检查 (`inspect_text_flow`) | ✅ **v4 前置早退** | 优先走 `FindShapes("", 6, True)` 且 `overflow_only=True` 时先判断 `IsArtisticText`/`Overflow`，未溢出帧跳过 `Story.Length`/`Frame.Range`/`Layer.Name` 高开销读取 |
| 零克隆实时阴影 (`set_drop_shadow`) | ✅ **0.02 s（`OPT=True`）** | 彻底消除整文档 `doc.Clone()`，改为命令组 + 越界 `Undo()` 回滚（原版叠加重绘可达 11.5 s/次）；对象上限放宽至 `PAGE_SHAPES` |
| COM 忙重试与排队防误停 | ✅ 通过 | `RPC_E_CALL_REJECTED`/`RPC_E_SERVERCALL_RETRYLATER` 自动退避重试；`worker.py` 对 `run_batch` 动态扩容超时且排队取消不再误触发 `STOPPED` |
| 矢量二维码/条码 (`generate_qrcode` / `barcode`) | ✅ 通过 | 纯矢量 SVG 导入，可任意缩放不失真 |
| 模板批量合并 (`batch_merge_data`) | ✅ 通过 | 自动关闭临时副本，不污染工作区 |
| 视觉对比 (`compare_images`) & 内联预览 (`preview_inline`) | ✅ 通过 | 热力图 197 ms；内联预览直接返回 MCP `ImageContent` |
| 全格式导出 (`export_file`) | ✅ 通过 | `png`/`jpg`/`svg`/`eps`/`ai`/`dxf` 直出；`bmp`/`tif`/`webp`/`gif` 内置 Pillow 无损转码兜底 |
| `export_pdf` | ⚠️ 部分通过 | 纯矢量文档正常（精确尺寸）；含 `思源黑体 CN Heavy` 等部分 OTF/CFF 中文字体时 v20 `PublishToPDF` 报 `E_FAIL`，建议转曲副本或改用 SVG/PNG |
| `replace_text` | ✅ 通过 | 原生 `Story.Replace` 保留大致格式，但在 CDR 2018 混合中文富文本中局部颜色范围可能发生 ±1 字符偏移，替换后建议 `preview_inline` 核查 |
| `chamfer_shape` / `scallop_shape` | ✅ 通过 | 自动转曲线并采用 `Shape.Chamfer(d, d, True)` / `Shape.Scallop(r, True)` |
| 3D 挤出 / 扭曲 / 清除特效 / 箭头 / 吸管 / 克隆 / 文字置入图形 | ✅ 通过 | 全部在 CDR 2018 真机逐项通过 |
| 远程 Streamable HTTP (`corelx.mcp_http`) | ✅ 通过 | `/health` 返回 200；无 Token 调 `/mcp` 返回 401；带 Bearer Token 返回 200 且列出全部 160 工具 |
