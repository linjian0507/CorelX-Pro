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


if __name__ == "__main__":
    unittest.main()
