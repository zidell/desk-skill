"""Bounded visual search and recovery without a desktop."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
import desk_linux as desk


class SearchTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        state=patch.object(desk,"STATE",Path(temp.name))
        state.start()
        self.addCleanup(state.stop)
        s=self.s=object.__new__(desk.Session)
        s.backend=Mock(region=[0,0,300,200])
        s.expected=dict(title="Tutorial",box=s.backend.region)
        s.current=Mock(return_value=s.expected)
        s.dialogs=()
        for method in ("check","show_message","idle","move","pump","input_controls","click"):
            setattr(s,method,Mock())
        self.args=["seek","List example","100","80"]
        self.pages=["intro","List   Example"]
        def capture(window,check):
            path=desk.STATE/"view.png"
            path.write_text(self.pages[s.backend.scroll.call_count])
            return path,s.backend.region,check()
        s.result_frame=Mock(side_effect=capture)
        def observe(frame):
            path,region,_=frame
            s.observation=dict(image=str(path),region=region,elements=[dict(name=path.read_text())])
            return "masked view"
        s.observe=Mock(side_effect=observe)

    def test_initial_match(self):
        self.pages.reverse()
        result=self.s.command_result(self.args)
        self.assertIn("스크롤 0회 · 일치 번호 1",result["output"])
        self.s.backend.scroll.assert_not_called()
        self.s.click.assert_not_called()

    def test_probe_cannot_publish_partial_results(self):
        self.pages=["intro","middle","List example"]
        self.s.captured_view=None
        self.s.seek_miss=Mock(side_effect=[True,False])
        result=self.s.command_result(["seek","--fast",*self.args[1:]])
        self.assertIn("스크롤 2회",result["output"])
        self.assertEqual(self.s.observe.call_count,2)
        self.assertEqual(self.s.seek_miss.call_count,2)
        self.s.click.assert_not_called()

    def test_limit_always_reads_full_view(self):
        self.s.captured_view=None
        self.s.seek_miss=Mock(return_value=True)
        result=self.s.command_result(["seek","--fast",*self.args[1:],"1"])
        self.assertEqual(result["code"],0)
        self.assertEqual(self.s.observe.call_count,2)
        self.s.seek_miss.assert_not_called()

    def test_next_page(self):
        result=self.s.command_result(self.args)
        self.assertIn("스크롤 1회 · 일치 번호 1",result["output"])
        self.s.backend.scroll.assert_called_once_with(0,5,self.s.expected)
        self.s.click.assert_not_called()

    def test_repeated_page(self):
        self.pages[1]="intro"
        result=self.s.command_result(self.args+["--up"])
        self.s.backend.scroll.assert_called_once_with(0,-5,self.s.expected)
        self.assertEqual(result["code"],1)
        self.assertIn("같은 화면 반복",result["output"])
        self.assertIn("masked view",result["output"])

    def test_limit(self):
        self.pages[1]="other"
        result=self.s.command_result(self.args+["1"])
        self.assertIn("횟수 도달",result["output"])
        self.assertTrue(result["review"])
        self.s.backend.scroll.assert_called_once()

    def test_invalid(self):
        for args in (self.args+["9"],self.args+["0"],self.args[:-1]+["nan"],self.args[:-1]+["250"]):
            with self.assertRaises(desk.DeskError) as error:self.s.command_result(args)
            self.assertEqual(error.exception.code,2)
        self.s.observe.assert_not_called()

    def test_dialog(self):
        self.s.dialogs=("Password",)
        self.assertEqual(self.s.command_result(self.args)["code"],6)
        self.s.backend.scroll.assert_not_called()

    def test_changed_pixels(self):
        self.s.link_signature=Mock(side_effect=["page","overlay"])
        self.assertEqual(self.s.command_result(self.args)["code"],6)
        self.s.backend.scroll.assert_not_called()

    def test_changed_window_no_review(self):
        self.s.current.side_effect=desk.DeskError(6,"changed")
        with self.assertRaises(desk.DeskError):self.s.command_result(self.args)
        self.s.observe.assert_not_called()

    def test_stop_or_partial_no_review(self):
        for code in (3,6):
            self.s.partial=None if code==3 else [1,2,3,4]
            self.s.dispatch=Mock(side_effect=desk.DeskError(code,"cancel"))
            with self.assertRaises(desk.DeskError) as error:self.s.command_result(["sequence"])
            self.assertEqual(error.exception.code,code)
        self.s.observe.assert_not_called()

    def test_failed_plan_once(self):
        for cmd in ("sequence","navigate","link-run"):
            self.s.dispatch=Mock(side_effect=desk.CLICK.StaleClick("changed"))
            result=self.s.command_result([cmd])
            self.s.dispatch.assert_called_once()
            self.assertTrue(result["review"])
            self.assertEqual(result["code"],6)

    def test_mask_failure_discards_view(self):
        self.s.dispatch=Mock(side_effect=desk.DeskError(6,"changed"))
        self.s.observe.side_effect=RuntimeError("private")
        with self.assertRaises(desk.DeskError) as error:self.s.command_result(["navigate"])
        self.assertNotIn("private",str(error.exception))
        self.assertIsNone(self.s.expected)


if __name__=="__main__":unittest.main()
