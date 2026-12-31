"""CorelX-Pro Group B: Advanced vector & interactive effects (arrows, eyedropper, text inside, clone, extrude, distort, chamfer/scallop, clear effect)."""
from .draw import bounds
from .editing import shape_by_id
from .model import Fault


_EXTRUDE_TYPES = {
    "small_back": 1,
    "small_front": 2,
    "big_back": 3,
    "big_front": 4,
    "back_parallel": 5,
    "front_parallel": 6,
}

_EFFECT_TYPES = {
    "all": 0,
    "blend": 1,
    "contour": 2,
    "distortion": 3,
    "drop_shadow": 4,
    "envelope": 5,
    "extrude": 6,
    "lens": 7,
    "perspective": 8,
    "text_on_path": 9,
}


def _resolve_arrowhead(app, spec):
    if spec is None:
        return None
    s = str(spec).strip()
    if s.lower() in ("none", "0", ""):
        return 0
    col = app.ArrowHeads
    if s.isdigit():
        idx = int(s)
        if 1 <= idx <= int(col.Count):
            return col.Item(idx)
        raise Fault("NOT_FOUND", f"Arrowhead index {idx} out of range (1..{col.Count}).")
    needle = s.casefold()
    for i in range(1, int(col.Count) + 1):
        ah = col.Item(i)
        try:
            if str(ah.Name).casefold() == needle:
                return ah
        except Exception:
            pass
    raise Fault("NOT_FOUND", f"Unknown arrowhead '{spec}'. Call list_arrowheads first.")


def set_outline_arrow(app, doc, a):
    sh = shape_by_id(doc, a.shape_id, allow_blend=True)
    outline = sh.Outline
    if int(outline.Type) == 0:
        outline.Type = 1
        outline.Width = 0.5
    doc.BeginCommandGroup("CorelX-Pro: set_outline_arrow")
    try:
        if a.start_arrow is not None:
            ah = _resolve_arrowhead(app, a.start_arrow)
            if ah == 0:
                outline.StartArrow = app.ArrowHeads.Item(1)
                try:
                    outline.SetNoStartArrow()
                except Exception:
                    pass
            else:
                outline.StartArrow = ah
        if a.end_arrow is not None:
            ah = _resolve_arrowhead(app, a.end_arrow)
            if ah == 0:
                try:
                    outline.SetNoEndArrow()
                except Exception:
                    pass
            else:
                outline.EndArrow = ah
    finally:
        doc.EndCommandGroup()
    return {
        "shape_id": int(sh.StaticID),
        "start_arrow": a.start_arrow,
        "end_arrow": a.end_arrow,
    }


def copy_properties(doc, a):
    src = shape_by_id(doc, a.source_id, allow_blend=True)
    # cdrCopyProperties bitmask: 1=OutlinePen, 2=OutlineColor, 4=Fill, 8=TextProperties
    mask = 0
    if a.outline:
        mask |= 3
    if a.fill:
        mask |= 4
    if a.text:
        mask |= 8
    if mask == 0:
        raise Fault("INVALID", "Enable at least one of fill, outline, or text.")
    copied = []
    doc.BeginCommandGroup("CorelX-Pro: copy_properties")
    try:
        for tid in a.target_ids:
            dst = shape_by_id(doc, tid, allow_blend=True)
            dst.CopyPropertiesFrom(src, mask)
            copied.append(tid)
    finally:
        doc.EndCommandGroup()
    return {"source_id": a.source_id, "target_ids": copied, "mask": mask}


def place_text_inside(doc, a):
    text_sh = shape_by_id(doc, a.text_id, allow_blend=False)
    container = shape_by_id(doc, a.container_id, allow_blend=False)
    if int(text_sh.Type) != 6:
        raise Fault("INVALID", "text_id must be a text shape.")
    doc.BeginCommandGroup("CorelX-Pro: place_text_inside")
    try:
        if text_sh.Text.IsArtisticText:
            text_sh.Text.ConvertToParagraph()
            text_sh = shape_by_id(doc, a.text_id, allow_blend=False)
        res = container.PlaceTextInside(text_sh)
    finally:
        doc.EndCommandGroup()
    return {
        "container_id": int(container.StaticID),
        "text_id": int(res.StaticID) if res is not None else int(text_sh.StaticID),
        "placed": True,
    }


def clone_shape(doc, a):
    src = shape_by_id(doc, a.shape_id, allow_blend=True)
    page = doc.ActivePage
    doc.BeginCommandGroup("CorelX-Pro: clone_shape")
    try:
        cl = src.Clone(float(a.offset_x_mm), -float(a.offset_y_mm))
    finally:
        doc.EndCommandGroup()
    return {"source_id": a.shape_id, "clone_id": int(cl.StaticID), "bounds_mm": bounds(page, cl)}


def extrude_shape(doc, a):
    sh = shape_by_id(doc, a.shape_id, allow_blend=False)
    page = doc.ActivePage
    etype = _EXTRUDE_TYPES[a.extrude_type]
    vp_x = float(page.LeftX) + float(a.vp_x_mm)
    vp_y = float(page.TopY) - float(a.vp_y_mm)
    doc.BeginCommandGroup("CorelX-Pro: extrude_shape")
    try:
        # cdrVPLockedToShape = 1
        eff = sh.CreateExtrude(etype, 1, vp_x, vp_y, float(a.depth), 0, None, None, float(a.bevel_depth_mm), 45, None, False)
        ok = eff is not None
    finally:
        doc.EndCommandGroup()
    return {"shape_id": int(sh.StaticID), "extrude_type": a.extrude_type, "depth": float(a.depth), "applied": ok}


def distort_shape(doc, a):
    sh = shape_by_id(doc, a.shape_id, allow_blend=False)
    ox = float(sh.CenterX)
    oy = float(sh.CenterY)
    doc.BeginCommandGroup("CorelX-Pro: distort_shape")
    try:
        if a.distort_type == "push_pull":
            sh.CreatePushPullDistortion(ox, oy, int(a.amplitude))
        elif a.distort_type == "twister":
            sh.CreateTwisterDistortion(ox, oy, float(a.angle_deg))
        else:
            sh.CreateZipperDistortion(ox, oy, int(a.amplitude), int(a.frequency), False, False, False)
    finally:
        doc.EndCommandGroup()
    return {"shape_id": int(sh.StaticID), "distort_type": a.distort_type, "applied": True}


def _apply_corner_op(doc, shape_id, method_name, value):
    sh = shape_by_id(doc, shape_id, allow_blend=False)
    doc.BeginCommandGroup(f"CorelX-Pro: {method_name}")
    try:
        if int(sh.Type) != 3:
            sh.ConvertToCurves()
        v = float(value)
        if method_name == "Chamfer":
            sh.Chamfer(v, v, True)
        elif method_name == "Scallop":
            sh.Scallop(v, True)
        else:
            getattr(sh, method_name)(v, True)
    finally:
        doc.EndCommandGroup()
    return {"shape_id": int(sh.StaticID), "operation": method_name.lower(), "value_mm": float(value)}


def chamfer_shape(doc, a):
    return _apply_corner_op(doc, a.shape_id, "Chamfer", a.distance_mm)


def scallop_shape(doc, a):
    return _apply_corner_op(doc, a.shape_id, "Scallop", a.radius_mm)


def clear_effect(doc, a):
    sh = shape_by_id(doc, a.shape_id, allow_blend=True)
    doc.BeginCommandGroup("CorelX-Pro: clear_effect")
    try:
        if a.separate:
            sh.Separate()
            return {"shape_id": a.shape_id, "action": "separate", "ok": True}
        if a.effect == "all":
            sh.ClearEffect(0)
        else:
            sh.ClearEffect(_EFFECT_TYPES[a.effect])
    finally:
        doc.EndCommandGroup()
    return {"shape_id": a.shape_id, "action": "clear", "effect": a.effect, "ok": True}
