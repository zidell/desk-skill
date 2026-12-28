"""When the macOS result wait ends; generated pictures only, no screen capture or input."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HARNESS = """
import AppKit
var frames: [String] = []
var shown = 0
var folder = ""
func statePath(_ name: String) -> String { folder + "/" + name }
func die(_ message: String) -> Never { print(message); exit(2) }
let width = 1080, height = 1840
// The scene as painted at capture N, with a fixed cost per capture.
func paint(_ n: Int) -> [CGRect] {
    let scene = CommandLine.arguments[2]
    switch scene {
    case "still": return [CGRect(x: 100, y: 100, width: 50, height: 50)]
    case "late": return n < 3 ? [CGRect(x: 0, y: n * 300, width: 900, height: 200)] : []
    case "spinner": return [CGRect(x: 320 + (n % 4) * 8, y: 640, width: 8, height: 32)]
    case "loaded": return n < 14 ? [CGRect(x: 320 + (n % 4) * 8, y: 640, width: 8, height: 32)]
        : [CGRect(x: 0, y: 700, width: 900, height: 600)]
    case "video":   // Scattered detail inside a fixed 600x400 player.
        return (0..<150).map { i in CGRect(x: 200 + (i * 97 + n * 61) % 590, y: 200 + (i * 53 + n * 29) % 390, width: 10, height: 10) }
    case "scroll": return [CGRect(x: 0, y: (n * 211) % 1600, width: 1080, height: 90)]
    default: return []
    }
}
func clickCapture(_ file: String, _ box: [Int]) {
    let context = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width * 4,
        space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    context.setFillColor(.white); context.fill(CGRect(x: 0, y: 0, width: width, height: height))
    context.setFillColor(.black)
    // A fade-in that starts within the click tolerance: 1, 2, 4, 8 ... levels darker.
    if CommandLine.arguments[2] == "fade", shown > 0 {
        context.setFillColor(CGColor(srgbRed: 1 - CGFloat(min(255, 1 << min(shown - 1, 8))) / 255, green: 1, blue: 1, alpha: 1))
        context.fill(CGRect(x: 100, y: 100, width: 400, height: 400))
    }
    for r in paint(shown) { context.fill(CGRect(x: r.minX, y: CGFloat(height) - r.maxY, width: r.width, height: r.height)) }
    shown += 1
    let data = NSBitmapImageRep(cgImage: context.makeImage()!).representation(using: .png, properties: [:])!
    try! data.write(to: URL(fileURLWithPath: file))
    usleep(60_000)
}
"""


@unittest.skipUnless(sys.platform == "darwin", "Swift macOS wait")
class SettleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = (ROOT / "desk-helper.swift").read_text()
        def between(a, b):
            return source[source.index(a):source.index(b)]
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        path = Path(cls.temp.name) / "main.swift"
        path.write_text(HARNESS + between("func clickPixels(", "func matchingClickPixels(")
                        + between("let settleTile", "// MARK: main")
                        + "folder = CommandLine.arguments[1]\nsettle(folder + \"/out.png\", [10, 20, 540, 920])\nprint(shown)\n")
        cls.exe = Path(cls.temp.name) / "settle"
        subprocess.run(["swiftc", "-O", "-swift-version", "5", str(path), "-o", str(cls.exe)], check=True, timeout=120)
        # Most scenes run to the real 4 s limit, so they run side by side, each in its own folder.
        cls.runs = {}
        for name in ("still", "late", "spinner", "loaded", "video", "scroll", "fade"):
            folder = Path(cls.temp.name) / name
            folder.mkdir()
            cls.runs[name] = subprocess.Popen([cls.exe, folder, name], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def scene(self, name):
        run = self.runs[name]
        out, err = run.communicate(timeout=30)
        self.assertEqual(run.returncode, 0, out + err)
        result, captures = out.splitlines()
        ms, state, region, early, missed = result.split("\t")
        return dict(ms=int(ms), state=state, region=region, early=int(early or 0), missed=missed == "1", captures=int(captures))

    def test_resting_screen_needs_two_captures(self):
        got = self.scene("still")
        self.assertEqual((got["state"], got["captures"], got["early"]), ("still", 2, 0))

    def test_page_that_paints_in_steps_is_waited_for(self):
        got = self.scene("late")
        self.assertEqual((got["state"], got["captures"]), ("still", 5))

    def test_slow_fade_is_not_taken_for_rest(self):
        got = self.scene("fade")
        self.assertEqual(got["state"], "still")
        self.assertGreaterEqual(got["captures"], 10)

    def test_spinner_is_located_but_the_wait_is_not_shortened(self):
        got = self.scene("spinner")
        self.assertEqual((got["state"], got["region"], got["missed"]), ("moving", "170,340,16,16", False))  # 2x capture, window at 10,20
        self.assertGreater(got["ms"], 3500)
        self.assertTrue(1300 <= got["early"] <= 2500, got)

    def test_result_that_follows_a_spinner_is_returned_and_recorded_as_missed(self):
        got = self.scene("loaded")
        self.assertEqual((got["state"], got["region"], got["missed"]), ("still", "", True))
        self.assertGreater(got["early"], 0)

    def test_video_is_told_apart(self):
        got = self.scene("video")
        self.assertEqual((got["state"], got["missed"]), ("moving", False))

    def test_content_moving_across_the_page_is_changing(self):
        got = self.scene("scroll")
        self.assertEqual((got["state"], got["region"], got["early"]), ("changing", "", 0))
        self.assertGreater(got["ms"], 3500)

    def test_stop_ends_the_wait(self):
        stop = Path(self.temp.name) / "stopped"
        stop.touch()
        self.addCleanup(stop.unlink)
        self.assertEqual(subprocess.run([self.exe, self.temp.name, "spinner"], timeout=20).returncode, 3)


if __name__ == "__main__":
    unittest.main()
