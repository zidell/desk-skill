"""Shared line recognizer against the installed optional models. No desktop or session.

Run with ~/.cache/desk/openvino-v1/env's Python; other interpreters skip it.
"""
import io
from pathlib import Path
import sys
import unittest

try:
    import numpy as np
    import openvino  # noqa: F401
except ImportError:
    raise unittest.SkipTest("OpenVINO 선택 설치 환경에서 실행")
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desk_openvino as engine


def screen(labels, offset=0):
    im = Image.new("RGB", (840, 40+74*len(labels)), "white")
    draw = ImageDraw.Draw(im)
    for i, text in enumerate(labels):
        draw.text((45, 20+74*i+offset), text, font=ImageFont.load_default(size=34), fill="black")
    data = io.BytesIO()
    im.save(data, "PNG")
    return data


class LineOcr(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = engine.load_engine()

    def setUp(self):
        self.rec = self.model.text_rec
        self.rec.entries.clear()
        self.rec.hits = self.rec.total = 0

    def read(self, labels, offset=0, fresh=False):
        if fresh:
            self.rec.entries.clear()
        return engine.read(self.model, screen(labels, offset))

    def test_reads_expected_text(self):
        labels = ["Desk menu", "Order 12345", "Review changes", "Cancel"]
        self.assertEqual([r[4] for r in self.read(labels)], labels)

    def test_edited_line_reuses_neighbours_and_equals_full_inference(self):
        # The detector may shift a neighbour's box by a pixel; such a line is read again.
        labels = ["Desk menu", "Order 12345", "Review changes", "Cancel", "Continue", "Settings", "Export"]
        self.read(labels)
        self.rec.hits = self.rec.total = 0
        labels[1] = "Order 98765"
        rows = self.read(labels)
        self.assertEqual(self.rec.total, 7)
        self.assertGreaterEqual(self.rec.hits, 1)
        self.assertLess(self.rec.hits, 7)
        self.assertEqual(rows, self.read(labels, fresh=True))
        self.assertEqual(rows[1][4], labels[1])

    def test_moved_lines_use_current_positions(self):
        labels = ["Desk menu", "Order 12345", "Cancel"]
        before = self.read(labels)
        after = self.read(labels, 9)
        self.assertEqual(after, self.read(labels, 9, fresh=True))
        self.assertNotEqual([r[1] for r in before], [r[1] for r in after])

    def test_result_is_independent_of_order_and_duplicates(self):
        from rapidocr.ch_ppocr_rec.typings import TextRecInput
        def line(text):
            im = Image.new("RGB", (30+22*len(text), 50), "white")
            ImageDraw.Draw(im).text((8, 4), text, font=ImageFont.load_default(size=34), fill="black")
            return np.asarray(im).copy()
        lines = [line(t) for t in ("Save", "A considerably longer line of text", "Save", "Open 42")]
        def run(items):
            self.rec.entries.clear()
            return list(self.rec(TextRecInput(img=items, return_word_box=False)).txts)
        first = run(lines)
        self.assertEqual(first, run(lines[::-1])[::-1])
        self.assertEqual(first[0], first[2])
        self.assertEqual(first, [run([x])[0] for x in lines])

    def test_cache_is_bounded(self):
        self.rec.LIMIT = 2
        self.addCleanup(lambda: delattr(self.rec, "LIMIT"))
        rows = self.read(["One 1", "Two 2", "Three 3", "Four 4"])
        self.assertEqual(len(rows), 4)
        self.assertEqual(len(self.rec.entries), 2)

    def test_inference_failure_never_returns_partial_rows(self):
        self.rec.queue.set_callback(lambda request, job: None)
        self.addCleanup(lambda: self.rec.queue.set_callback(self.rec.done))
        with self.assertRaises(RuntimeError):
            self.read(["Desk menu"])
        self.assertFalse(self.rec.entries)


if __name__ == "__main__":
    unittest.main()
