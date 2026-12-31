"""CorelX-Pro Group C: QR/Barcode, Excel/CSV table reading & data merge, semantic page diff, and multi-tool run_batch."""
import csv
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4

from pydantic import TypeAdapter, ValidationError

from .draw import batch_cache_clear, batch_cache_set, bounds, items
from .model import BatchStep, Fault
from . import pro_edit


_BATCH_STEPS_ADAPTER = TypeAdapter(list[BatchStep])


_PAGE_SNAPSHOTS = {}


def read_table_data(a):
    """Read CSV/TSV/XLSX table locally (no CorelDRAW COM required)."""
    src = Path(a.path)
    if not src.is_file():
        raise Fault("NOT_FOUND", f"Table file not found: {src}")
    ext = src.suffix.lower()
    rows = []
    if ext in (".csv", ".tsv"):
        delim = "\t" if ext == ".tsv" else ","
        with src.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f, delimiter=delim)
            rows = [list(r) for r in reader]
    elif ext in (".xlsx", ".xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(src, read_only=True, data_only=True)
        try:
            if isinstance(a.sheet, int):
                ws = wb.worksheets[a.sheet]
            else:
                ws = wb[a.sheet]
            for r in ws.iter_rows(values_only=True):
                rows.append(["" if v is None else str(v) for v in r])
        finally:
            wb.close()
    else:
        raise Fault("INVALID", f"Unsupported table format '{ext}'. Use .csv, .tsv, or .xlsx.")

    if not rows:
        return {"headers": [], "total_rows": 0, "rows": []}
    if a.has_header:
        headers = [str(h).strip() for h in rows[0]]
        data_rows = rows[1:]
        records = [
            {headers[i] if i < len(headers) else f"col_{i+1}": (r[i] if i < len(r) else "") for i in range(max(len(headers), len(r)))}
            for r in data_rows
        ]
    else:
        headers = [f"col_{i+1}" for i in range(len(rows[0]))]
        records = [{headers[i]: (r[i] if i < len(r) else "") for i in range(len(headers))} for r in rows]

    sliced = records[a.offset:a.offset + a.limit]
    return {"path": str(src), "headers": headers, "total_rows": len(records), "offset": a.offset, "rows": sliced}


def _snapshot_page_semantic(doc):
    page = doc.ActivePage
    out = {}
    for sh in items(page.Shapes):
        sid = int(sh.StaticID)
        stype = int(sh.Type)
        info = {
            "shape_id": sid,
            "type": stype,
            "name": str(sh.Name or ""),
            "layer": str(sh.Layer.Name),
            "bounds_mm": [round(v, 2) for v in bounds(page, sh)],
        }
        if stype == 6:
            try:
                info["text"] = str(sh.Text.Story.Text)
            except Exception:
                info["text"] = ""
        out[sid] = info
    return out


def diff_page(doc, doc_id, a):
    cur = _snapshot_page_semantic(doc)
    key = (doc_id, int(doc.ActivePage.Index))
    if a.action == "snapshot" or key not in _PAGE_SNAPSHOTS:
        _PAGE_SNAPSHOTS[key] = cur
        return {"action": "snapshot", "page": key[1], "shape_count": len(cur), "baseline_saved": True}
    prev = _PAGE_SNAPSHOTS[key]
    added = [cur[k] for k in sorted(cur.keys() - prev.keys())]
    removed = [prev[k] for k in sorted(prev.keys() - cur.keys())]
    moved_or_resized = []
    text_changed = []
    for k in sorted(cur.keys() & prev.keys()):
        if cur[k]["bounds_mm"] != prev[k]["bounds_mm"]:
            moved_or_resized.append({"shape_id": k, "before": prev[k]["bounds_mm"], "after": cur[k]["bounds_mm"]})
        if cur[k].get("text") != prev[k].get("text"):
            text_changed.append({"shape_id": k, "before": prev[k].get("text"), "after": cur[k].get("text")})
    if a.update_baseline:
        _PAGE_SNAPSHOTS[key] = cur
    return {
        "action": "diff",
        "page": key[1],
        "added": added,
        "removed": removed,
        "moved_or_resized": moved_or_resized,
        "text_changed": text_changed,
    }


def generate_qrcode(app, doc, store_root, a):
    import segno

    qr = segno.make(a.data, error=a.error_level)
    with TemporaryDirectory(dir=store_root) as tmp:
        svg_path = Path(tmp) / "qrcode.svg"
        qr.save(str(svg_path), kind="svg", scale=4, border=a.border, dark=a.dark_color, light=a.light_color)
        res = pro_edit.import_local_file(
            app, doc, str(svg_path),
            x_mm=a.x_mm, y_mm=a.y_mm, width_mm=a.size_mm, height_mm=a.size_mm,
        )
    return {"kind": "qrcode", "data": a.data, "error_level": a.error_level, "size_mm": a.size_mm, **res}


def generate_barcode(app, doc, store_root, a):
    import barcode
    from barcode.writer import SVGWriter

    try:
        cls = barcode.get_barcode_class(a.barcode_type.lower())
    except Exception as exc:
        raise Fault("INVALID", f"Unsupported barcode_type '{a.barcode_type}': {exc}") from None

    with TemporaryDirectory(dir=store_root) as tmp:
        bc = cls(a.data, writer=SVGWriter())
        saved = Path(bc.save(str(Path(tmp) / "barcode"), options={"write_text": bool(a.show_text)}))
        res = pro_edit.import_local_file(
            app, doc, str(saved),
            x_mm=a.x_mm, y_mm=a.y_mm, width_mm=a.width_mm, height_mm=a.height_mm,
        )
    return {"kind": "barcode", "barcode_type": a.barcode_type, "data": a.data, **res}


def batch_merge_data(app, store_root, a):
    tpl = Path(a.template_path)
    if not tpl.is_file():
        raise Fault("NOT_FOUND", f"Template CDR not found: {tpl}")
    from types import SimpleNamespace
    table = read_table_data(SimpleNamespace(path=a.data_path, sheet=a.sheet, has_header=True, offset=0, limit=500))
    rows = table["rows"]
    if not rows:
        raise Fault("INVALID", "No data rows found for batch merge.")

    out_dir = Path(a.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    fmt = a.export_format.lower().lstrip(".")
    produced = []
    for idx, row in enumerate(rows, 1):
        ctx = {**row, "_index": str(idx)}
        try:
            stem = a.naming_pattern.format(**ctx)
        except KeyError:
            stem = f"merge_{idx:03d}"
        stem = re.sub(r'[\\/:*?"<>|]+', "_", stem).strip() or f"merge_{idx:03d}"
        out_path = out_dir / f"{stem}.{fmt}"
        doc = app.OpenDocument(str(tpl))
        try:
            for k, v in row.items():
                placeholder = f"{{{{{k}}}}}"
                sub_a = SimpleNamespace(find=placeholder, replacement=str(v), all_pages=True, case_sensitive=True)
                pro_edit.replace_text(doc, sub_a)
            if fmt == "cdr":
                opts = app.CreateStructSaveAsOptions()
                opts.Filter = pro_edit.EXPORT_FILTERS["cdr"]
                opts.Overwrite = bool(a.overwrite)
                opts.EmbedICCProfile = True
                doc.SaveAs(str(out_path), opts)
                produced.append({"row": idx, "path": str(out_path), "bytes": out_path.stat().st_size})
            else:
                exp_a = SimpleNamespace(
                    path=str(out_path), format=fmt, scope="page", dpi=a.dpi,
                    transparent=False, color_mode="rgb", overwrite=a.overwrite, cdr_version=None,
                )
                produced.append({"row": idx, **pro_edit.export_file(app, doc, exp_a)})
        finally:
            doc.Dirty = False
            doc.Close()
    return {"template": str(tpl), "output_dir": str(out_dir), "count": len(produced), "files": produced}


_REF_RE = re.compile(r"^\$(prev|\d+)\.([A-Za-z0-9_]+)$")


def resolve_batch_refs(value, results):
    if isinstance(value, str):
        m = _REF_RE.fullmatch(value)
        if m:
            who, key = m.group(1), m.group(2)
            idx = len(results) - 1 if who == "prev" else int(who)
            if idx < 0 or idx >= len(results):
                raise Fault("INVALID", f"Batch reference '{value}' points out of range.")
            target = results[idx]
            if not isinstance(target, dict) or key not in target:
                raise Fault("INVALID", f"Batch reference '{value}' key '{key}' missing.")
            return target[key]
        return value
    if isinstance(value, list):
        return [resolve_batch_refs(v, results) for v in value]
    if isinstance(value, dict):
        return {k: resolve_batch_refs(v, results) for k, v in value.items()}
    return value


_FLUSH_BEFORE_OPS = {
    "save_as", "save_attached_document", "export_file", "export_preview",
    "preview_inline", "export_pdf", "export_svg", "publish_pdf",
    "batch_export", "undo_redo", "detach_document",
}
_TAIL_NO_REENTER_OPS = _FLUSH_BEFORE_OPS | {"zoom_view"}
_CACHE_INVALIDATING_OPS = {
    "activate_page", "delete_shape", "delete_page", "delete_layer",
    "group_shapes", "ungroup_shapes", "undo_redo", "boolean_shapes",
}
_NEW_DOC_OPS = {
    "create_document", "open_document", "open_template_copy",
    "attach_active_document", "attach_open_document",
}
_NO_REVISION_OPS = {
    "detach_document", "health", "list_documents", "inspect_document",
    "list_shapes", "design_guide", "compare_images", "read_table_data",
    "list_fonts", "list_assets", "list_arrowheads", "convert_colors",
}


def _set_optimization(service, state_box, enabled):
    adapter = getattr(service, "adapter", None)
    app = getattr(adapter, "app", None) if adapter is not None else None
    if app is None:
        return
    if enabled:
        if not state_box["active"]:
            try:
                state_box["prev"] = bool(app.Optimization)
                app.Optimization = True
                state_box["app"] = app
                state_box["active"] = True
            except Exception:
                pass
    else:
        if state_box["active"]:
            saved_app = state_box["app"] or app
            try:
                saved_app.Optimization = state_box["prev"]
            except Exception:
                pass
            state_box["active"] = False
            state_box["app"] = None


def _load_batch_steps(a):
    if a.steps is not None:
        return a.steps
    src = Path(a.steps_file)
    if not src.is_file():
        raise Fault("NOT_FOUND", f"Batch steps file not found: {src}")
    try:
        payload = json.loads(src.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise Fault("INVALID", f"Failed to read batch steps file: {exc}") from None
    raw_steps = payload.get("steps") if isinstance(payload, dict) else payload
    if not isinstance(raw_steps, list):
        raise Fault("INVALID", "Batch steps file must contain a JSON array or an object with a 'steps' array.")
    if not (1 <= len(raw_steps) <= 500):
        raise Fault("INVALID", f"Batch steps file must contain 1..500 steps (got {len(raw_steps)}).")
    try:
        return _BATCH_STEPS_ADAPTER.validate_python(raw_steps)
    except ValidationError as exc:
        raise Fault("INVALID", f"Invalid batch step in file: {exc.errors(include_input=False)[0]}") from None


def run_batch(service, a):
    steps = _load_batch_steps(a)
    if not steps:
        raise Fault("INVALID", "steps cannot be empty.")
    has_tx = hasattr(service, "_batch_active") and hasattr(service, "flush_batch")
    results = []
    latest_rev = {}
    opt_state = {"active": False, "prev": False, "app": None}
    t_total_0 = perf_counter()
    flush_ms = 0.0
    step_timings = []
    by_op = {}

    def enter_tx():
        if has_tx and not service._batch_active:
            service._batch_active = True
            batch_cache_set(True)
            _set_optimization(service, opt_state, True)

    def leave_tx(*, refresh_ui=True):
        nonlocal flush_ms
        if has_tx and (service._batch_active or service._batch_dirty or service._batch_cmd_groups):
            service._batch_active = False
            _set_optimization(service, opt_state, False)
            t_fl = perf_counter()
            try:
                service.flush_batch(refresh_ui=refresh_ui)
            finally:
                flush_ms += (perf_counter() - t_fl) * 1000.0
                batch_cache_set(False)
        elif has_tx:
            service._batch_active = False
            _set_optimization(service, opt_state, False)
            batch_cache_set(False)

    enter_tx()
    try:
        for i, step in enumerate(steps):
            if step.op == "run_batch":
                raise Fault("INVALID", "Nested run_batch is forbidden.")
            if has_tx:
                if step.op in _FLUSH_BEFORE_OPS and service._batch_active:
                    leave_tx(refresh_ui=True)
                elif not service._batch_active and step.op not in _TAIL_NO_REENTER_OPS:
                    enter_tx()
            resolved_args = resolve_batch_refs(dict(step.args), results)
            # Auto-chain revision for the same doc_id if omitted or marked "auto"
            did = resolved_args.get("doc_id")
            if did and did in latest_rev and step.op not in _NO_REVISION_OPS:
                if "revision" not in resolved_args or resolved_args.get("revision") is None:
                    resolved_args["revision"] = latest_rev[did]
            t_step = perf_counter()
            try:
                out = service.execute(step.op, resolved_args)
            except Exception as exc:
                msg = str(exc)
                code = getattr(exc, "code", "FAILED")
                raise Fault(code, f"run_batch failed at step {i} ({step.op}): {msg} (completed={len(results)})") from None
            step_ms = (perf_counter() - t_step) * 1000.0
            step_timings.append({"step": i, "op": step.op, "ms": round(step_ms, 2)})
            stat = by_op.setdefault(step.op, {"count": 0, "total_ms": 0.0, "max_ms": 0.0})
            stat["count"] += 1
            stat["total_ms"] += step_ms
            if step_ms > stat["max_ms"]:
                stat["max_ms"] = step_ms

            if has_tx and step.op in _CACHE_INVALIDATING_OPS:
                batch_cache_clear()

            results.append(out)
            if isinstance(out, dict) and "doc_id" in out and "revision" in out:
                latest_rev[out["doc_id"]] = out["revision"]
            if has_tx:
                if step.op in _FLUSH_BEFORE_OPS:
                    if i + 1 < len(steps) and steps[i + 1].op not in _TAIL_NO_REENTER_OPS:
                        enter_tx()
                elif step.op in _NEW_DOC_OPS and isinstance(out, dict) and "doc_id" in out:
                    new_did = out["doc_id"]
                    rec = getattr(service, "documents", {}).get(new_did)
                    if rec is not None and service._batch_active:
                        service._batch_guarded.add(new_did)
                        if hasattr(service, "_begin_batch_group"):
                            service._begin_batch_group(new_did, rec.doc)
                    if service._batch_active:
                        _set_optimization(service, opt_state, True)
        leave_tx(refresh_ui=True)
        total_ms = (perf_counter() - t_total_0) * 1000.0
        by_op_out = {
            op_name: {
                "count": st["count"],
                "total_ms": round(st["total_ms"], 2),
                "avg_ms": round(st["total_ms"] / st["count"], 2),
                "max_ms": round(st["max_ms"], 2),
            }
            for op_name, st in sorted(by_op.items(), key=lambda kv: kv[1]["total_ms"], reverse=True)
        }
        slowest = sorted(step_timings, key=lambda x: x["ms"], reverse=True)[:10]
        return {
            "completed": len(results),
            "results": results,
            "revisions": latest_rev,
            "timing": {
                "total_ms": round(total_ms, 2),
                "flush_ms": round(flush_ms, 2),
                "by_op_ms": by_op_out,
                "slowest": slowest,
            },
        }
    finally:
        leave_tx(refresh_ui=True)
