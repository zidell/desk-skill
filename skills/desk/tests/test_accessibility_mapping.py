"""Accessibility frames must land on the pixels they name. No capture, GUI, or input."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.pycache_prefix = str(Path.home() / ".cache/desk/test-pycache")
ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


see = load("desk_see", ROOT / "desk-see.py")
ax = load("linux_accessibility", ROOT / "linux/accessibility.py")


def fused(ocr, axs):
    with tempfile.TemporaryDirectory() as d:
        o, a = Path(d, "ocr.tsv"), Path(d, "ax.tsv")
        o.write_text("\n".join(",".join(map(str, b)) + "\t" + t for b, t in ocr), encoding="utf-8")
        a.write_text("\n".join(",".join(map(str, b)) + "\t" + r + "\t" + n + "\t" for b, r, n in axs), encoding="utf-8")
        return see.fuse(str(o), str(a), "")


class WaylandRootTransform(unittest.TestCase):
    # Chrome (client-side decorations) on KDE Wayland: the top-level accessible spans the buffer,
    # which adds shadow margins around KWin's frame.
    window = {"box": [100, 200, 1600, 1100], "clientBox": [100, 200, 1600, 1100],
              "bufferBox": [86, 186, 1628, 1128]}

    def test_shadowed_root_maps_through_the_buffer_not_squeezed_into_the_frame(self):
        transform, visible = ax.root_transform((0, 0, 1628, 1128), [self.window])
        ox, oy, sx, sy = transform
        self.assertEqual((sx, sy), (1.0, 1.0))
        # A label drawn 1130px below the frame top (root y 1144) stays there.
        self.assertAlmostEqual(oy + 1144 * sy, 200 + 1130)
        self.assertEqual(visible, self.window["box"])

    def test_root_matching_only_within_two_percent_is_not_trusted(self):
        window = {"box": [100, 200, 1600, 1100], "clientBox": [100, 200, 1600, 1100]}
        self.assertIsNone(ax.root_transform((0, 0, 1628, 1128), [window]))

    def test_unshadowed_root_still_maps_to_the_frame_with_scale(self):
        window = {"box": [0, 0, 3200, 2000], "clientBox": [0, 0, 3200, 2000], "bufferBox": [0, 0, 3200, 2000]}
        transform, _ = ax.root_transform((0, 0, 1600, 1000), [window])
        self.assertEqual(transform, (0.0, 0.0, 2.0, 2.0))


class FusionKeepsTheDrawnLabel(unittest.TestCase):
    def test_link_frame_without_its_text_takes_the_nearby_label(self):
        # App Store Connect "앱 심사에 회신": accessible frame 19px above the drawn label, OCR garbled the icon.
        elements = fused([([1360, 1433, 112, 24], "수 a 심 사 에 회신")],
                         [([1382, 1416, 92, 21], "AXLink", "앱 심사에 회신")])
        link = [e for e in elements if e["name"] == "앱 심사에 회신"]
        self.assertEqual(len(link), 1)
        self.assertEqual(link[0]["box"], [1360, 1433, 112, 24])
        self.assertIn("O", link[0]["src"])
        self.assertFalse([e for e in elements if e["kind"] == "글자"])

    def test_label_already_inside_its_frame_is_unchanged(self):
        elements = fused([([1385, 1420, 80, 14], "앱 심사에 회신")],
                         [([1382, 1416, 92, 21], "AXLink", "앱 심사에 회신")])
        self.assertEqual(elements[0]["box"], [1382, 1416, 92, 21])

    def test_unrelated_or_distant_text_does_not_move_a_control(self):
        elements = fused([([1360, 1433, 112, 24], "제출 취소"), ([1360, 1600, 112, 24], "앱 심사에 회신")],
                         [([1382, 1416, 92, 21], "AXLink", "앱 심사에 회신")])
        link = [e for e in elements if e["name"] == "앱 심사에 회신" and "A" in e["src"]][0]
        self.assertEqual(link["box"], [1382, 1416, 92, 21])
        self.assertNotIn("O", link["src"])


if __name__ == "__main__":
    unittest.main()
