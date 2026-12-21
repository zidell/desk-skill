"""No real desktop, scheduled task or input required."""
import importlib.util
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("desk_ssh", ROOT / "windows/desk_ssh.py")
ssh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ssh)


class WindowsSession(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = Path(temp.name)
        state = patch.object(ssh, "STATE", self.state)
        state.start()
        self.addCleanup(state.stop)
        (self.state / "session.json").write_text("{}")
        self.runner = ssh.SessionRunner(ROOT / "desk.py")
        self.addCleanup(self.runner.close)

    def child(self, *codes):
        child = Mock(stdin=io.BytesIO(), stdout=io.BytesIO(b"".join(
            json.dumps(dict(code=n, stdout="", stderr="")).encode()+b"\n" for n in codes)))
        child.poll.return_value = None
        return child

    def test_reuse_then_stop(self):
        child = self.child(0, 3)
        with patch.object(ssh.subprocess, "Popen", return_value=child) as spawn:
            self.assertEqual(self.runner.run(["-q","say","한글"])["code"], 0)
            self.assertEqual(self.runner.run(["front"])["code"], 3)
            spawn.assert_called_once()
            self.assertIsNone(self.runner.child)

    def test_lost_reply_never_replays(self):
        for stop in (False, True):
            if stop:
                (self.state/"stopped").touch()
            with patch.object(ssh.subprocess, "Popen", return_value=self.child()) as spawn:
                self.assertEqual(self.runner.run(["key","enter"])["code"], 3 if stop else 2)
                spawn.assert_called_once()

    def test_session_change_and_end(self):
        with patch.object(ssh.subprocess, "Popen", side_effect=[self.child(0), self.child(0)]) as spawn:
            self.runner.run(["front"])
            self.runner.revision = ()
            self.runner.run(["windows"])
            self.assertEqual(spawn.call_count, 2)
            with patch.object(ssh, "_run_request") as isolated:
                self.runner.run(["end"])
                isolated.assert_called_once()
                self.assertIsNone(self.runner.child)

    def test_launcher_routes_only_session_commands(self):
        source = (ROOT/"windows/DeskLauncher.cs").read_text()
        self.assertEqual(set(re.findall(r'case "(.*?)":', source)), ssh.SESSION_COMMANDS)
        self.assertTrue(ssh.SESSION_COMMANDS.isdisjoint({"stop","status","begin","end","setup","update"}))


if __name__ == "__main__":
    unittest.main()
