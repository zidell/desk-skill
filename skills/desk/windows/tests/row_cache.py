"""Run with the optional OpenVINO environment. No desktop or session required."""
import io
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ocr_worker import RowCache, engine


class Recognition(unittest.TestCase):
    def test_mixed_batch_reordering_and_eviction(self):
        def infer(batch):
            return batch.argmax(-1), batch.max(-1)
        cache = RowCache(infer, limit=3)
        data = np.arange(36, dtype="float32").reshape(3,3,4)
        cache(data)
        changed = data[::-1].copy()
        changed[1,0,1] = 999
        for result, expected in zip(cache(changed), infer(changed)):
            np.testing.assert_array_equal(result, expected)
        self.assertEqual((cache.hits,cache.total), (2,6))
        self.assertEqual(len(cache.entries), 3)
        cache(data.reshape(3,2,6))
        self.assertEqual(cache.hits,2)

    def test_screen_text_and_boxes_equal_full_inference(self):
        model = engine.load_engine()
        font = ImageFont.load_default(size=34)
        def image(label, offset):
            im = Image.new("RGB",(840,420),"white")
            draw = ImageDraw.Draw(im)
            for i, text in enumerate(["Desk menu", label, "Review changes", "Cancel", "Continue"]):
                draw.text((45, 20+74*i+offset), text, font=font, fill="black")
            buf = io.BytesIO()
            im.save(buf,"PNG")
            return buf.getvalue()
        images = [image("Order 12345",0),image("Order 98765",0),image("Order 98765",5)]
        expected = [engine.read(model,io.BytesIO(data)) for data in images]
        self.assertNotEqual(expected[0],expected[1])
        self.assertNotEqual(expected[1],expected[2])
        rec = model.text_rec.session
        rec.infer_argmax = cache = RowCache(rec.infer_argmax)
        for data, rows in zip(images, expected):
            self.assertEqual(engine.read(model,io.BytesIO(data)),rows)
        self.assertGreater(cache.hits,0)


if __name__ == "__main__":
    unittest.main()
