"""Observation orchestration regressions; no real capture, GUI, or input."""
import ast
import importlib.util
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.pycache_prefix = str(Path.home() / '.cache/desk/test-pycache')
ROOT = Path(__file__).resolve().parents[1]


def click_module():
    spec = importlib.util.spec_from_file_location('flow_click', ROOT / 'desk-click.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def shell_function(name):
    source = (ROOT / 'desk').read_text()
    start = re.search(r'^' + name + r'\(\) \{', source, re.M).start()
    line = source[start:source.index('\n', start)]
    if line.rstrip().endswith('}'):
        return line
    return source[start:source.index('\n}', start) + 2]


@unittest.skipIf(sys.platform == "win32", "macOS Bash functions require a Unix shell")
class MacFlow(unittest.TestCase):
    def run_shell(self, script):
        with tempfile.TemporaryDirectory() as state:
            functions = '\n'.join(shell_function(n) for n in ('mark', 'look', 'typed', 'then_look', 'click_text', 'click_effect'))
            return subprocess.run(['bash', '-c', 'set -eu\nSTATE="$1"\nDIR="$2"\nQUIET=0\n'+functions+'\n'+script, 'test', state, str(ROOT)], text=True, capture_output=True)

    def test_batch_has_no_intermediate_scan_and_one_complete_final_result(self):
        result = self.run_shell('''
settle() { echo settled; }
see() { echo 'elements + image'; }
guard_keys() { return 0; }
focus_still() { return 0; }
focus() { cat >/dev/null; }
helper_stub() { case "$1" in focused) printf 'AXTextField\\tname\\t0,0,10,10\\n';; type|typekeys) echo delivered;; *) return 90;; esac; }
BIN=helper_stub
search_text() { echo 'unexpected OCR' >&2; return 99; }
QUIET=1
then_look typed 'fixture text'
then_look typed --keys 'next'
QUIET=0
then_look true
''')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ['delivered', 'delivered', 'settled', 'elements + image'])

    def test_result_tells_input_age_and_what_still_moves(self):
        script = shell_function('settle') + """
touch "$STATE/user-input"
window_region() { echo 0,0,100,100; }
hide_focus() { echo "$STATE/token"; }
helper_stub() { [ "$1" != settle ] || { touch "$2"; printf '%b' "$RESULT"; }; }
BIN=helper_stub
settle; echo "$SETTLE_NOTE"; [ -f "$STATE/settled.png" ]
"""
        for reply, expected in [('340\\tstill\\t\\t\\t0', '(입력 0.3초 뒤 화면)'),
                                ('1720\\tmoving\\t10,20,32,32\\t1600\\t0', '10,20,32,32 영역은 계속 움직임'),
                                ('4050\\tchanging\\t\\t\\t0', '입력 4.0초 뒤 화면 · 아직 바뀌는 중')]:
            with self.subTest(reply=reply):
                result = self.run_shell(f"RESULT='{reply}'\n" + script)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(expected, result.stdout)

    def test_input_failure_does_not_recognize_or_continue(self):
        result = self.run_shell('''
settle() { echo unexpected; }
see() { echo unexpected; }
then_look false
''')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')

    def test_name_click_uses_last_list_without_hidden_recognition(self):
        result = self.run_shell('''
touch "$STATE/elements.tsv"
see_build() { echo 'unexpected recognition'; return 99; }
find_hits() { echo fixture; }
choose_hit() { echo fixture; }
press_line() { echo clicked; }
click_text fixture
''')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'clicked')

    def test_changed_window_ends_click_check_without_sleep(self):
        result = self.run_shell("""
touch "$STATE/pre.png" "$STATE/pre-sig"
BIN=echo
sleep() { echo unexpected; }
click_effect
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, '')

    def test_quiet_click_does_not_wait_or_capture_result(self):
        result = self.run_shell('''
QUIET=1
touch "$STATE/pre.png"
sleep() { echo unexpected; return 99; }
capture() { echo unexpected; return 99; }
click_effect
[ ! -f "$STATE/pre.png" ]
''')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, '')


class LinuxFlow(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        tree = ast.parse((ROOT / 'linux/desk_linux.py').read_text())
        session = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Session')
        session.body = [n for n in session.body if isinstance(n, ast.FunctionDef) and n.name in ('observe', 'after', 'keywindow', 'result_frame', 'front_region')]
        self.click, self.fusion = Mock(), Mock()
        self.fusion.redact.side_effect = lambda title: title
        self.click.intersect.side_effect = lambda a,b: a
        self.click.input_age.side_effect = click_module().input_age
        self.scope = {'time': time, 'STATE': Path(self.temp.name), 'CLICK': self.click, 'FUSION': self.fusion,
                      'STYLE': {'scanControl': '#0000ff', 'scanText': '#ffff00', 'scanDetection': '#ff00ff'},
                      'DeskError': type('DeskError', (Exception,), {})}
        exec(compile(ast.Module(body=[session], type_ignores=[]), 'desk_linux.py', 'exec'), self.scope)
        self.session = self.scope['Session']()
        self.window = {'id': 1, 'pid': 2, 'box': [0, 0, 100, 100], 'epoch': 'fixture', 'app': 'Fixture', 'title': 'Test'}
        self.elements = [{'box': [10, 10, 20, 20], 'kind': 'button', 'name': 'OK', 'state': '', 'src': ['A']}]
        s = self.session
        s.dialogs = ()
        s.captured_view = None
        s.check_outside = Mock(side_effect=lambda *args, frame: frame)
        s.input_controls = Mock(return_value=[])
        s.quiet = False
        s.current = Mock(return_value=self.window)
        s.capture = Mock(return_value=(Path(self.temp.name) / 'result.png', [0, 0, 100, 100]))
        s.recognize = Mock(return_value=(self.elements, [{'focused': True}]))
        s.accessibility = Mock(return_value=[])
        s.idle = Mock()
        s.marks = Mock()
        s.backend = SimpleNamespace(region=[0, 0, 100, 100])
        s.place_marks = Mock()

    def test_final_capture_is_recognized_once_and_reusable(self):
        output = self.session.after(self.window)
        self.session.capture.assert_called_once_with(self.window["box"])
        self.session.recognize.assert_called_once()
        self.session.accessibility.assert_not_called()
        self.session.idle.assert_not_called()
        self.assertIs(self.session.observation['elements'], self.elements)
        self.assertIn('OK', output)
        self.assertIn('-marked.png', output)
        self.fusion.draw_marks.assert_called_once()
        self.fusion.redact.assert_called_once_with(self.window['title'])
        self.assertIs(self.fusion.draw_marks.call_args.kwargs["rows"], self.fusion.ocr_rows.return_value)
        self.session.marks.scan.assert_called_once()

    def test_result_tells_input_age(self):
        self.assertRegex(self.session.after(self.window), r'입력 0\.\d초 뒤 화면\)$')
        s = self.session
        s.backend.stream = True
        def moving(frame, check):
            s.changing = True
            return frame
        s.settled, s.pump = Mock(side_effect=moving), Mock()
        self.assertIn('아직 바뀌는 중', s.after(self.window, acted=time.monotonic()-2))
        self.assertIn('입력 2.', s.after(self.window, acted=time.monotonic()-2))

    def test_navigation_during_ocr_replaces_unpublished_result(self):
        updated=dict(self.window,title="New page")
        self.session.current.side_effect=[self.window]*3+[updated]*3
        self.session.recognize.side_effect=[([],[]),(self.elements,[])]
        output=self.session.after(self.window)
        self.assertIn("New page",output)
        self.assertIn("OK",output)
        self.assertEqual(self.session.capture.call_count,2)
        self.click.observe.assert_called_once()

    def test_navigation_retry_keeps_requested_region(self):
        s = self.session
        updated = dict(self.window, title="Next")
        region = [20, 30, 60, 40]
        s.current.side_effect = [self.window, updated, updated, updated]
        s.capture.return_value = (Path(self.temp.name) / "next.png", region)
        output = s.observe(frame=(Path(self.temp.name) / "prior.png", region, self.window), region=region)
        s.capture.assert_called_once_with(region)
        self.assertIn("Next", output)
        self.click.observe.assert_called_once()

    def test_continuous_navigation_publishes_no_stale_page(self):
        updated=dict(self.window,title="New page")
        self.session.current.side_effect=[self.window]*3+[updated]*2+[self.window]
        with self.assertRaises(self.scope["DeskError"]):self.session.after(self.window)
        self.click.observe.assert_not_called()

    def test_quiet_action_has_no_capture_or_recognition(self):
        self.session.quiet = True
        self.assertEqual(self.session.after(self.window), '입력 완료')
        self.session.capture.assert_not_called()
        self.session.recognize.assert_not_called()
        self.assertIsNone(self.session.observation)

    def test_quiet_input_never_adopts_new_dialog_or_popup(self):
        s = self.session
        s.quiet = True
        for change in (dict(id=3), dict(popups=[{"id": 4}])):
            s.current.return_value = dict(self.window, **change)
            with self.assertRaises(self.scope['DeskError']):
                s.after(self.window)
            s.input_controls.assert_not_called()

    def test_user_intervention_during_capture_is_refused(self):
        self.session.current.side_effect = [self.window, {**self.window, 'epoch': 'changed'}]
        with self.assertRaises(self.scope['DeskError']):
            self.session.after(self.window)
        self.session.recognize.assert_not_called()

    def test_window_change_during_capture_is_refused(self):
        self.session.current.side_effect = [self.window, {**self.window, 'id': 5}]
        with self.assertRaises(self.scope['DeskError']):
            self.session.after(self.window)
        self.session.recognize.assert_not_called()


class WindowsFlow(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('windows_flow', ROOT / 'windows/desk_windows.py')
        self.win = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.win)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.win.STATE = Path(self.temp.name)
        self.win.CLICK = Mock()
        self.window = {'app': 'Fixture', 'title': 'Test'}

    def test_mismatched_capture_and_accessibility_omit_all_output(self):
        w = self.win
        target = dict(hwnd=10, pid=12, box=[0,0,640,480])
        def native(cmd, *args, **kwargs):
            if cmd == "observe":
                return dict(window=target, box=target["box"])
            if cmd == "uia":
                return dict(window=dict(target, hwnd=11), partial=False)
            self.fail(cmd)
        with patch.multiple(w, native=native, wait_idle=Mock(), ocr=Mock(return_value=[]),
                            detector=Mock(return_value=""), show_scan=Mock()):
            with self.assertRaises(w.DeskError) as error:
                w.snapshot()
            self.assertEqual(error.exception.code, 6)
            w.CLICK.observe.assert_not_called()
            w.show_scan.assert_not_called()

    def test_no_foreground_is_distinct_from_protected_desktop(self):
        w = self.win
        for desktop, code in [(True, 6), (False, 2)]:
            with patch.object(w, "native", return_value=dict(desktop=desktop, hwnd=0)):
                with self.assertRaises(w.DeskError) as error:
                    w.window()
                self.assertEqual(error.exception.code, code)

    def test_quiet_sequence_skips_result_capture_processing(self):
        w = self.win
        result = dict(closed=False, after=self.window, quiet=True)
        with patch.multiple(w, QUIET=True, wait_idle=Mock(), log=Mock(), load=Mock(return_value=dict(window=self.window)),
                            blocked_host=Mock(), native=Mock(return_value=result), remember=Mock(),
                            image_changes=Mock(), snapshot=Mock()):
            w.CLICK.input_epoch.return_value = "a"
            w.action("sequence", [{"kind": "key", "args": ["ctrl+l"]}])
            w.remember.assert_called_once_with(self.window)
            w.image_changes.assert_not_called()
            w.snapshot.assert_not_called()

    def test_background_through_window_frame_is_not_a_change(self):
        from PIL import Image
        before, after = self.win.STATE / "before.png", self.win.STATE / "after.png"
        box = [0, 0, 100, 80]
        Image.new("RGB", (100, 80), "white").save(before)
        for point, expected in [((99, 40), False), ((50, 1), False), ((5, 5), False), ((50, 40), True), ((3, 40), True)]:
            with self.subTest(point=point):
                image = Image.new("RGB", (100, 80), "white")
                image.putpixel(point, (0, 0, 0))
                image.save(after)
                self.assertEqual(self.win.image_changes(before, after, box), (expected, expected))

    def test_sequence_interruption_never_replays_input(self):
        w = self.win
        for code, epoch, hwnd in [(6, "a", 1), (6, "b", 1), (6, "a", 2), (3, "a", 1)]:
            with self.subTest(code=code, epoch=epoch, hwnd=hwnd):
                target = dict(hwnd=1, pid=99, box=[0,0,100,100])
                w.save("expect.json", dict(window=target, inputEpoch="a"))
                w.CLICK.input_epoch.return_value = epoch
                with patch.multiple(w, wait_idle=Mock(), blocked_host=Mock(), snapshot=Mock(),
                                    native=Mock(side_effect=w.DeskError(code,"test")),
                                    window=Mock(return_value=dict(target, hwnd=hwnd))):
                    with self.assertRaises(w.DeskError) as error:
                        w.action("sequence", [{"kind":"key","args":["tab"]}])
                    self.assertEqual(error.exception.code, code)
                    w.native.assert_called_once()
                    if code == 6 and epoch == "a" and hwnd == 1:
                        w.snapshot.assert_called_once_with(use_detector=False, expected=(w.signature(target),"a"))
                    else:
                        w.snapshot.assert_not_called()
                    if code == 6:
                        self.assertFalse((w.STATE/"expect.json").exists())

    def test_existing_window_is_ready_when_native_activation_returns(self):
        w = self.win
        with patch.multiple(w, build=Mock(), ensure_session=Mock(), wait_idle=Mock(),
                            log=Mock(), native=Mock(), snapshot=Mock(), time=Mock()):
            w.dispatch('open', ['--hwnd', '12'])
            w.native.assert_called_once_with('activate', '12')
            w.time.sleep.assert_not_called()
            w.snapshot.assert_called_once()

    def test_final_recognition_uses_native_result_capture(self):
        w = self.win
        result = {'closed': False, 'after': self.window, 'preBox': [0, 0, 100, 100], 'postBox': [0, 0, 100, 100], 'editBox': None}
        with patch.multiple(w, wait_idle=Mock(), load=Mock(return_value={'window': self.window, 'inputEpoch': 'fixture'}),
                            blocked_host=Mock(), log=Mock(), native=Mock(return_value=result), remember=Mock(),
                            image_changes=Mock(return_value=(True, True)), snapshot=Mock()):
            w.CLICK.input_age.side_effect = click_module().input_age
            with patch('builtins.print') as shown:
                w.action('key', ['return'])
            self.assertIn('입력 직후 화면', shown.call_args.args[0])
            w.snapshot.assert_called_once_with(frame=(w.STATE / 'post.png', result['postBox'], self.window, 'fixture'))

    def test_name_click_never_silently_recognizes_again(self):
        w = self.win
        for valid in (True, False):
            with self.subTest(valid=valid):
                cached = {'window': self.window, 'elements': []} if valid else None
                def load(name):
                    return {'expect.json': {'window': self.window}, 'elements.json': cached,
                            'observation.json': {'inputEpoch': 'fixture'}}.get(name)
                w.CLICK.input_epoch.return_value = 'fixture'
                with patch.multiple(w, build=Mock(), ensure_session=Mock(), wait_idle=Mock(), blocked_host=Mock(),
                                    load=Mock(side_effect=load), signature=Mock(return_value=1), snapshot=Mock()):
                    with self.assertRaises(w.DeskError) as error:
                        w.dispatch('click-text', ['Missing'])
                    self.assertEqual(error.exception.code, 1 if valid else 6)
                    w.snapshot.assert_not_called()


if __name__ == '__main__':
    unittest.main()
