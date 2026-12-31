"""Offline unit tests for CorelX-Pro unified operations (128 total: 20 read / 108 write)."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from PIL import Image

from corelx.catalog import catalog
from corelx.model import Fault, MODELS, READ, validate
from corelx.pro_ops import compare_images, design_guide, windows_fonts
from corelx.service import Service


class ProOpsTests(unittest.TestCase):
    def test_catalog_counts_and_read_write_split(self):
        self.assertEqual(len(MODELS), 128)
        self.assertEqual(len(READ), 20)
        self.assertEqual(len(MODELS) - len(READ), 108)
        self.assertEqual(len(catalog()), 128)
        for name in ("compare_images", "design_guide"):
            self.assertIn(name, READ)
        for name in ("attach_active_document", "attach_open_document", "detach_document", "save_attached_document"):
            self.assertIn(name, MODELS)
            self.assertNotIn(name, READ)

    def test_design_guide_topics(self):
        for topic in ("overview", "typography", "batch", "attach", "proof", "v20_notes"):
            res = design_guide(validate("design_guide", {"topic": topic}, False))
            self.assertEqual(res["topic"], topic)
            self.assertTrue(len(res["guide"]) > 40)

    def test_compare_images_generates_heatmap_and_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ref = root / "ref.png"
            proof = root / "proof.png"
            img_a = Image.new("RGB", (128, 128), (255, 255, 255))
            img_b = Image.new("RGB", (128, 128), (255, 255, 255))
            # Draw a red block in bottom-right tile (row 8, col 8)
            for y in range(112, 128):
                for x in range(112, 128):
                    img_b.putpixel((x, y), (255, 0, 0))
            img_a.save(ref)
            img_b.save(proof)

            s = Service(write=False, root=root)
            res = s.execute("compare_images", {
                "reference_path": str(ref),
                "proof_path": str(proof),
                "max_edge": 128,
            })
            self.assertEqual((res["width"], res["height"]), (128, 128))
            self.assertGreater(res["mean_absolute_rgb_error"], 0.0)
            self.assertEqual(res["pixels_over_mean_delta_16"], 256)
            self.assertEqual(res["worst_tile"]["row"], 8)
            self.assertEqual(res["worst_tile"]["column"], 8)
            self.assertTrue(Path(res["heatmap_path"]).is_file())
            self.assertIsNone(s.adapter)  # Never touches CorelDRAW COM

    def test_attach_save_detach_never_closes_user_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_doc = MagicMock()
            fake_doc._oleobj_ = object()
            fake_doc.Name = "user_poster.cdr"
            fake_doc.FullFileName = str(root / "user_poster.cdr")
            fake_doc.Unit = 1  # inch
            fake_doc.Pages.Count = 1
            fake_doc.ActivePage.SizeWidth = 210.0
            fake_doc.ActivePage.SizeHeight = 280.0

            fake_app = MagicMock()
            fake_app.Documents.Count = 1
            fake_app.Documents.Item.return_value = fake_doc
            fake_app.ActiveDocument = fake_doc

            fake_draw = MagicMock()
            fake_draw.app = fake_app
            fake_draw.baseline.return_value = (1, "Layer 1", 1.0, ("sRGB", "CMYK"), ())
            fake_draw.save_attached.return_value = {"path": fake_doc.FullFileName, "saved": True, "in_place": True, "bytes": 123}

            s = Service(write=True, discard=True, factory=lambda mode: fake_draw, root=root)
            info = s.execute("attach_active_document", {"convert_to_mm": True})
            self.assertTrue(info["attached"])
            self.assertFalse(info["reused"])
            self.assertEqual(fake_doc.Unit, 3)  # converted to mm

            # Re-attaching same doc reuses existing handle
            reused = s.execute("attach_open_document", {"name_or_path": "user_poster.cdr"})
            self.assertTrue(reused["reused"])
            self.assertEqual(reused["doc_id"], info["doc_id"])

            # Save attached updates revision
            saved = s.execute("save_attached_document", {"doc_id": info["doc_id"], "revision": 0})
            self.assertTrue(saved["saved"])
            self.assertEqual(saved["revision"], 1)

            # Even with discard=True, close() must NEVER close attached user doc and restores unit
            s.close()
            fake_doc.Close.assert_not_called()
            self.assertEqual(fake_doc.Unit, 1)

    def test_detach_restores_unit_and_does_not_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_doc = MagicMock()
            fake_doc._oleobj_ = object()
            fake_doc.Name = "poster.cdr"
            fake_doc.FullFileName = ""
            fake_doc.Unit = 1
            fake_doc.Pages.Count = 1
            fake_doc.ActivePage.SizeWidth = 100.0
            fake_doc.ActivePage.SizeHeight = 100.0

            fake_app = MagicMock()
            fake_app.Documents.Count = 1
            fake_app.ActiveDocument = fake_doc

            fake_draw = MagicMock()
            fake_draw.app = fake_app
            fake_draw.baseline.return_value = (1, "Layer 1", 1.0, ("sRGB", "CMYK"), ())

            s = Service(write=True, discard=True, factory=lambda mode: fake_draw, root=Path(tmp))
            info = s.execute("attach_active_document", {"convert_to_mm": True})
            res = s.execute("detach_document", {"doc_id": info["doc_id"]})
            self.assertTrue(res["detached"])
            fake_doc.Close.assert_not_called()
            self.assertEqual(fake_doc.Unit, 1)

    def test_windows_fonts_fast_path(self):
        fonts = windows_fonts()
        self.assertIsInstance(fonts, list)
        self.assertGreater(len(fonts), 10)
        self.assertTrue(all(not f.startswith("@") for f in fonts))


if __name__ == "__main__":
    unittest.main()
