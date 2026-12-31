from dataclasses import dataclass
import logging
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import sleep
from types import SimpleNamespace
from uuid import uuid4

from .draw import Draw, MM, batch_cache_clear, items, same, profiles, verify_profiles
from .vectors import outer_command_group_depth
from . import batch, editing, pro_edit, pro_effects, pro_ops, pro_workflow, sheet
from .advanced import HANDLERS
from .assets import Assets, closed_cdr, declared_fonts, read_local
from .tree import inert_marker, walk
from .model import Fault, PAGE_SHAPES, READ, validate
from .storage import Storage, plain


def _windows_symbol_fonts():
    """Return installed Windows SYMBOL_CHARSET font families omitted by CorelDRAW v26.2 App.FontList."""
    if sys.platform != "win32" or os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes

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
        lf = LOGFONTW()
        lf.lfCharSet = 2  # SYMBOL_CHARSET
        gdi32.EnumFontFamiliesExW(hdc, ctypes.byref(lf), enum_proc(callback), 0, 0)
    finally:
        user32.ReleaseDC(None, hdc)
    return sorted(names)


@dataclass
class TestDocument:
    doc: object
    state: tuple
    files: Storage
    revision: int = 0
    blocked: bool = False
    attached: bool = False
    orig_unit: int | None = None


_COM_BUSY_HRS = {-2147418111, -2147417846}  # RPC_E_CALL_REJECTED, RPC_E_SERVERCALL_RETRYLATER
_COM_BUSY_DELAYS = (0.25, 0.5, 1.0, 2.0)


def _retry_com_busy(fn):
    for attempt in range(len(_COM_BUSY_DELAYS) + 1):
        try:
            return fn()
        except Exception as exc:
            hr = getattr(exc, "hresult", None)
            if hr is None and getattr(exc, "args", None) and isinstance(exc.args[0], int):
                hr = exc.args[0]
            if hr in _COM_BUSY_HRS and attempt < len(_COM_BUSY_DELAYS):
                sleep(_COM_BUSY_DELAYS[attempt])
                continue
            raise


class Service:
    def __init__(self, *, write=False, activate=False, discard=False, factory=Draw, root=None, cdr_file=None,
                 allow_legacy=False, allow_fonts=False):
        self.write, self.discard = write, discard
        self.mode = "activate" if activate else "attach"
        self.factory = factory
        self.store = Storage(root or Path(__file__).absolute().parents[1] / "test-output")
        self.adapter = None
        self.documents = {}
        self.assets = Assets(cdr_file)
        self.allow_legacy = allow_legacy and cdr_file is not None
        self.allow_fonts = allow_fonts
        self.templates = {}
        self.fonts = None
        self._com_fonts_loaded = False
        self._batch_active = False
        self._batch_guarded = set()
        self._batch_dirty = set()
        self._batch_cmd_groups = {}

    @property
    def draw(self):
        if self.adapter is None:
            self.adapter = self.factory(self.mode)
            self.adapter.snapshot_root = self.store.root
        return self.adapter

    def execute(self, op, args):
        a = validate(op, args, self.write)
        if op == "design_guide":
            return pro_ops.design_guide(a)
        if op == "compare_images":
            return pro_ops.compare_images(a, self.store.root)
        if op == "read_table_data":
            return pro_workflow.read_table_data(a)
        if op == "run_batch":
            return pro_workflow.run_batch(self, a)
        if op == "batch_merge_data":
            return pro_workflow.batch_merge_data(self.draw.app, self.store.root, a)
        if op == "convert_colors":
            return pro_edit.convert_colors(self.draw.app, a)
        if op == "list_arrowheads":
            return pro_edit.list_arrowheads(self.draw.app, a)
        if op == "open_document":
            src = Path(a.path)
            if not src.is_file():
                raise Fault("NOT_FOUND", f"CDR file not found: {src}")
            doc = self.draw.app.OpenDocument(str(src))
            return self._attach_doc(doc, convert_to_mm=a.convert_to_mm)
        if op == "attach_active_document":
            return self.attach_active(a)
        if op == "attach_open_document":
            return self.attach_open(a)
        if op == "detach_document":
            return self.detach(a.doc_id)
        if op in {"health", "list_documents"}:
            return getattr(self.draw, op)(a)
        if op in {"inspect_document", "list_shapes"}:
            return self.draw.inspect(a, shapes=op == "list_shapes")
        if op == "create_document":
            return self.create(a)
        if op == "list_assets":
            kinds = {key: ext for key, (ext, _) in self.assets.data.items()}
            kinds.update(dict.fromkeys(self.assets.open_cdr, ".cdr"))
            kinds.update(dict.fromkeys(self.templates, ".cdr"))
            return {"assets": kinds}
        if op == "list_fonts":
            matches = [f for f in self.installed_fonts() if a.query.casefold() in f.casefold()]
            return {"total": len(matches), "fonts": matches[a.offset:a.offset + a.limit]}
        if op == "open_template_copy":
            return self.open_template(a.asset)
        record = self.target(a)
        if op == "preview_inline":
            return {**pro_edit.preview_inline(self.draw.app, record.doc, record.files.root, a), "doc_id": a.doc_id, "revision": record.revision}
        if op == "diff_page":
            return {**pro_workflow.diff_page(record.doc, a.doc_id, a), "doc_id": a.doc_id, "revision": record.revision}
        if op == "save_attached_document":
            result = self.draw.save_attached(record.doc, a.destination_path, a.overwrite, a.cdr_version)
            if result.get("saved"):
                record.attached = True
            return self.finish(record, a, result)
        if op == "import_file":
            return self.finish(record, a, pro_edit.import_local_file(
                self.draw.app, record.doc, a.path, a.x_mm, a.y_mm, a.width_mm, a.height_mm, a.layer_name
            ))
        if op == "export_file":
            return self.finish(record, a, pro_edit.export_file(self.draw.app, record.doc, a))
        if op == "batch_export":
            return self.finish(record, a, pro_edit.batch_export(self.draw.app, record.doc, a))
        if op == "undo_redo":
            return self.finish(record, a, pro_edit.undo_redo(record.doc, a))
        if op == "delete_shape":
            return self.finish(record, a, pro_edit.delete_shape(record.doc, a))
        if op == "delete_layer":
            return self.finish(record, a, pro_edit.delete_layer(record.doc, a))
        if op == "delete_page":
            return self.finish(record, a, pro_edit.delete_page(record.doc, a))
        if op == "delete_guides":
            return self.finish(record, a, pro_edit.delete_guides(record.doc, a))
        if op == "set_locked":
            return self.finish(record, a, pro_edit.set_locked(record.doc, a))
        if op == "select_shapes":
            return self.finish(record, a, pro_edit.select_shapes(self.draw.app, record.doc, a))
        if op == "zoom_view":
            return self.finish(record, a, pro_edit.zoom_view(self.draw.app, record.doc, a))
        if op == "replace_text":
            return self.finish(record, a, pro_edit.replace_text(record.doc, a))
        if op == "copy_to_page":
            return self.finish(record, a, pro_edit.copy_to_page(self.draw.app, record.doc, a))
        if op == "set_outline_arrow":
            return self.finish(record, a, pro_effects.set_outline_arrow(self.draw.app, record.doc, a))
        if op == "copy_properties":
            return self.finish(record, a, pro_effects.copy_properties(record.doc, a))
        if op == "place_text_inside":
            return self.finish(record, a, pro_effects.place_text_inside(record.doc, a))
        if op == "clone_shape":
            return self.finish(record, a, pro_effects.clone_shape(record.doc, a))
        if op == "extrude_shape":
            return self.finish(record, a, pro_effects.extrude_shape(record.doc, a))
        if op == "distort_shape":
            return self.finish(record, a, pro_effects.distort_shape(record.doc, a))
        if op == "chamfer_shape":
            return self.finish(record, a, pro_effects.chamfer_shape(record.doc, a))
        if op == "scallop_shape":
            return self.finish(record, a, pro_effects.scallop_shape(record.doc, a))
        if op == "clear_effect":
            return self.finish(record, a, pro_effects.clear_effect(record.doc, a))
        if op == "generate_qrcode":
            return self.finish(record, a, pro_workflow.generate_qrcode(self.draw.app, record.doc, record.files.root, a))
        if op == "generate_barcode":
            return self.finish(record, a, pro_workflow.generate_barcode(self.draw.app, record.doc, record.files.root, a))
        if op == "impose_grid":
            return sheet.impose(self, record, a)
        if op == "create_shapes_batch":
            return batch.create(self, record, a)
        if op in HANDLERS:
            if (op in ("format_text", "create_paragraph", "format_text_range", "set_bullets")
                    and getattr(a, "font", None) is not None
                    and not self._font_available(a.font)):
                raise Fault("FONT", "Font is absent from Corel's installed font list.")
            if op == "create_paragraph" and getattr(a, "ranges", None):
                for r in a.ranges:
                    if r.font is not None and not self._font_available(r.font):
                        raise Fault("FONT", "Font is absent from Corel's installed font list.")
            ctx = SimpleNamespace(draw=self.draw, app=self.draw.app, doc=record.doc, files=record.files, assets=self.assets)
            if op in READ:
                return {**HANDLERS[op](ctx, a), "doc_id": a.doc_id, "revision": record.revision}
            record.blocked = True
            try:
                result = HANDLERS[op](ctx, a)
            except Fault as exc:
                # The geometry baseline does not fingerprint all text and layer
                # properties. An error after a new command group started must
                # never make the lease appear safely editable.
                if exc.code == "MUTATION_UNCERTAIN":
                    raise
                # A rejected precondition is recoverable only if COM confirms the original state.
                if not self._batch_active:
                    if record.attached:
                        self.draw.guard(record.doc, record.state, allow_named=True)
                    else:
                        self.draw.guard(record.doc, record.state)
                    record.blocked = False
                raise
            return self.finish(record, a, result)
        if op == "inspect_owned_shape":
            shape = editing.shape_by_id(record.doc, a.shape_id, allow_blend=True)
            return {**editing.describe(record.doc.ActivePage, shape), "doc_id": a.doc_id, "revision": record.revision}
        return self.change(record, op, a)

    def _font_available(self, name):
        target = name.casefold()
        if target in {f.casefold() for f in self.installed_fonts()}:
            return True
        if isinstance(self.draw, Draw) and not self._com_fonts_loaded:
            com_fonts = self._load_com_fonts()
            self.fonts = sorted(set(self.fonts or []) | set(com_fonts))
            return target in {f.casefold() for f in self.fonts}
        return False

    def _load_com_fonts(self):
        self._com_fonts_loaded = True
        collection = self.draw.app.FontList
        fonts = [collection.Item(i) for i in range(1, collection.Count + 1)]
        if isinstance(self.draw, Draw):
            seen = {f.casefold() for f in fonts}
            for sym in _windows_symbol_fonts():
                if sym.casefold() not in seen:
                    fonts.append(sym)
                    seen.add(sym.casefold())
        return fonts

    def installed_fonts(self):
        if self.fonts is None:
            use_fast = (
                isinstance(self.draw, Draw)
                and os.environ.get("CORELX_FONT_SOURCE", "fast").strip().lower() != "com"
            )
            if use_fast:
                fast = pro_ops.windows_fonts()
                if fast:
                    self.fonts = fast
                    return self.fonts
            self.fonts = self._load_com_fonts()
        return self.fonts

    def _attach_doc(self, doc, convert_to_mm=True):
        if len(self.documents) >= 12:
            raise Fault("LIMIT", "Document session limit reached for this process.")
        # Reuse existing handle if already attached
        for key, existing in self.documents.items():
            if same(existing.doc, doc):
                page = doc.ActivePage
                return {
                    "doc_id": key,
                    "revision": existing.revision,
                    "name": doc.Name,
                    "path": str(doc.FullFileName or ""),
                    "attached": existing.attached,
                    "reused": True,
                    "pages": doc.Pages.Count,
                    "width_mm": float(page.SizeWidth),
                    "height_mm": float(page.SizeHeight),
                    "output_dir": str(existing.files.root),
                }
        doc.Activate()
        orig_unit = None
        if int(doc.Unit) != MM:
            if not convert_to_mm:
                raise Fault("CONTEXT", "Attached document unit must be mm (or pass convert_to_mm=true).")
            orig_unit = int(doc.Unit)
            doc.Unit = MM
        directory = self.store.directory()
        try:
            state = self.draw.baseline(doc, allow_named=True)
        except Exception:
            if orig_unit is not None:
                try:
                    doc.Unit = orig_unit
                except Exception:
                    pass
            raise
        key = uuid4().hex
        self.documents[key] = TestDocument(
            doc, state, Storage(directory), revision=0, blocked=False, attached=True, orig_unit=orig_unit
        )
        page = doc.ActivePage
        return {
            "doc_id": key,
            "revision": 0,
            "name": doc.Name,
            "path": str(doc.FullFileName or ""),
            "attached": True,
            "reused": False,
            "pages": doc.Pages.Count,
            "width_mm": float(page.SizeWidth),
            "height_mm": float(page.SizeHeight),
            "output_dir": str(directory),
        }

    def attach_active(self, a):
        docs = self.draw.app.Documents
        if not docs.Count:
            raise Fault("NOT_FOUND", "No open documents in CorelDRAW.")
        return self._attach_doc(self.draw.app.ActiveDocument, convert_to_mm=a.convert_to_mm)

    def attach_open(self, a):
        docs = self.draw.app.Documents
        if not docs.Count:
            raise Fault("NOT_FOUND", "No open documents in CorelDRAW.")
        if a.document_index is not None:
            if a.document_index > docs.Count:
                raise Fault("NOT_FOUND", f"Document index {a.document_index} is out of range (1..{docs.Count}).")
            return self._attach_doc(docs.Item(a.document_index), convert_to_mm=a.convert_to_mm)
        needle = a.name_or_path.casefold()
        for i in range(1, docs.Count + 1):
            d = docs.Item(i)
            full = str(d.FullFileName or "")
            if str(d.Name).casefold() == needle or (full and full.casefold() == needle):
                return self._attach_doc(d, convert_to_mm=a.convert_to_mm)
        raise Fault("NOT_FOUND", f"No open document matched '{a.name_or_path}'.")

    def detach(self, doc_id):
        rec = self.documents.pop(doc_id, None)
        if rec is None:
            raise Fault("NOT_FOUND", "Unknown document handle in this session.")
        name = ""
        try:
            name = str(rec.doc.Name)
            if rec.orig_unit is not None:
                rec.doc.Unit = rec.orig_unit
        except Exception:
            pass
        return {"detached": True, "doc_id": doc_id, "name": name}

    def create(self, a):
        if len(self.documents) >= 12:
            raise Fault("LIMIT", "Test document limit reached for this session.")
        draw = self.draw
        directory = self.store.directory()
        doc = draw.create(a.width_mm, a.height_mm)
        return self.register(doc, directory)

    def register(self, doc, directory):
        key = uuid4().hex
        self.documents[key] = TestDocument(doc, self.draw.baseline(doc), Storage(directory))
        return {"doc_id": key, "revision": 0, "name": doc.Name, "output_dir": str(directory)}

    def open_template(self, key):
        if len(self.documents) >= 12:
            raise Fault("LIMIT", "Test document limit reached.")
        if key in self.assets.open_cdr:
            return self.open_operator_cdr(self.assets.open_cdr[key])
        if key not in self.templates:
            raise Fault("ASSET", "Expected an approved CDR template ID.")
        path, digest = self.templates[key]
        data = read_local(path, 128_000_000)
        if sha256(data).hexdigest() != digest:
            raise Fault("ASSET", "Published template has changed.")
        directory = self.store.directory()
        with TemporaryDirectory(dir=directory) as tmp:
            private = Path(tmp) / "template.cdr"
            private.write_bytes(data)
            return self.open_private_copy(private, directory)

    def open_operator_cdr(self, path):
        plain(path)
        if not path.is_file():
            raise Fault("ASSET", "Approved CDR file is missing.")
        matches = []
        for doc in self.draw.app.Documents:
            opened = Path(doc.FullFileName)
            if opened.is_absolute() and opened.drive.casefold() == path.drive.casefold():
                # Corel may return the Windows 8.3 spelling for an open file.
                if opened.exists() and opened.samefile(path):
                    matches.append(doc)
        if len(matches) > 1 or (matches and matches[0].Dirty):
            raise Fault("TEMPLATE", "Close extra views or save the approved CDR yourself before copying it.")
        directory = self.store.directory()
        with TemporaryDirectory(dir=directory) as tmp:
            private = Path(tmp) / "template.cdr"
            missing = []
            if matches:
                self.check_template(matches[0])
                self.draw.save_clone(matches[0], private)
            else:
                data = closed_cdr(path, allow_legacy=self.allow_legacy and path == self.assets.open_cdr.get("local-cdr"))
                fonts = declared_fonts(data)
                if fonts:
                    installed = {name.casefold() for name in self.installed_fonts()}
                    missing = sorted(f for f in fonts if f.casefold() not in installed)
                    if missing and not self.allow_fonts:
                        raise Fault("TEMPLATE_FONTS", "Unavailable declared fonts: " + ", ".join(missing[:8])
                                    + ". Install them or explicitly allow temporary substitution.")
                private.write_bytes(data)
            expected = profiles(matches[0]) if matches else None
            app = self.draw.app
            if not missing:
                return self.open_private_copy(private, directory, check=True, expected_profiles=expected)
            prior = app.PanoseMatching
            try:
                app.PanoseMatching = 1  # cdrPanoseTemporary on CorelDRAW v26
                result = self.open_private_copy(private, directory, check=True, expected_profiles=expected)
                return {**result, "missing_fonts": missing, "font_substitution": "temporary"}
            finally:
                app.PanoseMatching = prior

    @staticmethod
    def check_template(doc):
        if not 1 <= doc.Pages.Count <= 12:
            raise Fault("LIMIT", "Approved CDR exceeds the 12-page template limit.")
        for page in [doc.MasterPage, *items(doc.Pages)]:
            if page.Layers.Count > 32:
                raise Fault("LIMIT", "Approved CDR exceeds 32 layers on a page.")
            for shape, sid, kind, *_ in walk(page.Shapes):
                if kind == 9 and not shape.Layer.Master and shape.Layer.IsSpecialLayer and not shape.Layer.Printable:
                    continue
                if kind == 5 and shape.Bitmap.ExternallyLinked:
                    raise Fault("TEMPLATE_LINK", f"Page {page.Index}, shape {sid}. Embed the linked bitmap before copying.")
                if kind == 0 and inert_marker(shape, doc.Application.ConvertUnits(1, doc.Unit, MM)):
                    continue
                if kind not in {1, 2, 3, 4, 5, 6, 7, 13, 14, 16, 19}:
                    raise Fault("TEMPLATE_TYPE", f"Page {page.Index}, shape {sid}, unsupported type {kind}. Inspect this object in CorelDRAW.")

    def staged_document(self, path):
        app = self.draw.app
        existing = list(app.Documents)
        copy = app.OpenDocumentAsCopy(str(path), app.CreateStructOpenOptions())
        if copy.FullFileName or any(same(copy, doc) for doc in existing) or not same(copy, app.ActiveDocument):
            raise Fault("CONTEXT", "Expected an active independent unsaved document.")
        return copy

    def open_private_copy(self, path, directory, *, check=False, expected_profiles=None):
        copy = self.staged_document(path)
        try:
            if expected_profiles is not None:
                verify_profiles(copy, expected_profiles)
            if check:
                self.check_template(copy)
            copy.Unit = MM
            return self.register(copy, directory)
        except Exception:
            copy.Dirty = False
            copy.Close()
            raise

    def target(self, a):
        record = self.documents.get(a.doc_id)
        if not record:
            raise Fault("NOT_OWNED", "Unknown test document in this process.")
        if record.blocked or record.revision != a.revision:
            raise Fault("STALE", "Revision stale or document requires inspection.")
        if self._batch_active and a.doc_id in self._batch_guarded:
            return record
        if len(self.documents) > 1 and self.owned_active_other(record.doc):
            if record.attached:
                _retry_com_busy(lambda: self.draw.guard(record.doc, record.state, active=False, allow_named=True))
            else:
                _retry_com_busy(lambda: self.draw.guard(record.doc, record.state, active=False))
            record.doc.Activate()
        if record.attached:
            _retry_com_busy(lambda: self.draw.guard(record.doc, record.state, allow_named=True))
        else:
            _retry_com_busy(lambda: self.draw.guard(record.doc, record.state))
        if self._batch_active:
            self._batch_guarded.add(a.doc_id)
            self._begin_batch_group(a.doc_id, record.doc)
        return record

    def _begin_batch_group(self, doc_id, doc):
        if doc_id in self._batch_cmd_groups:
            return
        try:
            doc.BeginCommandGroup("CorelX batch")
            self._batch_cmd_groups[doc_id] = doc
            outer_command_group_depth(+1)
        except Exception:
            pass

    def flush_batch(self, *, refresh_ui=True):
        groups = list(self._batch_cmd_groups.values())
        self._batch_cmd_groups.clear()
        for doc in groups:
            try:
                doc.EndCommandGroup()
            except Exception:
                pass
            finally:
                outer_command_group_depth(-1)
        batch_cache_clear()
        if refresh_ui and self.adapter is not None:
            app = getattr(self.adapter, "app", None)
            if app is not None:
                try:
                    _retry_com_busy(app.Refresh)
                except Exception:
                    pass
        dirty = list(self._batch_dirty)
        self._batch_dirty.clear()
        self._batch_guarded.clear()
        for doc_id in dirty:
            rec = self.documents.get(doc_id)
            if rec is None or rec.blocked:
                continue
            if rec.attached:
                rec.state = _retry_com_busy(lambda r=rec: self.draw.baseline(r.doc, allow_named=True))
            else:
                rec.state = _retry_com_busy(lambda r=rec: self.draw.baseline(r.doc))

    def owned_active_other(self, doc):
        app = getattr(self.draw, "app", None)
        if app is None or not getattr(getattr(app, "Documents", None), "Count", 0):
            return False
        active = app.ActiveDocument
        if same(active, doc):
            return False
        return any(other.doc is not doc and same(active, other.doc) for other in self.documents.values())

    def change(self, rec, op, a):
        suffix = {"export_preview": ".png", "export_pdf": ".pdf", "save_as": ".cdr"}.get(op)
        if suffix:
            rec.files.destination(a.stem, suffix)
        if op in {"create_rectangle", "create_text", "create_ellipse", "create_path", "duplicate_shape"}:
            if rec.doc.ActivePage.Shapes.Count >= PAGE_SHAPES:
                raise Fault("LIMIT", "Test shape limit reached.")
        if op in editing.EDITS:
            shape = editing.preflight(rec.doc, op, a)
        # If any COM action fails halfway, the next request must not continue from an assumed state.
        rec.blocked = True
        if op in {"create_rectangle", "create_text"}:
            fn = self.draw.rectangle if op == "create_rectangle" else self.draw.text
            result = fn(rec.doc, a)
        elif op in editing.EDITS:
            result = editing.apply(self.draw, rec.doc, op, a, shape)
        elif suffix:
            result = self.draw.output(rec.doc, rec.files, op, a, state=rec.state)
            if op == "save_as":
                key = "t-" + uuid4().hex
                self.templates[key] = (Path(result["path"]), result["sha256"])
                result["template_asset"] = key
                if isinstance(rec.state[-1], tuple):
                    # Draw.output verified both the reopened copy and the
                    # original full-tree baseline before atomic publication.
                    # Retain that baseline; no extra COM traversal or rebase.
                    rec.revision += 1
                    rec.blocked = False
                    return {**result, "doc_id": a.doc_id, "revision": rec.revision}
        else:
            raise Fault("UNKNOWN_OPERATION", "Unknown operation.")
        return self.finish(rec, a, result)

    def finish(self, rec, a, result):
        if self._batch_active:
            self._batch_dirty.add(a.doc_id)
            rec.revision += 1
            rec.blocked = False
            return {**result, "doc_id": a.doc_id, "revision": rec.revision}
        if rec.attached:
            rec.state = _retry_com_busy(lambda: self.draw.baseline(rec.doc, allow_named=True))
        else:
            rec.state = _retry_com_busy(lambda: self.draw.baseline(rec.doc))
        rec.revision += 1
        rec.blocked = False
        return {**result, "doc_id": a.doc_id, "revision": rec.revision}

    def close(self):
        for rec in reversed(list(self.documents.values())):
            try:
                if rec.attached:
                    # NEVER close user-owned attached documents on shutdown.
                    if rec.orig_unit is not None:
                        rec.doc.Unit = rec.orig_unit
                    continue
                self.draw.guard(rec.doc, rec.state, active=False)
                if self.discard and not rec.blocked:
                    rec.doc.Close()
                elif not rec.doc.FullFileName:
                    rec.doc.Dirty = True
            except Exception:
                logging.info("test document released without closing")
        self.documents.clear()
        self.adapter = None
