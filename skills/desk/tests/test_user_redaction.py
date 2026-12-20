"""Synthetic examples in isolated user profiles."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class UserRedactionTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.profile = dict(os.environ, HOME=home.name, USERPROFILE=home.name)
        self.path = Path(home.name) / ".config/desk/redact.json"
        spec = importlib.util.spec_from_file_location("desk_see", ROOT / "desk-see.py")
        self.see = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.see)
        self.see.USER_RULES = self.path

    def command(self, cmd, sample=""):
        return subprocess.run([sys.executable, "-B", str(ROOT / "desk.py"), cmd],
                              env=self.profile, input=sample, capture_output=True, encoding="utf-8")

    def write(self, rules):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"rules": rules}), encoding="utf-8")
        self.see._RULES = None

    def test_copy_delete_and_reinit(self):
        self.assertEqual(self.command("redact-init").returncode, 0)
        self.assertEqual(self.path.read_bytes(), self.see.DEFAULT_RULES.read_bytes())
        rules = json.loads(self.path.read_text(encoding="utf-8"))["rules"]
        self.assertEqual(self.see.redact("01012345678"), "010****5678")
        self.write([r for r in rules if r["mask"] != "phone"])
        saved = self.path.read_bytes()
        self.assertEqual(self.command("redact-init").returncode, 0)
        self.assertEqual(self.path.read_bytes(), saved)
        self.assertEqual(self.command("redact-check", "01012345678").stdout, "01012345678\n")
        self.write([])
        self.assertEqual(self.see.redact("password=abcdefgh"), "password=abcdefgh")

    def test_full_rules_overlap_and_resources(self):
        rules = json.loads(self.see.DEFAULT_RULES.read_text(encoding="utf-8"))["rules"]
        self.write(rules + [{"name": "고객번호", "regex": "CUST-[0-9]{6}"},
                            {"literal": "사내.기획"}, {"literal": "01012345678"}])
        self.assertEqual(self.see.redact("https://example.org/CUST-123456 사내.기획 사내A기획 01012345678"),
                         "https://example.org/*********** ***** 사내A기획 ***********")

    def test_resident_rule_can_be_deleted(self):
        rules = json.loads(self.see.DEFAULT_RULES.read_text(encoding="utf-8"))["rules"]
        rows = [([0, 0, 60, 16], "999999"), ([72, 0, 70, 16], "9000000")]
        self.assertEqual(self.see.redact("999999-9000000"), "999999-9******")
        self.write([r for r in rules if r["mask"] != "resident"])
        self.assertEqual(self.see.redact("999999-9000000"), "999999-9000000")
        self.assertEqual(self.see.redact_rows(rows), ["999999", "9000000"])

    def test_split_and_image(self):
        from PIL import Image
        self.write([{"literal": "프로젝트 오로라"}, {"regex": "CUST-[0-9]{6}"}])
        rows = [([50, 0, 30, 12], "오로라"), ([0, 0, 40, 12], "프로젝트"),
                ([0, 30, 50, 12], "CUST-"), ([52, 30, 60, 12], "123456")]
        self.assertEqual(self.see.redact_rows(rows), ["***", "****", "*****", "******"])
        image = Image.new("RGB", (140, 50), "white")
        self.see.paint_redactions(image, self.see.redact_rects(rows), 0, 0, 140)
        self.assertEqual([image.getpixel((x, y))[0] for x, y in [(5, 4), (55, 4), (90, 34), (130, 34)]],
                         [48, 48, 48, 255])
        rows[-1][0][1] += 20
        self.assertEqual(self.see.redact_rows(rows)[-1], "123456")

    def test_bad_rules_stop_before_output(self):
        for rule in ({"regex": "PRIVATE["}, {"regex": "x", "mask": "missing"}, {"literal": ""}, {}):
            self.write([rule])
            result = self.command("redact-check", "PRIVATE")
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertNotIn("PRIVATE", result.stderr)
            with self.assertRaises(SystemExit):
                self.see.redact_rects([])
