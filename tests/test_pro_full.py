"""Offline unit tests for CorelX-Pro full feature expansion (160 ops: 25 read / 135 write)."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock

import openpyxl
from starlette.testclient import TestClient

from corelx.catalog import catalog
from corelx.mcp_http import create_app
from corelx.model import Fault, MODELS, READ, validate
from corelx.pro_edit import EXPORT_FILTERS, _parse_page_spec
from corelx.pro_workflow import read_table_data, resolve_batch_refs, run_batch
from corelx.service import Service


class ProFullTests(unittest.TestCase):
    def test_catalog_160_counts_and_descriptions(self):
        cat = catalog()
        self.assertEqual(len(cat), 160)
        self.assertEqual(len(MODELS), 160)
        self.assertEqual(len(READ), 25)
        self.assertEqual(len(MODELS) - len(READ), 135)
        for item in cat:
            self.assertTrue(item["description"], f"Empty description for {item['name']}")

    def test_export_filters_and_page_spec_parser(self):
        for ext in ("cdr", "ai", "dxf", "dwg", "eps", "pdf", "png", "jpg", "tif", "bmp", "svg", "webp", "psd", "plt"):
            self.assertIn(ext, EXPORT_FILTERS)
        self.assertEqual(_parse_page_spec("all", 5), [1, 2, 3, 4, 5])
        self.assertEqual(_parse_page_spec("1,3-5", 5), [1, 3, 4, 5])
        with self.assertRaises(Fault):
            _parse_page_spec("0-2", 5)
        with self.assertRaises(Fault):
            _parse_page_spec("4-2", 5)

    def test_read_table_data_csv_and_xlsx_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            csv_p = root / "sample.csv"
            csv_p.write_text("id,name,room\n1,张三,101\n2,李四,102\n", encoding="utf-8")
            s = Service(write=False, root=root)
            r_csv = s.execute("read_table_data", {"path": str(csv_p)})
            self.assertEqual(r_csv["headers"], ["id", "name", "room"])
            self.assertEqual(r_csv["total_rows"], 2)
            self.assertEqual(r_csv["rows"][1]["name"], "李四")
            self.assertIsNone(s.adapter)  # strictly offline

            xlsx_p = root / "sample.xlsx"
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.append(["id", "title"])
            ws.append(["A1", "茶园基地"])
            ws.append(["A2", "加工厂"])
            wb.save(xlsx_p)
            r_xl = s.execute("read_table_data", {"path": str(xlsx_p)})
            self.assertEqual(r_xl["total_rows"], 2)
            self.assertEqual(r_xl["rows"][0]["title"], "茶园基地")

    def test_run_batch_reference_chaining_and_nested_block(self):
        prev = [{"doc_id": "a" * 32, "revision": 0, "shape_id": 42}]
        self.assertEqual(resolve_batch_refs({"id": "$0.shape_id", "x": "$prev.revision", "list": ["$0.doc_id"]}, prev),
                         {"id": 42, "x": 0, "list": ["a" * 32]})
        with self.assertRaises(Fault):
            resolve_batch_refs("$9.shape_id", prev)

        svc = MagicMock()
        did = "b" * 32
        svc.execute.side_effect = [
            {"doc_id": did, "revision": 0, "shape_id": 10},
            {"doc_id": did, "revision": 1, "shape_id": 11},
        ]
        a = validate("run_batch", {
            "steps": [
                {"op": "create_document", "args": {"width_mm": 100, "height_mm": 50}},
                {"op": "create_rectangle", "args": {"doc_id": "$0.doc_id", "x_mm": 5, "y_mm": 5, "width_mm": 20, "height_mm": 10}},
            ]
        }, True)
        res = run_batch(svc, a)
        self.assertEqual(res["completed"], 2)
        self.assertEqual(res["revisions"][did], 1)
        # Nested run_batch forbidden
        bad = validate("run_batch", {"steps": [{"op": "run_batch", "args": {"steps": []}}]}, True)
        with self.assertRaises(Fault):
            run_batch(svc, bad)

    def test_mcp_http_health_and_bearer_auth(self):
        fake_worker = MagicMock()
        fake_worker.call.return_value = {"ok": True, "data": {"topic": "overview"}}
        app = create_app(fake_worker, token="secret-test-token-123456")
        with TestClient(app) as client:
            h = client.get("/health")
            self.assertEqual(h.status_code, 200)
            self.assertEqual(h.json()["tools"], 160)
            unauth = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
            self.assertEqual(unauth.status_code, 401)

    def test_run_batch_transaction_dedups_guard_and_baseline_and_restores_opt(self):
        from corelx.service import TestDocument
        from corelx.storage import Storage

        with tempfile.TemporaryDirectory() as tmp:
            svc = Service(write=True, root=tmp)
            app = MagicMock()
            app.Optimization = False
            app.Documents.Count = 1
            fake_doc = MagicMock()
            fake_doc.Name = "batch.cdr"
            fake_doc.ActivePage.Shapes.Count = 0
            app.ActiveDocument = fake_doc
            draw = MagicMock()
            draw.app = app
            draw.baseline.return_value = ("state",)
            draw.rectangle.side_effect = [
                {"shape_id": 1, "bounds_mm": [1, 1, 10, 10]},
                {"shape_id": 2, "bounds_mm": [2, 2, 10, 10]},
                {"shape_id": 3, "bounds_mm": [3, 3, 10, 10]},
            ]
            svc.adapter = draw
            did = "c" * 32
            svc.documents[did] = TestDocument(fake_doc, ("init",), Storage(tmp), revision=0, attached=True)

            # Confirm >100 steps validate cleanly (max_length=500)
            big = validate("run_batch", {
                "steps": [{"op": "health", "args": {}} for _ in range(150)]
            }, True)
            self.assertEqual(len(big.steps), 150)

            a = validate("run_batch", {
                "steps": [
                    {"op": "create_rectangle", "args": {"doc_id": did, "revision": 0, "x_mm": 1, "y_mm": 1, "width_mm": 10, "height_mm": 10}},
                    {"op": "create_rectangle", "args": {"doc_id": did, "x_mm": 2, "y_mm": 2, "width_mm": 10, "height_mm": 10}},
                    {"op": "create_rectangle", "args": {"doc_id": did, "x_mm": 3, "y_mm": 3, "width_mm": 10, "height_mm": 10}},
                ]
            }, True)
            res = run_batch(svc, a)
            self.assertEqual(res["completed"], 3)
            self.assertEqual(res["revisions"][did], 3)
            # Timing payload included
            self.assertIn("timing", res)
            self.assertIn("total_ms", res["timing"])
            self.assertIn("flush_ms", res["timing"])
            self.assertEqual(res["timing"]["by_op_ms"]["create_rectangle"]["count"], 3)
            self.assertEqual(len(res["timing"]["slowest"]), 3)
            # Only 1 guard at start, 1 baseline at end, Optimization restored to False
            self.assertEqual(draw.guard.call_count, 1)
            self.assertEqual(draw.baseline.call_count, 1)
            self.assertFalse(app.Optimization)
            fake_doc.BeginCommandGroup.assert_called_once()
            fake_doc.EndCommandGroup.assert_called_once()

            # Error mid-batch must still restore Optimization and flush EndCommandGroup
            fake_doc.reset_mock()
            draw.rectangle.side_effect = RuntimeError("boom")
            bad = validate("run_batch", {
                "steps": [
                    {"op": "create_rectangle", "args": {"doc_id": did, "revision": 3, "x_mm": 1, "y_mm": 1, "width_mm": 10, "height_mm": 10}},
                ]
            }, True)
            with self.assertRaises(Fault):
                run_batch(svc, bad)
            self.assertFalse(app.Optimization)
            self.assertFalse(svc._batch_active)
            fake_doc.EndCommandGroup.assert_called_once()

    def test_worker_queued_timeout_does_not_stop_worker(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor
        from corelx.worker import Worker

        started = threading.Event()
        release = threading.Event()

        class FakeSvc:
            def execute(self, op, args):
                if op == "run_batch":
                    started.set()
                    release.wait(1.0)
                    return {"completed": 1}
                return {"ok": True}

            def close(self):
                pass

        w = Worker(make_service=FakeSvc, timeout=0.15)
        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                f_long = pool.submit(w.call, "run_batch", {"steps": [{"op": "health", "args": {}}]})
                started.wait(1.0)
                f_queued = pool.submit(w.call, "health", {})
                r_queued = f_queued.result(timeout=2.0)
                release.set()
                r_long = f_long.result(timeout=2.0)
            self.assertEqual(r_queued["error"]["code"], "TIMEOUT")
            self.assertIn("Queued", r_queued["error"]["message"])
            self.assertTrue(r_long["ok"])
            self.assertFalse(w.stopped)
            self.assertTrue(w.call("health", {})["ok"])
        finally:
            release.set()
            w.close()

    def test_batch_shape_cache_hit_and_invalidation(self):
        from corelx.draw import batch_cache_clear, batch_cache_set, find_top_level

        page = MagicMock()
        page.Index = 1
        shp = MagicMock()
        shp.StaticID = 77
        page.Shapes.FindShape.return_value = shp

        batch_cache_set(True)
        try:
            first = find_top_level(page, 77)
            second = find_top_level(page, 77)
            self.assertIs(first, shp)
            self.assertIs(second, shp)
            # Second lookup hits O(1) cache without touching COM FindShape again
            self.assertEqual(page.Shapes.FindShape.call_count, 1)

            batch_cache_clear()
            third = find_top_level(page, 77)
            self.assertIs(third, shp)
            self.assertEqual(page.Shapes.FindShape.call_count, 2)
        finally:
            batch_cache_set(False)

        fourth = find_top_level(page, 77)
        self.assertIs(fourth, shp)
        self.assertEqual(page.Shapes.FindShape.call_count, 3)

    def test_nested_command_group_skipped_inside_outer_group(self):
        from corelx.vectors import _command_group, outer_command_group_depth

        doc = MagicMock()
        outer_command_group_depth(+1)
        try:
            with _command_group(doc, "inner"):
                pass
            doc.BeginCommandGroup.assert_not_called()
            doc.EndCommandGroup.assert_not_called()
        finally:
            outer_command_group_depth(-1)

        with _command_group(doc, "outer"):
            pass
        doc.BeginCommandGroup.assert_called_once()
        doc.EndCommandGroup.assert_called_once()

    def test_set_rectangle_corners_self_heals_stale_optimization_readback(self):
        from types import SimpleNamespace
        from corelx.layout import set_rectangle_corners

        app = MagicMock()
        app.Optimization = True
        doc = MagicMock()
        app.ActiveDocument = doc
        page = doc.ActivePage
        page.Index = 1
        page.LeftX = 0.0
        page.TopY = 100.0
        page.SizeWidth = 210.0
        page.SizeHeight = 280.0

        rect_obj = MagicMock()
        rect_obj.MaxRadius = 10.0
        rect_obj.CornerType = 0
        # First read under Optimization=True returns stale 6.0; after Refresh() returns 7.0
        refreshed = {"done": False}

        def do_refresh():
            refreshed["done"] = True

        app.Refresh.side_effect = do_refresh

        class FakeRect:
            @property
            def MaxRadius(self):
                return 10.0

            @property
            def CornerType(self):
                return self._ct

            @CornerType.setter
            def CornerType(self, v):
                self._ct = v

            @property
            def RadiusUpperLeft(self):
                return 7.0 if refreshed["done"] else 6.0

            @RadiusUpperLeft.setter
            def RadiusUpperLeft(self, v):
                pass

            @property
            def RadiusUpperRight(self):
                return 7.0 if refreshed["done"] else 6.0

            @RadiusUpperRight.setter
            def RadiusUpperRight(self, v):
                pass

            @property
            def RadiusLowerRight(self):
                return 7.0 if refreshed["done"] else 6.0

            @RadiusLowerRight.setter
            def RadiusLowerRight(self, v):
                pass

            @property
            def RadiusLowerLeft(self):
                return 7.0 if refreshed["done"] else 6.0

            @RadiusLowerLeft.setter
            def RadiusLowerLeft(self, v):
                pass

        shp = MagicMock()
        shp.StaticID = 5
        shp.Type = 1
        shp.Locked = False
        shp.Layer.Master = False
        shp.Layer.IsSpecialLayer = False
        shp.Layer.Visible = True
        shp.Layer.Editable = True
        shp.Layer.Name = "L1"
        shp.Rectangle = FakeRect()
        page.Shapes.FindShape.return_value = shp
        doc.SelectionRange.Count = 1
        doc.SelectionRange.Item.return_value = shp
        doc._oleobj_ = app.ActiveDocument._oleobj_

        ctx = SimpleNamespace(app=app, doc=doc)
        a = SimpleNamespace(shape_id=5, style="round", radius_mm=7.0)
        res = set_rectangle_corners(ctx, a)
        self.assertEqual(res["radii_mm"], [7.0, 7.0, 7.0, 7.0])
        self.assertTrue(refreshed["done"])
        self.assertTrue(app.Optimization)  # restored cleanly

    def test_v3_batch_extended_styles_validation(self):
        b = validate("create_shapes_batch", {
            "doc_id": "a" * 32,
            "revision": 0,
            "shapes": [
                {
                    "type": "rect",
                    "name": "Hero_Pill",
                    "x_mm": 10, "y_mm": 10, "width_mm": 60, "height_mm": 12, "radius_mm": 6,
                    "fill": {"color": {"r": 20, "g": 106, "b": 22}},
                    "gradient": {
                        "kind": "linear", "angle_deg": 90,
                        "start": {"r": 20, "g": 106, "b": 22},
                        "end": {"r": 66, "g": 162, "b": 46},
                        "stops": [{"position": 55, "color": {"r": 42, "g": 138, "b": 34}}],
                    },
                    "transparency": 10,
                    "shadow": {
                        "offset_x_mm": 0, "offset_y_mm": 1.2, "opacity": 24, "feather": 10,
                        "color": {"r": 12, "g": 60, "b": 16},
                    },
                },
                {
                    "type": "path",
                    "name": "Tab1",
                    "start": {"x_mm": 5, "y_mm": 5},
                    "segments": [{"end": {"x_mm": 40, "y_mm": 5}}, {"end": {"x_mm": 40, "y_mm": 15}}],
                    "closed": True,
                    "gradient": {
                        "start": {"r": 18, "g": 96, "b": 18},
                        "end": {"r": 45, "g": 138, "b": 37},
                    },
                },
            ],
        }, True)
        self.assertEqual(len(b.shapes), 2)
        self.assertEqual(b.shapes[0].gradient.stops[0].position, 55)
        self.assertEqual(b.shapes[0].transparency, 10)
        self.assertEqual(b.shapes[0].shadow.opacity, 24)

    def test_v3_create_paragraph_composite_schema(self):
        p = validate("create_paragraph", {
            "doc_id": "a" * 32, "revision": 0,
            "x_mm": 8, "y_mm": 60, "width_mm": 88, "height_mm": 30,
            "text": "担保费率年0.5%很划算",
            "font": "思源黑体 CN Medium", "size_pt": 10, "bold": False, "italic": False, "alignment": "justify",
            "fill": {"r": 26, "g": 36, "b": 28},
            "vertical_alignment": "center",
            "line_spacing": 138, "line_spacing_type": "percent_point_size",
            "first_line_indent_mm": 7.0,
            "char_spacing": 0,
            "ranges": [{"start": 4, "end": 9, "font": "思源黑体 CN Heavy", "size_pt": 12.2, "fill": {"r": 14, "g": 107, "b": 21}}],
        }, True)
        self.assertEqual(p.vertical_alignment, "center")
        self.assertEqual(p.ranges[0].start, 4)
        self.assertEqual(p.ranges[0].end, 9)

    def test_v3_run_batch_skips_revision_for_detach_document(self):
        seen_args = []
        did = "d" * 32

        class FakeSvc:
            def execute(self, op, args):
                seen_args.append((op, dict(args)))
                if op == "create_document":
                    return {"doc_id": did, "revision": 0}
                return {"detached": True}

        a = validate("run_batch", {
            "steps": [
                {"op": "create_document", "args": {"width_mm": 100, "height_mm": 100}},
                {"op": "detach_document", "args": {"doc_id": "$0.doc_id"}},
            ]
        }, True)
        res = run_batch(FakeSvc(), a)
        self.assertEqual(res["completed"], 2)
        self.assertNotIn("revision", seen_args[1][1])

    def test_v3_set_drop_shadow_fast_path_in_outer_batch(self):
        from types import SimpleNamespace
        from corelx.model import RGBColor
        from corelx.shaping import set_drop_shadow
        from corelx.vectors import outer_command_group_depth

        page = MagicMock()
        page.LeftX = 0.0
        page.TopY = 280.0
        page.SizeWidth = 210.0
        page.SizeHeight = 280.0
        page.Shapes.Count = 5
        shp = MagicMock()
        shp.StaticID = 9
        shp.Type = 1
        shp.Name = "Tab"
        shp.Locked = False
        shp.PowerClip = None
        shp.Effects.Count = 0
        shp.Layer.Master = False
        shp.Layer.IsSpecialLayer = False
        shp.Layer.Visible = True
        shp.Layer.Editable = True
        shp.Layer.Name = "L1"
        shp.LeftX = 10.0
        shp.TopY = 270.0
        shp.SizeWidth = 50.0
        shp.SizeHeight = 10.0
        page.Shapes.FindShape.return_value = shp
        doc = MagicMock()
        doc.ActivePage = page
        app = MagicMock()
        ctx = SimpleNamespace(app=app, doc=doc)
        a = SimpleNamespace(
            shape_id=9, offset_x_mm=0.35, offset_y_mm=0.85,
            opacity=22, feather=8, color=RGBColor(r=14, g=58, b=16),
        )
        outer_command_group_depth(+1)
        try:
            out = set_drop_shadow(ctx, a)
        finally:
            outer_command_group_depth(-1)
        shp.CreateDropShadow.assert_called_once()
        # Did not trigger full-page walk() or ShadowGroup bounding-box readback inside batch
        doc.BeginCommandGroup.assert_not_called()
        self.assertEqual(out["opacity"], 22)
        self.assertNotIn("shadow_bounds_mm", out)

    def test_v3_batch_shadow_groups_counted_in_verify_and_preflight(self):
        import tempfile
        from types import SimpleNamespace
        from corelx import batch
        from corelx.model import Fault, validate

        payload = validate("create_shapes_batch", {
            "doc_id": "a" * 32,
            "revision": 0,
            "return_ids": False,
            "shapes": [
                {
                    "type": "rect",
                    "name": "PlainBox",
                    "x_mm": 10, "y_mm": 10, "width_mm": 20, "height_mm": 10,
                    "fill": {"color": {"r": 255, "g": 255, "b": 255}},
                },
                {
                    "type": "rect",
                    "name": "ShadowBox",
                    "x_mm": 40, "y_mm": 10, "width_mm": 20, "height_mm": 10,
                    "fill": {"color": {"r": 20, "g": 106, "b": 22}},
                    "shadow": {
                        "offset_x_mm": 0, "offset_y_mm": 1.0,
                        "opacity": 20, "feather": 8,
                        "color": {"r": 12, "g": 60, "b": 16},
                    },
                },
            ],
        }, True)

        # Preflight counts extra top-level shadow groups toward PAGE_SHAPES limit
        with self.assertRaises(Fault) as ctx:
            batch.preflight(payload.shapes, 210, 280, 4998)
        self.assertEqual(ctx.exception.code, "LIMIT")

        class FakeShape:
            def __init__(self, name, sid, layer, typ=1):
                self.Name = name
                self.StaticID = sid
                self.Layer = layer
                self.Type = typ
                self.LeftX = 0.0
                self.TopY = 280.0
                self.shadow_created = False

            def Delete(self):
                self.Layer._shapes.remove(self)

            def CreateDropShadow(self, *args):
                self.shadow_created = True
                # Real CorelDRAW 2018 inserts a top-level shadow group (type=16)
                self.Layer._shapes.append(FakeShape("", 900 + self.StaticID, self.Layer, typ=16))

        class FakeShapes:
            def __init__(self, items):
                self._items = items

            @property
            def Count(self):
                return len(self._items)

            @property
            def First(self):
                return self._items[0]

            @property
            def Last(self):
                return self._items[-1]

            def Item(self, idx):
                return self._items[idx - 1]

        class FakeGroup:
            def __init__(self, layer, members):
                self.Type = 7
                self._layer = layer
                self._members = members
                self.Shapes = FakeShapes(members)

            def Move(self, dx, dy):
                pass

            def UngroupEx(self):
                self._layer._shapes.remove(self)
                self._layer._shapes.extend(self._members)
                return FakeShapes(list(self._members))

        class FakeLayer:
            def __init__(self):
                self.Name = "02_Cards"
                self._shapes = []

            @property
            def Shapes(self):
                return FakeShapes(self._shapes)

            def Import(self, path, flt, opts):
                import xml.etree.ElementTree as ET
                root = ET.parse(path).getroot()
                # Corel orders group children in reverse SVG order; anchor sits at Last
                children = []
                for idx, el in enumerate(reversed(list(root)), 1):
                    children.append(FakeShape(el.attrib.get("id", ""), idx, self))
                self._shapes.insert(0, FakeGroup(self, children))

        app = MagicMock()
        app.VersionMajor = 20
        app.CreateStructImportOptions.return_value = object()
        page = SimpleNamespace(Index=1, SizeWidth=210.0, SizeHeight=280.0, LeftX=0.0, TopY=280.0)
        doc = SimpleNamespace(ActivePage=page)
        draw = SimpleNamespace(app=app)
        layer = FakeLayer()

        with tempfile.TemporaryDirectory() as tmp:
            from pathlib import Path
            res = batch.import_shapes(draw, doc, payload.shapes, Path(tmp), False, layer)

        self.assertEqual(res["created_count"], 2)
        self.assertEqual(res["error_count"], 0)
        # 2 shapes + 1 top-level shadow group remain after anchor deletion
        self.assertEqual(layer.Shapes.Count, 3)

    def test_v3_batch_create_surfaces_failure_reason(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from corelx import batch
        from corelx.model import Fault, validate

        app = Mock()
        app.Optimization = False
        doc = Mock()
        app.ActiveDocument = doc
        page = doc.ActivePage
        page.Shapes.Count = 0
        page.SizeWidth = 210.0
        page.SizeHeight = 280.0
        draw = Mock(app=app)
        service = SimpleNamespace(draw=draw, assets=Mock(), finish=Mock(), _batch_active=True)
        record = SimpleNamespace(doc=doc, blocked=False, state=("baseline",), files=SimpleNamespace(root="test-output"))
        a = validate("create_shapes_batch", {
            "doc_id": "a" * 32,
            "revision": 0,
            "shapes": [{"type": "rect", "x_mm": 1, "y_mm": 1, "width_mm": 10, "height_mm": 10}],
        }, True)

        with patch("corelx.batch.import_shapes", side_effect=Fault("VERIFY", "Corel created 3 top-level shapes (expected 2).")):
            with self.assertRaises(Fault) as ctx:
                batch.create(service, record, a)
        self.assertEqual(ctx.exception.code, "BATCH_UNKNOWN")
        self.assertIn("VERIFY", str(ctx.exception))
        self.assertIn("Corel created 3 top-level shapes", str(ctx.exception))
        self.assertTrue(record.blocked)

        record.blocked = False
        with patch("corelx.batch.import_shapes", side_effect=RuntimeError("COM boom")):
            with self.assertRaises(Fault) as ctx2:
                batch.create(service, record, a)
        self.assertEqual(ctx2.exception.code, "BATCH_UNKNOWN")
        self.assertIn("RuntimeError: COM boom", str(ctx2.exception))

    def test_v4_run_batch_steps_file_and_no_redundant_tail_flush(self):
        import json
        from pathlib import Path
        from corelx.service import TestDocument
        from corelx.storage import Storage

        # Mutual exclusivity validation
        with self.assertRaises(Fault):
            validate("run_batch", {}, True)
        with self.assertRaises(Fault):
            validate("run_batch", {
                "steps": [{"op": "health", "args": {}}],
                "steps_file": "C:\\tmp\\a.json",
            }, True)

        with tempfile.TemporaryDirectory() as tmp:
            did = "e" * 32
            flush_calls = []

            class FakeSvc:
                def __init__(self):
                    self._batch_active = False
                    self._batch_dirty = set()
                    self._batch_cmd_groups = {}
                    self.documents = {did: TestDocument(MagicMock(), ("s",), Storage(tmp), revision=0, attached=True)}
                    self.adapter = MagicMock()
                    self.adapter.app.Optimization = False

                def flush_batch(self, *, refresh_ui=True):
                    flush_calls.append(refresh_ui)
                    self._batch_dirty.clear()
                    self._batch_cmd_groups.clear()

                def execute(self, op, args):
                    if op == "create_layer":
                        self._batch_dirty.add(did)
                        return {"name": args["name"], "doc_id": did, "revision": 1}
                    if op == "save_attached_document":
                        return {"saved": True, "doc_id": did, "revision": 2}
                    if op == "export_file":
                        return {"path": args["path"], "doc_id": did, "revision": 3}
                    if op == "zoom_view":
                        return {"target": args["target"], "zoom_percent": 75.0, "doc_id": did, "revision": 4}
                    if op == "detach_document":
                        return {"detached": True, "doc_id": did}
                    return {"ok": True}

            steps_list = [
                {"op": "create_layer", "args": {"doc_id": did, "revision": 0, "name": "L1"}},
                {"op": "save_attached_document", "args": {"doc_id": did, "destination_path": "a.cdr"}},
                {"op": "export_file", "args": {"doc_id": did, "path": "a.png", "format": "png"}},
                {"op": "zoom_view", "args": {"doc_id": did, "target": "page"}},
                {"op": "detach_document", "args": {"doc_id": did}},
            ]

            p_arr = Path(tmp) / "steps_arr.json"
            p_arr.write_text(json.dumps(steps_list), encoding="utf-8")
            svc1 = FakeSvc()
            a1 = validate("run_batch", {"steps_file": str(p_arr)}, True)
            r1 = run_batch(svc1, a1)
            self.assertEqual(r1["completed"], 5)
            # Continuous tail ops (save -> export -> zoom -> detach) flush only once!
            self.assertEqual(len(flush_calls), 1)

            flush_calls.clear()
            p_obj = Path(tmp) / "steps_obj.json"
            p_obj.write_text(json.dumps({"steps": steps_list}), encoding="utf-8")
            svc2 = FakeSvc()
            a2 = validate("run_batch", {"steps_file": str(p_obj)}, True)
            r2 = run_batch(svc2, a2)
            self.assertEqual(r2["completed"], 5)
            self.assertEqual(len(flush_calls), 1)

    def test_v4_create_paragraph_single_overflow_and_defer_in_batch(self):
        from types import SimpleNamespace
        from corelx.layout import create_paragraph
        from corelx.model import RGBColor
        from corelx.vectors import outer_command_group_depth

        def make_fake_doc():
            counts = {"overflow": 0, "bold_writes": 0, "italic_writes": 0, "story_text_reads": 0}

            class FakeStory:
                def __init__(self):
                    self.Font = "Source Han Sans"
                    self.Size = 10.0
                    self._bold = False
                    self._italic = False
                    self.Alignment = 1
                    self.FirstLineIndent = 0.0
                    self.CharSpacing = 0.0

                @property
                def Text(self):
                    counts["story_text_reads"] += 1
                    return "hello 123 world"

                @property
                def Bold(self):
                    return self._bold

                @Bold.setter
                def Bold(self, v):
                    counts["bold_writes"] += 1
                    self._bold = v

                @property
                def Italic(self):
                    return self._italic

                @Italic.setter
                def Italic(self, v):
                    counts["italic_writes"] += 1
                    self._italic = v

                def SetLineSpacing(self, *args):
                    pass

            class FakeText:
                def __init__(self):
                    self.Story = FakeStory()
                    self.IsArtisticText = False
                    self.Frame = SimpleNamespace(VerticalAlignment=0)

                @property
                def Overflow(self):
                    counts["overflow"] += 1
                    return False

                def Range(self, s, e):
                    span = MagicMock()
                    span.Text = "hello 123 world"[s:e]
                    return span

            shp = MagicMock()
            shp.StaticID = 42
            shp.Type = 6
            shp.Name = ""
            shp.LeftX = 10.0
            shp.TopY = 270.0
            shp.SizeWidth = 80.0
            shp.SizeHeight = 20.0
            shp.Layer.Name = "03_Text"
            shp.Text = FakeText()

            page = MagicMock()
            page.Index = 1
            page.LeftX = 0.0
            page.TopY = 280.0
            page.SizeWidth = 210.0
            page.SizeHeight = 280.0

            layer = MagicMock()
            layer.Name = "03_Text"
            layer.CreateParagraphText.return_value = shp

            doc = MagicMock()
            doc.ActivePage = page
            doc.ActiveLayer = layer
            doc.Unit = 3
            return SimpleNamespace(app=MagicMock(), doc=doc), counts

        # Case 1: defer_overflow_check=False inside outer batch -> reads Overflow ONLY ONCE, skips Bold/Italic=False & Story.Text
        ctx1, c1 = make_fake_doc()
        a1 = validate("create_paragraph", {
            "doc_id": "a" * 32, "revision": 0,
            "x_mm": 10, "y_mm": 10, "width_mm": 80, "height_mm": 20,
            "text": "hello 123 world", "font": "Source Han Sans", "size_pt": 10,
            "bold": False, "italic": False, "alignment": "left",
            "fill": {"r": 10, "g": 20, "b": 30},
            "line_spacing": 130, "line_spacing_type": "percent_point_size",
            "ranges": [{"start": 6, "end": 9, "size_pt": 12, "fill": {"r": 20, "g": 100, "b": 30}}],
            "defer_overflow_check": False,
        }, True)
        outer_command_group_depth(+1)
        try:
            res1 = create_paragraph(ctx1, a1)
        finally:
            outer_command_group_depth(-1)
        self.assertEqual(c1["overflow"], 1)
        self.assertEqual(c1["bold_writes"], 0)
        self.assertEqual(c1["italic_writes"], 0)
        self.assertEqual(c1["story_text_reads"], 0)
        self.assertEqual(res1["shape_id"], 42)
        self.assertEqual(res1["layer"], "03_Text")

        # Case 2: defer_overflow_check=True -> 0 Overflow reads
        ctx2, c2 = make_fake_doc()
        a2 = validate("create_paragraph", {
            "doc_id": "a" * 32, "revision": 0,
            "x_mm": 10, "y_mm": 10, "width_mm": 80, "height_mm": 20,
            "text": "hello 123 world", "font": "Source Han Sans", "size_pt": 10,
            "bold": False, "italic": False, "alignment": "left",
            "defer_overflow_check": True,
        }, True)
        outer_command_group_depth(+1)
        try:
            res2 = create_paragraph(ctx2, a2)
        finally:
            outer_command_group_depth(-1)
        self.assertEqual(c2["overflow"], 0)
        self.assertFalse(res2["overflow"])

    def test_v4_inspect_text_flow_overflow_only_fast_skip(self):
        from types import SimpleNamespace
        from corelx.diagnostics import inspect_text_flow

        class PoisonStory:
            @property
            def Length(self):
                raise AssertionError("Story.Length must not be accessed for non-overflowing frames")

        class PoisonLayer:
            @property
            def Name(self):
                raise AssertionError("Layer.Name must not be accessed for non-overflowing frames")

        ok_frame = SimpleNamespace(
            StaticID=1, Type=6, Name="OK", Layer=PoisonLayer(), ParentGroup=None,
            Text=SimpleNamespace(IsArtisticText=False, Overflow=False, Story=PoisonStory()),
        )
        ov_frame_obj = SimpleNamespace(Index=1, Previous=None, Next=None, Range=SimpleNamespace(Length=5))
        ov_shape = SimpleNamespace(
            StaticID=2, Type=6, Name="OV", Layer=SimpleNamespace(Name="L1"), ParentGroup=None,
            Text=SimpleNamespace(
                IsArtisticText=False, Overflow=True,
                Story=SimpleNamespace(Length=20),
                Frame=ov_frame_obj,
                Frames=SimpleNamespace(Count=1),
            ),
        )
        ov_frame_obj.FrameShape = ov_shape

        class FakeFound:
            def __init__(self, items):
                self._items = items
                self.Count = len(items)

            def Item(self, idx):
                return self._items[idx - 1]

        page = SimpleNamespace(
            Index=1,
            Shapes=SimpleNamespace(FindShapes=lambda *args: FakeFound([ok_frame, ov_shape])),
        )
        doc = SimpleNamespace(Pages=SimpleNamespace(Count=1, Item=lambda i: page), ActivePage=page)
        a = SimpleNamespace(page=None, overflow_only=True, offset=0, limit=100)
        res = inspect_text_flow(SimpleNamespace(doc=doc), a)
        self.assertEqual([x["shape_id"] for x in res["items"]], [2])
        self.assertEqual([x["shape_id"] for x in res["overflow_frames"]], [2])

    def test_v4_zoom_view_percentage_units(self):
        from types import SimpleNamespace
        from corelx.pro_edit import zoom_view

        view = SimpleNamespace(Zoom=74.74, ToFitPage=lambda: None, ToFitAllObjects=lambda: None, ToFitSelection=lambda: None)
        doc = SimpleNamespace(ActiveWindow=SimpleNamespace(ActiveView=view))
        r_page = zoom_view(None, doc, SimpleNamespace(target="page", percent=None))
        self.assertEqual(r_page["zoom_percent"], 74.74)
        r_pct = zoom_view(None, doc, SimpleNamespace(target="percent", percent=150.0))
        self.assertEqual(view.Zoom, 150.0)
        self.assertEqual(r_pct["zoom_percent"], 150.0)


if __name__ == "__main__":
    unittest.main()
