"""No desktop or real profile data."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("desk_review", ROOT / "desk_review.py")
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.logs = self.home / "logs"
        for change in [patch.object(review, "DIRECTORY", self.logs), patch.object(Path, "home", return_value=self.home)]:
            change.start()
            self.addCleanup(change.stop)

    def test_record_without_stdin_and_preserve_result(self):
        def action(args):
            print("image: /tmp/shot.png")
            print("중지함", file=sys.stderr)
            return 3
        events = [{"use": "image", "rows": 0}]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(review.run(action, ["type", "--private-ascii-stdin"], events), 3)
        self.assertEqual(out.getvalue(), "image: /tmp/shot.png\n")
        self.assertEqual(err.getvalue(), "중지함\n")
        path, = self.logs.iterdir()
        record = json.loads(path.read_text(encoding="utf8"))
        self.assertEqual(record["request"], ["type", "[비공개]"])
        self.assertEqual(record["exit"], 3)
        self.assertEqual(record["ocr"], events)
        self.assertEqual(record["stdout"], out.getvalue())
        if os.name != "nt":
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(self.logs.stat().st_mode & 0o777, 0o700)

    def test_expiration_and_masking(self):
        now = 1800000000
        for age in (86401, 86400, 86399, 0):
            with patch.object(review.time, "time", return_value=now-age):
                review.save(["find", "01012345678"], "01012345678", "01012345678", 0, [])
        keep = self.logs / "other.json"
        keep.touch()
        self.assertEqual(len(review.recent(now)), 2)
        self.assertEqual(len(list(self.logs.iterdir())), 3)
        for file in review.recent(now):
            self.assertNotIn("01012345678", file.read_text(encoding="utf8"))
        settings = self.home / ".config/desk/redact.json"
        settings.parent.mkdir(parents=True)
        settings.write_text('{"rules":[{"literal":"010"}]}')
        out = io.StringIO()
        with patch.object(review.time, "time", return_value=now), contextlib.redirect_stdout(out):
            self.assertEqual(review.show(["1"]), 0)
        self.assertNotIn("010", out.getvalue())
        self.assertEqual(json.loads(out.getvalue())["exit"], 0)

    def test_write_error_never_replays(self):
        self.logs.touch()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(review.run(lambda args: 3, ["stop"], []), 3)

    def test_step_times_share_the_recognition_start(self):
        for name, ms in {"settle.start": 100, "settle.end": 350, "recognize.start": 400, "ocr.end": 1000,
                         "detector.end": 900, "recognize.end": 1010, "fuse.start": 1010}.items():
            path = self.home / name
            path.touch()
            os.utime(path, ns=(ms * 1000000, ms * 1000000))
        self.assertEqual(review.step_times(self.home), dict(settle=250, recognize=610, ocr=600, detector=500))
        (self.home / "settle-early").write_text("1600 1\n")
        times = review.step_times(self.home)
        self.assertEqual((times["settle_early_at"], times["settle_early_missed"]), (1600, True))

    @unittest.skipIf(os.name == "nt", "Bash")
    def test_mac_ocr_failure(self):
        source = (ROOT / "desk").read_text()
        def extract(name):
            i = source.index("\n"+name+"() {")
            return source[i:source.index("\n}", i)+2]
        script = "\nmark() { :; }"+extract("trace_ocr")+extract("see_build")+"""
STATE="$1"; DIR="$1"; BIN=helper; DESK_OCR_TRACE="$1/trace"
helper() { [ "$1" != ocrb ]; }
die() { echo "$*" >&2; exit 2; }
window_region() { echo 0,0,20,20; }
capture() { touch "$1"; }
md5() { echo fixture; }
wait_detector() { return 1; }
see_build "$STATE/marks.png"
"""
        result = subprocess.run(["bash", "-c", script, "test", str(self.home)], capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.home / "marks.png").exists())
        self.assertIn("error", (self.home / "trace").read_text())
