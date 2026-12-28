"""Shared navigation rules and the macOS/Windows adapters, without a display or injected input."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

try:
    from PIL import Image
except ImportError as error:
    raise unittest.SkipTest(f"Pillow 필요: {error}")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import desk_navigate as nav
import macos_navigate as mac

BOX = [0, 0, 400, 300]
STEPS = [dict(click="One", expect="Two"), dict(click="Two", expect="Three")]


def control(name, x=10, role="AXButton", enabled=True, box=None):
    return dict(name=name, role=role, box=box or [x, 10, 20, 20], enabled=enabled)


class Rules(unittest.TestCase):
    def refused(self, code, call, *args):
        with self.assertRaises(nav.Refused) as error:
            call(*args)
        self.assertEqual(error.exception.code, code)

    def test_whole_plan_is_checked_first(self):
        good = dict(steps=STEPS, stopOn=["Login"])
        self.assertEqual(nav.plan([json.dumps(good)]), (STEPS, {"Login"}))
        for bad in (dict(steps=[]), dict(steps=STEPS * 5), dict(steps=STEPS, force=True),
                    dict(steps=[dict(click="A", expect="A")]), dict(steps=STEPS, stopOn=["Two"]),
                    dict(steps=[dict(click="A*", expect="B")])):
            self.refused(2, nav.plan, [json.dumps(bad)])
        self.refused(2, nav.plan, ["{"])

    def test_target_is_unique_enabled_and_navigational(self):
        step = STEPS[0]
        self.assertEqual(nav.target([control("One")], step, None)["name"], "One")
        for controls in ([], [control("One"), control("One", 90)], [control("One", enabled=False)],
                         [control("One", role="AXCheckBox")], [control("One"), control("Two", 90)],
                         [control("One", box=[0, 0, 100, 100]), control("Other", box=[40, 40, 20, 20])]):
            self.refused(6, nav.target, controls, step, None)

    def test_layers_merge_but_ambiguity_stays(self):
        row, cell = control("A", role="AXRow", box=[0, 0, 100, 20]), control("A", role="AXCell", box=[2, 2, 50, 16])
        self.assertEqual(nav.distinct([row, cell]), [cell])
        for pair in ([control("A"), control("A", 90)], [control("A"), control("A")],
                     [row, control("A", role="AXCheckBox", box=[2, 2, 10, 10])]):
            self.assertEqual(nav.distinct(pair), pair)

    def test_stop_and_popup_are_refused(self):
        self.refused(6, nav.check, nav.View([control("Login")]), {"Login"})
        self.refused(6, nav.check, nav.View([], blocked=True), set())
        self.refused(6, nav.check, nav.View([], incomplete=True), set())
        nav.check(nav.View([], incomplete=True), set(), True)


class Screen:
    """A pretend app of three pages; the fake platform below shows and presses it."""
    def __init__(self):
        self.page, self.presses, self.stuck, self.dialog = 0, [], False, False

    @property
    def shown(self):
        return control(["One", "Two", "Three"][self.page], 10 + 50 * self.page)

    def press(self, x, y):
        self.presses.append((x, y))
        if not self.stuck:
            self.page += 1

    def picture(self, path):
        image = Image.new("RGB", (BOX[2], BOX[3]), "white")
        image.paste((40 * self.page, 90, 160), (self.shown["box"][0], 10, self.shown["box"][0] + 20, 30))
        image.save(path)


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = Path(temp.name)
        self.screen = Screen()


class MacRoute(Base):
    def setUp(self):
        super().setUp()
        self.real = subprocess.run
        p = patch.object(mac.subprocess, "run", side_effect=self.run_tool)
        p.start()
        self.addCleanup(p.stop)
        self.motion, self.window = "still", "0,0,400,300\tApp\t7:9"
        first = self.state / "first.png"
        self.screen.picture(first)
        mac.CLICK.observe(self.state, first, BOX, self.window, [])

    def run_tool(self, args, **_):
        out, name = "", args[1] if args[0] == "helper" else args[0]
        if name == "window":
            out = self.window
        elif name == "size":
            out = "400 300"
        elif name == "ax":
            c = self.screen.shown
            out = "\t".join([",".join(map(str, c["box"])), c["role"], c["name"], ""])
        elif name == "blockers":
            out = "대화상자\tSure?\t0,0,50,50" if self.screen.dialog else ""
        elif name == "click-bind":
            out = json.dumps(self.screen.shown)
        elif name == "guarded-press":
            plan = json.loads((self.state / "click-plan.json").read_text())
            self.assertEqual(plan["point"], [int(args[2]), int(args[3])])
            self.screen.press(int(args[2]), int(args[3]))
        elif name == "settle":
            self.screen.picture(args[2])
            out = "200\t" + self.motion + "\t\t\t"
        elif name.endswith("screencapture"):
            self.screen.picture(args[-1])
        else:
            self.fail(name)
        return Mock(stdout=out, stderr="", returncode=0)

    def go(self, stops=()):
        return nav.run(STEPS, set(stops), mac.Mac(self.state, "helper"))

    def test_fresh_target_each_step(self):
        self.assertEqual(self.go(), 2)
        self.assertEqual(self.screen.presses, [(20, 20), (70, 20)])
        self.assertTrue((self.state / "acted").exists())

    def test_never_repeats_an_ineffective_click(self):
        self.screen.stuck = True
        with patch.object(nav, "WAIT", .1), self.assertRaises(nav.Refused) as error:
            self.go()
        self.assertEqual((error.exception.code, len(self.screen.presses)), (6, 1))

    def test_refuses_before_any_input(self):
        def dialog(): self.screen.dialog = True
        def moved(): self.window = "9,9,400,300\tApp\t7:9"
        def touched(): (self.state / "user-input").write_text("x")
        for change in (dialog, moved, touched):
            with self.subTest(change.__name__):
                self.setUp()
                change()
                with self.assertRaises(nav.Refused) as error:
                    self.go()
                self.assertEqual((error.exception.code, self.screen.presses), (6, []))

    def test_changed_picture_or_partial_view_refuses(self):
        for region in (BOX, [0, 0, 200, 200]):
            Image.new("RGB", tuple(region[2:]), "red").save(self.state / "other.png")
            mac.CLICK.observe(self.state, self.state / "other.png", region, self.window, [])
            with self.assertRaises(nav.Refused):
                self.go()
            self.assertEqual(self.screen.presses, [])

    def test_stop_keeps_its_code(self):
        (self.state / "stopped").touch()
        with self.assertRaises(nav.Refused) as error:
            self.go()
        self.assertEqual((error.exception.code, self.screen.presses), (3, []))

    def test_unsettled_screen_ends_the_route(self):
        self.motion = "changing"
        with self.assertRaises(nav.Refused):
            self.go()
        self.assertEqual(len(self.screen.presses), 1)

    def test_final_recognition_must_show_destination(self):
        (self.state / "see-block.txt").write_text("")
        (self.state / "see-ax.err").write_text("")
        (self.state / "see-ax.txt").write_text("60,10,20,20\tAXButton\tThree\t\n")
        mac.final(self.state, STEPS, set())
        (self.state / "see-ax.txt").write_text("60,10,20,20\tAXButton\tTwo\t\n")
        with self.assertRaises(nav.Refused):
            mac.final(self.state, STEPS, set())


class WindowsRoute(Base):
    def setUp(self):
        super().setUp()
        spec = importlib.util.spec_from_file_location("windows_navigate", ROOT / "windows/desk_windows.py")
        w = self.w = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(w)
        w.STATE, w.QUIET = self.state, False
        self.window = dict(hwnd=7, pid=9, box=BOX, app="App", title="t", focus=1, desktop=True)
        first = self.state / "first.png"
        self.screen.picture(first)
        w.CLICK.observe(self.state, first, BOX, self.window, epoch="")
        w.remember(self.window)
        w.wait_idle = w.log = w.check_stop = Mock()
        w.host_window = Mock(return_value=False)
        w.screen_box = Mock(return_value=BOX)
        w.window = Mock(side_effect=lambda: self.window)
        w.native = Mock(side_effect=self.native)
        w.action = Mock(side_effect=self.action)
        w.snapshot = Mock()
        self.password = False

    def native(self, command, *args, **_):
        if command == "observe":
            self.screen.picture(args[0])
            return dict(window=self.window, box=BOX)
        self.assertEqual(command, "uia")
        c = self.screen.shown
        rows = [dict(box=c["box"], role="Button", name=c["name"], state="", id="1", password=False)]
        if self.password:
            rows.append(dict(box=[0, 200, 50, 20], role="Edit", name="", state="", id="2", password=True))
        return dict(window=self.window, elements=rows, partial=False)

    def action(self, kind, point, box, observed_box):
        self.assertTrue(self.w.QUIET)
        self.w.CLICK.prepare(self.state, point, self.window, observed_box)  # the evidence of this very step
        self.screen.press(*point)
        self.w.CLICK.invalidate(self.state)
        raise self.w.DeskError(5, "no change yet")

    def go(self):
        self.w.navigate([json.dumps(dict(steps=STEPS))])

    def test_route_and_one_recognition(self):
        self.go()
        self.assertEqual(self.screen.presses, [(20, 20), (70, 20)])
        self.w.snapshot.assert_called_once()
        self.assertFalse(self.w.QUIET)

    def test_password_field_or_other_window_refuses(self):
        self.password = True
        with self.assertRaises(self.w.DeskError) as error:
            self.go()
        self.assertEqual((error.exception.code, self.screen.presses), (6, []))
        self.assertFalse((self.state / "expect.json").exists())

    def test_quiet_is_refused(self):
        self.w.QUIET = True
        with self.assertRaises(self.w.DeskError) as error:
            self.go()
        self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
