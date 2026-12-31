"""CorelX-Pro Group A: Everyday editing, multi-format export, color conversion, selection, zoom & inline preview."""
import base64
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from .draw import MM, bounds, items
from .editing import shape_by_id
from .model import Fault


EXPORT_FILTERS = {
    "cdr": 1795,
    "ai": 1305,
    "bmp": 769,
    "dxf": 1296,
    "dwg": 1328,
    "eps": 1289,
    "jpg": 774,
    "jpeg": 774,
    "pdf": 1333,
    "png": 802,
    "svg": 1345,
    "svgz": 1346,
    "tif": 772,
    "tiff": 772,
    "gif": 771,
    "webp": 1380,
    "psd": 778,
    "wmf": 1297,
    "emf": 1298,
    "plt": 1295,
}
RASTER_FORMATS = {"png", "jpg", "jpeg", "tif", "tiff", "bmp", "gif", "webp", "psd"}
EXPORT_RANGES = {"document": 0, "page": 1, "selection": 2}


def _parse_color_spec(app, spec):
    s = spec.strip()
    if s.lower().startswith("cmyk:"):
        parts = [int(p.strip()) for p in s[5:].split(",")]
        if len(parts) != 4 or any(not (0 <= v <= 100) for v in parts):
            raise Fault("INVALID", f"Invalid CMYK color spec: {spec}")
        return app.CreateCMYKColor(*parts)
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", s)
    if m:
        h = m.group(1)
        return app.CreateRGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    raise Fault("INVALID", f"Color must be #RRGGBB or cmyk:C,M,Y,K (got {spec!r})")


def _color_dict(c):
    ctype = int(c.Type)
    if ctype == 2:
        vals = [int(c.CMYKCyan), int(c.CMYKMagenta), int(c.CMYKYellow), int(c.CMYKBlack)]
        return {"mode": "cmyk", "c": vals[0], "m": vals[1], "y": vals[2], "k": vals[3],
                "spec": f"cmyk:{vals[0]},{vals[1]},{vals[2]},{vals[3]}"}
    r, g, b = int(c.RGBRed), int(c.RGBGreen), int(c.RGBBlue)
    return {"mode": "rgb", "r": r, "g": g, "b": b, "hex": f"#{r:02X}{g:02X}{b:02X}"}


def _make_range(app, shapes):
    sr = app.CreateShapeRange()
    for sh in shapes:
        sr.Add(sh)
    return sr


def _walk_shapes(collection):
    out = []
    for sh in items(collection):
        out.append(sh)
        if int(sh.Type) == 7:
            out.extend(_walk_shapes(sh.Shapes))
    return out


def _find_any_shape(doc, sid):
    try:
        return shape_by_id(doc, sid, allow_blend=True)
    except Exception:
        pass
    for sh in _walk_shapes(doc.ActivePage.Shapes):
        if int(sh.StaticID) == sid:
            return sh
    raise Fault("NOT_FOUND", f"Shape StaticID {sid} not found on active page.")


def convert_colors(app, a):
    results = []
    for val in a.values:
        col = _parse_color_spec(app, val)
        if a.target == "cmyk":
            if int(col.Type) != 2:
                col.ConvertToCMYK()
        else:
            if int(col.Type) != 5:
                col.ConvertToRGB()
        results.append({"input": val, "output": _color_dict(col)})
    return {"target": a.target, "count": len(results), "results": results}


def list_arrowheads(app, a):
    col = app.ArrowHeads
    total = int(col.Count)
    rows = []
    for i in range(1, total + 1):
        ah = col.Item(i)
        name = ""
        try:
            name = str(ah.Name)
        except Exception:
            pass
        rows.append({"index": i, "name": name})
    if a.query:
        q = a.query.casefold()
        rows = [r for r in rows if q in r["name"].casefold()]
    return {"total": len(rows), "arrowheads": rows[a.offset:a.offset + a.limit]}


def preview_inline(app, doc, store_root, a):
    from PIL import Image

    page = doc.ActivePage
    w_mm, h_mm = float(page.SizeWidth), float(page.SizeHeight)
    rng = 1  # cdrCurrentPage
    area = page.BoundingBox
    if a.selection:
        sel = app.ActiveSelectionRange
        if not sel.Count:
            raise Fault("INVALID", "No active selection in CorelDRAW for selection preview.")
        rng = 2
        w_mm = max(1.0, float(sel.SizeWidth))
        h_mm = max(1.0, float(sel.SizeHeight))
        area = sel.BoundingBox

    scale = a.max_pixels / max(w_mm, h_mm, 1.0)
    pw = max(64, min(2400, int(round(w_mm * scale))))
    ph = max(64, min(2400, int(round(h_mm * scale))))
    dpi = max(18, min(600, int(round(pw * 25.4 / max(w_mm, 1.0)))))

    out_dir = Path(store_root) / "previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"inline_{doc.ActivePage.Index}_{pw}x{ph}.png"

    with TemporaryDirectory(dir=out_dir) as tmp:
        stage = Path(tmp) / "p.png"
        flt = doc.ExportBitmap(
            str(stage), EXPORT_FILTERS["png"], rng, 4, pw, ph, dpi, dpi,
            1, False, False, True, False, 0, None, area,
        )
        if flt is not None and hasattr(flt, "Finish"):
            flt.Finish()
        if not stage.is_file():
            raise Fault("EXPORT", "CorelDRAW did not generate inline preview PNG.")
        with Image.open(stage) as im:
            im.load()
            actual_size = list(im.size)
            im.save(out_path, format="PNG")

    raw = out_path.read_bytes()
    return {
        "path": str(out_path),
        "pixels": actual_size,
        "bytes": len(raw),
        "mime_type": "image/png",
        "selection": bool(a.selection),
        "_inline_image_base64": base64.b64encode(raw).decode("ascii"),
    }


def import_local_file(app, doc, path_str, x_mm=None, y_mm=None, width_mm=None, height_mm=None, layer_name=None):
    src = Path(path_str)
    if not src.is_file():
        raise Fault("NOT_FOUND", f"File not found: {src}")
    page = doc.ActivePage
    layer = doc.ActiveLayer
    if layer_name:
        matches = [l for l in items(page.Layers) if str(l.Name) == layer_name]
        if not matches:
            raise Fault("NOT_FOUND", f"Layer not found: {layer_name}")
        layer = matches[0]
    from .vectors import in_outer_command_group

    layer.Activate()
    doc.ClearSelection()
    group_started = False
    if not in_outer_command_group():
        doc.BeginCommandGroup("CorelX-Pro: import_file")
        group_started = True
    try:
        opts = app.CreateStructImportOptions()
        if int(app.VersionMajor) >= 25:
            ext = src.suffix.lower().lstrip(".")
            flt_id = EXPORT_FILTERS.get(ext, 0)
            imp = layer.ImportEx(str(src), flt_id, opts)
            if imp is not None and hasattr(imp, "Finish"):
                imp.Finish()
        else:
            layer.Import(str(src), 0, opts)
        sel = app.ActiveSelectionRange
        shapes = list(items(sel))
        if not shapes:
            raise Fault("IMPORT", "Import finished without selecting any shapes.")
        if width_mm is not None or height_mm is not None:
            cw = max(0.01, float(sel.SizeWidth))
            ch = max(0.01, float(sel.SizeHeight))
            if width_mm is not None and height_mm is not None:
                nw, nh = float(width_mm), float(height_mm)
            elif width_mm is not None:
                nw = float(width_mm)
                nh = ch * (nw / cw)
            else:
                nh = float(height_mm)
                nw = cw * (nh / ch)
            sel.SetSize(nw, nh)
        if x_mm is not None or y_mm is not None:
            cur_x = float(sel.LeftX) - float(page.LeftX)
            cur_y = float(page.TopY) - float(sel.TopY)
            tx = float(x_mm) if x_mm is not None else cur_x
            ty = float(y_mm) if y_mm is not None else cur_y
            sel.Move(tx - cur_x, cur_y - ty)
    finally:
        if group_started:
            doc.EndCommandGroup()
    placed = [
        {"shape_id": int(s.StaticID), "type": int(s.Type), "name": str(s.Name or ""), "bounds_mm": bounds(page, s)}
        for s in shapes
    ]
    return {"source": str(src), "layer": str(layer.Name), "count": len(placed), "shapes": placed}


def export_file(app, doc, a):
    out = Path(a.path)
    ext = (a.format or out.suffix.lstrip(".")).lower()
    if ext not in EXPORT_FILTERS:
        raise Fault("INVALID", f"Unsupported export format '{ext}'. Supported: {', '.join(sorted(EXPORT_FILTERS))}")
    if out.exists() and not a.overwrite:
        raise Fault("EXISTS", f"Output exists: {out}. Pass overwrite=true to replace.")
    out.parent.mkdir(parents=True, exist_ok=True)
    if ext == "cdr":
        opts = app.CreateStructSaveAsOptions()
        opts.Filter = EXPORT_FILTERS["cdr"]
        opts.Overwrite = bool(a.overwrite)
        opts.EmbedICCProfile = True
        if a.cdr_version is not None:
            max_v = int(app.VersionMajor)
            if a.cdr_version > max_v:
                raise Fault("INVALID", f"CorelDRAW v{max_v} cannot save to newer version v{a.cdr_version}.")
            opts.Version = int(a.cdr_version)
        doc.SaveAsCopy(str(out), opts)
    elif ext == "pdf":
        settings = doc.PDFSettings
        settings.Reset()
        settings.PublishRange = EXPORT_RANGES[a.scope]
        settings.IncludeBleed = False
        settings.CropMarks = False
        settings.RegistrationMarks = False
        try:
            settings.UsePageBoundingBox = True
        except AttributeError:
            pass
        doc.PublishToPDF(str(out))
    elif ext in RASTER_FORMATS:
        page = doc.ActivePage
        w_mm = float(page.SizeWidth)
        h_mm = float(page.SizeHeight)
        area = page.BoundingBox
        if a.scope == "selection":
            sel = app.ActiveSelectionRange
            if not sel.Count:
                raise Fault("INVALID", "No active selection to export.")
            w_mm = max(1.0, float(sel.SizeWidth))
            h_mm = max(1.0, float(sel.SizeHeight))
            area = sel.BoundingBox
        pw = max(1, int(round(w_mm * a.dpi / 25.4)))
        ph = max(1, int(round(h_mm * a.dpi / 25.4)))
        color_mode = 5 if a.color_mode == "cmyk" else 4
        if pw * ph > 64_000_000:
            raise Fault("LIMIT", f"Raster output too large ({pw}x{ph}). Lower dpi.")
        try:
            flt = doc.ExportBitmap(
                str(out), EXPORT_FILTERS[ext], EXPORT_RANGES[a.scope], color_mode,
                pw, ph, a.dpi, a.dpi, 1, False, bool(a.transparent), True, False, 0, None, area,
            )
            if flt is not None and hasattr(flt, "Finish"):
                flt.Finish()
        except Exception:
            if ext not in {"bmp", "tif", "tiff", "gif", "webp", "jpg", "jpeg"}:
                raise
        # Some CorelDRAW builds (e.g. v20) return silently without emitting bmp/tif/webp/gif;
        # fall back to lossless PNG export + Pillow transcode with preserved DPI.
        if (not out.is_file() or out.stat().st_size == 0) and ext in {"bmp", "tif", "tiff", "gif", "webp", "jpg", "jpeg"}:
            from PIL import Image
            with TemporaryDirectory(dir=out.parent) as tmp:
                stage_png = Path(tmp) / "stage.png"
                flt2 = doc.ExportBitmap(
                    str(stage_png), EXPORT_FILTERS["png"], EXPORT_RANGES[a.scope], color_mode,
                    pw, ph, a.dpi, a.dpi, 1, False, bool(a.transparent) and ext in {"webp", "gif", "tif", "tiff"},
                    True, False, 0, None, area,
                )
                if flt2 is not None and hasattr(flt2, "Finish"):
                    flt2.Finish()
                if stage_png.is_file():
                    pil_fmt = {"jpg": "JPEG", "jpeg": "JPEG", "tif": "TIFF", "tiff": "TIFF",
                               "bmp": "BMP", "gif": "GIF", "webp": "WEBP"}[ext]
                    with Image.open(stage_png) as im:
                        if pil_fmt in ("JPEG", "BMP") and im.mode in ("RGBA", "LA", "P"):
                            bg = Image.new("RGB", im.size, (255, 255, 255))
                            bg.paste(im.convert("RGBA"), mask=im.convert("RGBA").split()[-1])
                            im = bg
                        im.save(out, format=pil_fmt, dpi=(a.dpi, a.dpi))
    else:
        opts = app.CreateStructExportOptions()
        opts.Overwrite = bool(a.overwrite)
        try:
            flt = doc.ExportEx(str(out), EXPORT_FILTERS[ext], EXPORT_RANGES[a.scope], opts, None)
            if flt is not None and hasattr(flt, "Finish"):
                flt.Finish()
        except Exception:
            doc.Export(str(out), EXPORT_FILTERS[ext], EXPORT_RANGES[a.scope], opts, None)

    if not out.is_file() or out.stat().st_size == 0:
        raise Fault("EXPORT", f"CorelDRAW did not produce output file: {out}")
    return {"path": str(out), "format": ext, "scope": a.scope, "bytes": out.stat().st_size}


def _parse_page_spec(spec, total_pages):
    s = spec.strip().lower()
    if s in ("all", "*"):
        return list(range(1, total_pages + 1))
    pages = set()
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo_s, hi_s = part.split("-", 1)
            lo, hi = int(lo_s), int(hi_s)
            if lo < 1 or hi > total_pages or lo > hi:
                raise Fault("INVALID", f"Invalid page range '{part}' (document has {total_pages} pages).")
            pages.update(range(lo, hi + 1))
        else:
            p = int(part)
            if p < 1 or p > total_pages:
                raise Fault("INVALID", f"Page {p} out of range (1..{total_pages}).")
            pages.add(p)
    if not pages:
        raise Fault("INVALID", f"No pages selected by '{spec}'.")
    return sorted(pages)


def batch_export(app, doc, a):
    out_dir = Path(a.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ext = a.format.lower().lstrip(".")
    if ext not in EXPORT_FILTERS or ext == "cdr":
        raise Fault("INVALID", f"Unsupported batch_export format: {ext}")
    targets = _parse_page_spec(a.pages, int(doc.Pages.Count))
    orig_page = int(doc.ActivePage.Index)
    exported = []
    try:
        for p_idx in targets:
            page = doc.Pages.Item(p_idx)
            page.Activate()
            safe_name = re.sub(r'[\\/:*?"<>|]+', "_", str(page.Name or f"page_{p_idx}")).strip() or f"page_{p_idx}"
            out_path = out_dir / f"{a.prefix}{p_idx:03d}_{safe_name}.{ext}"
            from types import SimpleNamespace
            sub_a = SimpleNamespace(
                path=str(out_path), format=ext, scope="page", dpi=a.dpi,
                transparent=a.transparent, color_mode=a.color_mode,
                overwrite=a.overwrite, cdr_version=None,
            )
            exported.append(export_file(app, doc, sub_a))
    finally:
        doc.Pages.Item(orig_page).Activate()
    return {"output_dir": str(out_dir), "format": ext, "count": len(exported), "files": exported}


def undo_redo(doc, a):
    if a.action == "undo":
        ok = doc.Undo(int(a.steps))
    else:
        ok = doc.Redo(int(a.steps))
    return {"action": a.action, "steps": int(a.steps), "applied": bool(ok)}


def delete_shape(doc, a):
    deleted = []
    doc.BeginCommandGroup("CorelX-Pro: delete_shape")
    try:
        for sid in a.shape_ids:
            sh = _find_any_shape(doc, sid)
            sh.Delete()
            deleted.append(sid)
    finally:
        doc.EndCommandGroup()
    return {"deleted_ids": deleted, "count": len(deleted)}


def delete_layer(doc, a):
    page = doc.ActivePage
    layers = list(items(page.Layers))
    user_layers = [l for l in layers if not l.IsSpecialLayer and not l.Master]
    if len(user_layers) <= 1:
        raise Fault("INVALID", "Cannot delete the last editable layer on the page.")
    target = next((l for l in user_layers if str(l.Name) == a.name), None)
    if target is None:
        raise Fault("NOT_FOUND", f"Layer not found: {a.name}")
    count = int(target.Shapes.Count)
    target.Delete()
    return {"deleted_layer": a.name, "removed_shapes": count}


def delete_page(doc, a):
    total = int(doc.Pages.Count)
    if total <= 1:
        raise Fault("INVALID", "Cannot delete the only page in the document.")
    if a.page_index > total:
        raise Fault("NOT_FOUND", f"Page {a.page_index} does not exist (1..{total}).")
    page = doc.Pages.Item(a.page_index)
    name = str(page.Name)
    page.Delete()
    return {"deleted_page": a.page_index, "name": name, "remaining_pages": int(doc.Pages.Count)}


def delete_guides(doc, a):
    page = doc.ActivePage
    gl = page.GuidesLayer
    removed = 0
    doc.BeginCommandGroup("CorelX-Pro: delete_guides")
    try:
        for sh in list(items(gl.Shapes)):
            try:
                g = sh.Guide
                gtype = int(g.Type)  # 1=horizontal, 2=vertical, 3=slanted
            except Exception:
                gtype = 0
            if a.scope == "all" or (a.scope == "horizontal" and gtype == 1) or (a.scope == "vertical" and gtype == 2):
                sh.Delete()
                removed += 1
    finally:
        doc.EndCommandGroup()
    return {"scope": a.scope, "removed": removed}


def set_locked(doc, a):
    changed = []
    doc.BeginCommandGroup("CorelX-Pro: set_locked")
    try:
        for sid in a.shape_ids:
            sh = _find_any_shape(doc, sid)
            sh.Locked = bool(a.locked)
            changed.append(sid)
    finally:
        doc.EndCommandGroup()
    return {"locked": bool(a.locked), "shape_ids": changed, "count": len(changed)}


def select_shapes(app, doc, a):
    page = doc.ActivePage
    if a.action == "clear":
        doc.ClearSelection()
    elif a.action == "all":
        shapes = [s for s in items(page.Shapes) if not s.Locked and s.Layer.Editable and s.Layer.Visible]
        if shapes:
            _make_range(app, shapes).CreateSelection()
        else:
            doc.ClearSelection()
    elif a.action == "set":
        if not a.shape_ids:
            raise Fault("INVALID", "action='set' requires shape_ids.")
        shapes = [_find_any_shape(doc, sid) for sid in a.shape_ids]
        _make_range(app, shapes).CreateSelection()
    sel = app.ActiveSelectionRange
    ids = [int(s.StaticID) for s in items(sel)]
    return {"action": a.action, "selected_count": len(ids), "shape_ids": ids}


def zoom_view(app, doc, a):
    view = doc.ActiveWindow.ActiveView
    if a.target == "page":
        view.ToFitPage()
    elif a.target == "all_objects":
        view.ToFitAllObjects()
    elif a.target == "selection":
        view.ToFitSelection()
    elif a.target == "percent":
        if a.percent is None:
            raise Fault("INVALID", "target='percent' requires percent.")
        view.Zoom = float(a.percent)
    return {"target": a.target, "zoom_percent": round(float(view.Zoom), 2)}


def replace_text(doc, a):
    pages = list(items(doc.Pages)) if a.all_pages else [doc.ActivePage]
    total_hits = 0
    touched = []
    doc.BeginCommandGroup("CorelX-Pro: replace_text")
    try:
        for p in pages:
            for sh in _walk_shapes(p.Shapes):
                if int(sh.Type) != 6 or sh.Locked or not sh.Layer.Editable or not sh.Layer.Visible:
                    continue
                story = sh.Text.Story
                txt = str(story.Text)
                hits = txt.count(a.find) if a.case_sensitive else txt.casefold().count(a.find.casefold())
                if hits <= 0:
                    continue
                try:
                    story.Replace(a.find, a.replacement, a.case_sensitive, 0, True)
                except Exception:
                    if a.case_sensitive:
                        story.Text = txt.replace(a.find, a.replacement)
                    else:
                        story.Text = re.sub(re.escape(a.find), a.replacement, txt, flags=re.IGNORECASE)
                total_hits += hits
                touched.append({"page": int(p.Index), "shape_id": int(sh.StaticID), "hits": hits})
    finally:
        doc.EndCommandGroup()
    return {"find": a.find, "replacement": a.replacement, "replacements": total_hits, "shapes": touched}


def copy_to_page(app, doc, a):
    total_pages = int(doc.Pages.Count)
    if a.from_page > total_pages or a.to_page > total_pages:
        raise Fault("NOT_FOUND", f"Page index out of range (1..{total_pages}).")
    src_page = doc.Pages.Item(a.from_page)
    dst_page = doc.Pages.Item(a.to_page)
    dst_layer = dst_page.ActiveLayer
    if a.to_layer:
        matches = [l for l in items(dst_page.Layers) if str(l.Name) == a.to_layer]
        if not matches:
            raise Fault("NOT_FOUND", f"Target layer not found on page {a.to_page}: {a.to_layer}")
        dst_layer = matches[0]
    src_page.Activate()
    copied = []
    doc.BeginCommandGroup("CorelX-Pro: copy_to_page")
    try:
        for sid in a.shape_ids:
            sh = shape_by_id(doc, sid, allow_blend=True)
            rel_x = float(sh.LeftX) - float(src_page.LeftX)
            rel_y = float(src_page.TopY) - float(sh.TopY)
            dup = sh.Duplicate(0, 0)
            dup.MoveToLayer(dst_layer)
            dup.LeftX = float(dst_page.LeftX) + rel_x
            dup.TopY = float(dst_page.TopY) - rel_y
            copied.append({"source_id": sid, "new_id": int(dup.StaticID)})
        dst_page.Activate()
    finally:
        doc.EndCommandGroup()
    return {"from_page": a.from_page, "to_page": a.to_page, "to_layer": str(dst_layer.Name), "copied": copied}
