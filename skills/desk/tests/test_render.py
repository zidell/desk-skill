"""Synthetic screen checks. No desktop access or model downloads."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("desk_see", ROOT / "desk-see.py")
see = importlib.util.module_from_spec(spec)
spec.loader.exec_module(see)


class RenderTests(unittest.TestCase):
    def test_marked_image_is_masked_before_only_save(self):
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory) / "raw.png"
            out = Path(directory) / "marked.png"
            Image.new("RGB", (2400, 240), "white").save(raw)
            rows = [([110, 70, 260, 24], "010-1234-5678")]
            elements = [dict(kind="button", src="A", box=[110, 70, 260, 24])]
            save = Image.Image.save
            with patch.object(Image.Image, "save", autospec=True, side_effect=save) as writes:
                see.draw_marks(elements, raw, 10, 20, 1200, out, rows=rows)
                writes.assert_called_once()
            with Image.open(out) as result, Image.open(raw) as source:
                self.assertEqual(result.size, (1800, 180))
                self.assertEqual(result.getpixel((345, 90)), (48, 48, 48))
                self.assertEqual(source.getpixel((460, 120)), (255, 255, 255))
                see.draw_marks(elements, raw, 10, 20, 1200, out.with_name("reference.png"), rows=[])
                reference = out.with_name("reference.png")
                see.redact_image(reference, rows, 10, 20, 1200)
                with Image.open(reference) as expected:
                    self.assertIsNone(ImageChops.difference(result, expected).getbbox())

    def test_caption_cache_evicts_old_icons(self):
        import sys
        from unittest.mock import MagicMock
        torch, transformers = MagicMock(), MagicMock()
        torch.inference_mode.return_value = lambda fun: fun
        processor = transformers.AutoProcessor.from_pretrained.return_value
        processor.batch_decode.return_value = ["icon"] * 64
        with patch.dict(sys.modules, {"torch": torch, "transformers": transformers}):
            caption = see.load_captioner("fixture")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "icons.png"
            im = Image.new("RGB", (2001, 1))
            im.putdata([(i // 256, i % 256, 0) for i in range(2001)])
            im.save(path)
            boxes = [[i, 0, 1, 1] for i in range(2001)]
            for i in range(0, len(boxes), 64):
                caption(path, 0, 0, 2001, boxes[i:i+64])
            processor.reset_mock()
            caption(path, 0, 0, 2001, boxes[-1:])
            processor.assert_not_called()
            caption(path, 0, 0, 2001, boxes[:1])
            processor.assert_called_once()
