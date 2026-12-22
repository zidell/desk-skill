"""Folders made by desk must keep the inherited Windows ACL; elevated and normal shells share them."""
import importlib.util
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch
import uuid

ROOT = Path(__file__).resolve().parents[1]


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(sys.platform == "win32", "Windows ACL")
class WindowsAclTests(unittest.TestCase):
    def setUp(self):
        # tempfile folders carry the very ACL under test.
        self.base = Path.home() / ".cache" / "desk" / "acl-tests" / uuid.uuid4().hex
        self.base.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.base)

    def assert_inherited(self, path):
        acl = subprocess.run(["icacls", str(path)], capture_output=True, text=True, errors="replace", check=True).stdout
        self.assertIn("(I)", acl)
        self.assertNotIn("OWNER RIGHTS", acl)

    def test_records(self):
        review = load("acl_review", "desk_review.py")
        with patch.object(review, "DIRECTORY", self.base / "logs"), patch.object(Path, "home", return_value=self.base):
            review.save(["see"], "", "", 0, [])
            record, = (self.base / "logs").glob("desk-*.json")
        self.assert_inherited(self.base / "logs")
        self.assert_inherited(record)

    def test_openvino_models(self):
        engine = load("acl_engine", "desk_openvino.py")
        home = self.base / "engine"
        with patch.object(engine, "HOME", home), patch.object(engine, "READY", home / "ready"), \
                patch.object(engine, "windows_runtime"), patch.object(engine.subprocess, "run"), \
                patch.object(engine, "valid", side_effect=lambda path, digest: path.is_file()), \
                patch.object(engine.urllib.request, "urlretrieve", side_effect=lambda url, target: Path(target).write_bytes(b"model")):
            engine.install()
        for path in [home, *home.iterdir()]:
            self.assert_inherited(path)
        self.assertFalse(list(home.glob("*.part")))

    def test_updated_skill_copy(self):
        update = load("acl_update", "desk-update.py")
        skill = self.base / "skill"
        skill.mkdir()
        (skill / "VERSION").write_bytes(b"1\n")
        with patch.object(update, "release_files", side_effect=lambda v: {Path("VERSION"): f"{v}\n".encode()}):
            update.copy_update(skill, "1", "2")
        self.assertEqual((skill / "VERSION").read_bytes(), b"2\n")
        self.assert_inherited(skill)
        self.assert_inherited(skill / "VERSION")

    def test_blocked_engine_uses_windows_ocr(self):
        engine = load("acl_engine_blocked", "desk_openvino.py")
        with patch.object(Path, "is_file", side_effect=PermissionError(5, "denied")):
            self.assertFalse(engine.enabled())


if __name__ == "__main__":
    unittest.main()
