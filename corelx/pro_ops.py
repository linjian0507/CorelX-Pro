"""CorelX-Pro unified helpers: image diff heatmap, built-in design guide, and fast Windows font enumeration."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import sys
from uuid import uuid4

from .model import Fault


_GUIDES = {
    "overview": (
        "# CorelX-Pro Design & Automation Guide (Overview)\n\n"
        "CorelX-Pro unifies CorelX's 122 native CorelDRAW operations (v17-v26) with live document "
        "attachment, image diff proofing, fast Windows GDI font discovery, and built-in guidance.\n\n"
        "## Recommended workflow\n"
        "1. Call `health` first (check `major`, `prog_id`, `connection_method`, `documents`).\n"
        "2. For a **new** design, call `create_document(width_mm, height_mm)`. For an **open CDR**, "
        "call `attach_active_document` or `attach_open_document` (user docs are NEVER closed on exit).\n"
        "3. Query fonts with `list_fonts(query=...)` (fast Windows GDI enumeration; skip `@` vertical faces).\n"
        "4. Build large vector layers with `create_shapes_batch` (fast SVG import, ~1.8s for 100 shapes on v20).\n"
        "5. Use `format_text_range` for inline rich text (mixed color/size/font inside a SINGLE editable Chinese/Latin paragraph).\n"
        "6. Render with `export_preview`, compare with `compare_images(reference_path, proof_path)` heatmap, refine largest error, repeat.\n"
        "7. Save attached user files with `save_attached_document`, or publish scratch files with `save_as`, then `detach_document`.\n\n"
        "Topics: `overview`, `typography`, `batch`, `attach`, `proof`, `v20_notes`."
    ),
    "typography": (
        "# Typography & Inline Rich Text\n\n"
        "- Use `format_text_range` with 0-based Python `[start, end)` indices (automatically converted to UTF-16 for COM).\n"
        "- Avoid `@`-prefixed vertical CJK font names.\n"
        "- **Important**: For standalone heavy/bold font families (e.g. `思源黑体 CN Heavy`, `思源黑体 CN Bold`), "
        "do **NOT** pass `bold=true` — CorelDRAW reads back `Bold == False` for named weight families and triggers a VERIFY mismatch.\n"
        "- Convert artistic text to a wrapping paragraph frame with `convert_text_kind(target='paragraph')`, "
        "then use `resize_shape`, `set_paragraph_spacing`, `set_text_frame_alignment`, and `set_bullets`.\n"
        "- Curved lettering: draw an open curve with `create_path`, then call `fit_text_to_path`."
    ),
    "batch": (
        "# High-Speed Vector Batching (`create_shapes_batch`)\n\n"
        "- Accepts up to 5,000 styled `rect`, `ellipse`, or `path` items in a single Undo command group.\n"
        "- Uses internal SVG import (`layer.Import(path, 0, opts)` on CorelDRAW <= v24, `ImportEx` on v25+).\n"
        "- Remember schema shape: `{\"type\": \"rect\", \"x_mm\": 10, \"y_mm\": 10, \"width_mm\": 8, \"height_mm\": 8, \"fill\": {\"color\": {\"r\": 30, \"g\": 120, \"b\": 40}}}`.\n"
        "- Prefer batching repeating vector motifs/grids instead of issuing dozens of individual create calls."
    ),
    "attach": (
        "# Live Document Attachment & Safety\n\n"
        "- `attach_active_document` attaches the currently active open drawing in CorelDRAW.\n"
        "- `attach_open_document` targets an open drawing by `document_index` or `name_or_path`.\n"
        "- All attached documents keep full revision/snapshot safety guards (`doc_id` + `revision`).\n"
        "- If the user's document unit is not mm and `convert_to_mm=true`, CorelX-Pro records the original unit, "
        "switches to mm during edits, and restores the original unit on `detach_document` or exit.\n"
        "- **Safety guarantee**: Attached user documents are NEVER closed on shutdown, even with `--discard-tests`.\n"
        "- Use `save_attached_document` to save in place (omit `destination_path`) or Save As a new `.cdr`."
    ),
    "proof": (
        "# Visual Proofing & Image Diff Heatmap (`compare_images`)\n\n"
        "- Render the CorelDRAW page via `export_preview(dpi=...)`.\n"
        "- Call `compare_images(reference_path, proof_path, max_edge=768)` (pure local Pillow, no CorelDRAW COM needed).\n"
        "- Inspect `mean_absolute_rgb_error`, `pixels_over_mean_delta_16`, `worst_tile` (1-based 8x8 grid), "
        "and open `heatmap_path` to spot the largest visual discrepancy.\n"
        "- Fix the biggest layout, typography, alignment, or color error first, then re-render and re-compare."
    ),
    "v20_notes": (
        "# CorelDRAW Multi-Version Notes (v17-v26)\n\n"
        "- Select a specific version via `CORELX_PROGID=CorelDRAW.Application.20` (2018) or `.24` (2022).\n"
        "- Override minimum allowed version with `CORELX_MIN_VERSION` (default: 17).\n"
        "- Tested on CorelDRAW 2018 (`20.1.0.708`): `format_text_range`, `create_shapes_batch` (~1.8s / 100 rects), "
        "`gradient_fill`, `set_drop_shadow`, `set_fountain_transparency`, `create_contour_effect`, `set_lens_effect`, "
        "`set_opentype_features`, `fit_text_to_path`, `export_preview`, `preflight_document`, `save_as`, and `export_svg` all pass.\n"
        "- Known v20 limitation: `PublishToPDF` works for pure vector pages but can return `E_FAIL` on pages using certain "
        "OTF/CFF CJK fonts (e.g. `思源黑体 CN Heavy`); convert text to curves on a copy or export PNG/SVG when needed.\n"
        "- Font list speedup: set `CORELX_FONT_SOURCE=com` only if you need raw COM `App.FontList` instead of fast Windows GDI enumeration."
    ),
}


def design_guide(a):
    topic = getattr(a, "topic", "overview")
    if topic not in _GUIDES:
        raise Fault("INVALID", f"Unknown design_guide topic: {topic}")
    return {"topic": topic, "topics": sorted(_GUIDES), "guide": _GUIDES[topic]}


def _to_rgb_on_white(img):
    from PIL import Image
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        return Image.alpha_composite(bg, rgba).convert("RGB")
    return img.convert("RGB")


def _heat_color(delta):
    """Map mean RGB delta [0..255] to black -> blue -> cyan -> yellow -> red."""
    t = min(1.0, max(0.0, delta / 128.0))
    if t < 0.25:
        u = t / 0.25
        return (0, 0, int(255 * u))
    if t < 0.5:
        u = (t - 0.25) / 0.25
        return (0, int(255 * u), 255)
    if t < 0.75:
        u = (t - 0.5) / 0.25
        return (int(255 * u), 255, int(255 * (1.0 - u)))
    u = (t - 0.75) / 0.25
    return (255, int(255 * (1.0 - u)), 0)


def compare_images(a, store_root):
    """Compare two aligned local PNG/JPEG images and write a false-color diff heatmap PNG."""
    from PIL import Image

    ref_path = Path(a.reference_path)
    proof_path = Path(a.proof_path)
    if not ref_path.is_file():
        raise Fault("NOT_FOUND", f"Reference image not found: {ref_path}")
    if not proof_path.is_file():
        raise Fault("NOT_FOUND", f"Proof image not found: {proof_path}")

    with Image.open(ref_path) as ref_raw, Image.open(proof_path) as proof_raw:
        ref = _to_rgb_on_white(ref_raw)
        proof = _to_rgb_on_white(proof_raw)

    rw, rh = ref.size
    max_edge = int(a.max_edge)
    scale = min(1.0, max_edge / max(rw, rh))
    tw = max(1, int(round(rw * scale)))
    th = max(1, int(round(rh * scale)))

    ref_s = ref.resize((tw, th), Image.Resampling.LANCZOS)
    proof_s = proof.resize((tw, th), Image.Resampling.LANCZOS)

    get_px = getattr(ref_s, "get_flattened_data", ref_s.getdata)
    ref_px = list(get_px())
    proof_px = list(getattr(proof_s, "get_flattened_data", proof_s.getdata)())
    total_px = tw * th
    sum_err = 0.0
    over_16 = 0
    grid = [[0.0] * 8 for _ in range(8)]
    counts = [[0] * 8 for _ in range(8)]
    lut = [_heat_color(i) for i in range(256)]
    heat_px = [None] * total_px

    for idx in range(total_px):
        r1, g1, b1 = ref_px[idx]
        r2, g2, b2 = proof_px[idx]
        d = (abs(r1 - r2) + abs(g1 - g2) + abs(b1 - b2)) / 3.0
        sum_err += d
        if d > 16.0:
            over_16 += 1
        y = idx // tw
        x = idx - y * tw
        gr = min(7, (y * 8) // th)
        gc = min(7, (x * 8) // tw)
        grid[gr][gc] += d
        counts[gr][gc] += 1
        heat_px[idx] = lut[min(255, int(round(d)))]

    worst_r, worst_c, worst_e = 1, 1, -1.0
    for gr in range(8):
        for gc in range(8):
            if counts[gr][gc]:
                avg = grid[gr][gc] / counts[gr][gc]
                if avg > worst_e:
                    worst_e = avg
                    worst_r, worst_c = gr + 1, gc + 1

    heat = Image.new("RGB", (tw, th))
    heat.putdata(heat_px)

    if a.heatmap_path:
        out_path = Path(a.heatmap_path)
        if out_path.suffix.lower() != ".png":
            raise Fault("INVALID", "heatmap_path must end with .png")
        out_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        out_dir = Path(store_root) / f"diff-{uuid4().hex[:8]}"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "heatmap.png"
    heat.save(out_path, format="PNG")

    return {
        "width": tw,
        "height": th,
        "mean_absolute_rgb_error": round(sum_err / total_px, 3),
        "pixels_over_mean_delta_16": over_16,
        "worst_tile": {"row": worst_r, "column": worst_c, "mean_error": round(max(0.0, worst_e), 3)},
        "heatmap_path": str(out_path),
    }


def windows_fonts(charset=1):
    """Fast Windows GDI font enumeration (~20ms vs ~30s Corel COM App.FontList)."""
    if sys.platform != "win32" or os.name != "nt":
        return []
    if not hasattr(ctypes, "WinDLL") or not hasattr(ctypes, "WINFUNCTYPE"):
        return []

    class LOGFONTW(ctypes.Structure):
        _fields_ = [
            ("lfHeight", wintypes.LONG), ("lfWidth", wintypes.LONG),
            ("lfEscapement", wintypes.LONG), ("lfOrientation", wintypes.LONG),
            ("lfWeight", wintypes.LONG), ("lfItalic", wintypes.BYTE),
            ("lfUnderline", wintypes.BYTE), ("lfStrikeOut", wintypes.BYTE),
            ("lfCharSet", wintypes.BYTE), ("lfOutPrecision", wintypes.BYTE),
            ("lfClipPrecision", wintypes.BYTE), ("lfQuality", wintypes.BYTE),
            ("lfPitchAndFamily", wintypes.BYTE), ("lfFaceName", wintypes.WCHAR * 32),
        ]

    enum_proc = ctypes.WINFUNCTYPE(
        ctypes.c_int, ctypes.POINTER(LOGFONTW), ctypes.c_void_p, wintypes.DWORD, wintypes.LPARAM
    )
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.ReleaseDC.restype = ctypes.c_int
    gdi32.EnumFontFamiliesExW.argtypes = [
        wintypes.HDC, ctypes.POINTER(LOGFONTW), enum_proc, wintypes.LPARAM, wintypes.DWORD
    ]
    gdi32.EnumFontFamiliesExW.restype = ctypes.c_int

    names = set()

    def callback(lf, _tm, _font_type, _lparam):
        face = lf.contents.lfFaceName
        if face and not face.startswith("@"):
            names.add(face)
        return 1

    hdc = user32.GetDC(None)
    if not hdc:
        return []
    try:
        for cs in (charset, 2):  # requested charset + SYMBOL_CHARSET
            lf = LOGFONTW()
            lf.lfCharSet = cs
            gdi32.EnumFontFamiliesExW(hdc, ctypes.byref(lf), enum_proc(callback), 0, 0)
    finally:
        user32.ReleaseDC(None, hdc)
    return sorted(names)
