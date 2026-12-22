"""Stop-panel regression checks without starting a desktop control session."""
import ast
from desk_linux import DeskError,STOP,timed
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,call


class StopPanelTests(unittest.TestCase):
    def setUp(self):
        source=Path(__file__).with_name("desk_linux.py")
        tree=ast.parse(source.read_text())
        session=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=="Session")
        methods=[node for node in session.body if isinstance(node,ast.FunctionDef) and node.name in {"stop","tick","hide_stopped","capture"}]
        subset=ast.Module(body=[ast.ClassDef(name="Session",bases=[],keywords=[],body=methods,decorator_list=[])],type_ignores=[])
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.state=Path(self.temp.name)
        namespace={"DeskError":DeskError,"timed":timed,"STOP":STOP,"STATE":self.state,"CLICK":Mock(),"time":Mock(),"STYLE":{"height":64,"bottomMargin":12}}
        exec(compile(ast.fix_missing_locations(subset),str(source),"exec"),namespace)
        self.session=namespace["Session"]()
        s=self.session;s.observation=None;s.phases={}
        s.panel=Mock();s.marks=SimpleNamespace(target=True,elements=[1],ripple=True,hide=Mock())
        s.backend=Mock();s.active=True;s.show_message=Mock();s.pump=Mock();s.place_panel=Mock();s.popup_pending=False
        s.backend.snapshot.return_value={"popups":False}

    def test_button_stop_hides_and_preserves_stop(self):
        s=self.session;s.stop()
        self.assertTrue((self.state/"stopped").exists())
        s.panel.hide.assert_called_once();s.marks.hide.assert_called_once()
        self.assertIsNone(s.marks.target);self.assertEqual(s.marks.elements,[])

    def test_physical_stop_hides_on_tick(self):
        (self.state/"stopped").write_text("physical ESC")
        self.session.tick()
        self.session.panel.hide.assert_called_once()
        self.session.backend.heartbeat.assert_not_called()
        self.session.backend.close_stream.assert_called_once()
        self.assertTrue((self.state/"stopped").exists())

    def test_stream_clears_overlays_in_place_and_restores_on_error(self):
        s=self.session
        s.backend.stream=True
        s.marks.update=Mock()
        s.panel_opacity=Mock()
        s.backend.capture.side_effect=RuntimeError("capture failed")
        with self.assertRaises(RuntimeError):s.capture()
        s.panel.hide.assert_not_called()
        s.marks.update.assert_called_once()
        self.assertFalse(s.marks.hidden_for_capture)
        self.assertEqual(s.panel_opacity.setOpacity.call_args_list,[call(0),call(1)])

    def test_stream_popup_keeps_stop_panel_visible(self):
        s=self.session
        s.backend.stream=True
        s.popup_pending=True
        s.marks.update=Mock()
        s.panel_opacity=Mock()
        s.backend.capture.side_effect=RuntimeError("capture failed")
        with self.assertRaises(RuntimeError):s.capture()
        s.panel_opacity.setOpacity.assert_not_called()
        s.panel.hide.assert_not_called()

    def test_short_path_requires_no_marks_and_both_crops_above_panel(self):
        s=self.session
        s.backend.stream=True
        s.panel_opacity=s.marks.update=Mock()
        s.layer=True
        s.app=Mock()
        screen=s.app.primaryScreen.return_value.geometry.return_value
        screen.y.return_value=0
        screen.height.return_value=600
        s.backend.capture.side_effect=RuntimeError("capture failed")
        high,low=[10,10,80,80],[10,500,80,80]
        for marks,window,region,delay in ((False,high,high,.07),(True,high,high,.22),
                                         (False,high,low,.22),(False,low,high,.22),
                                         (False,high,None,.22)):
            s.backend.snapshot.return_value={"box":window}
            s.marks.isVisible=Mock(return_value=marks)
            s.pump.reset_mock()
            with self.assertRaises(RuntimeError):s.capture(region)
            s.pump.assert_called_once_with(delay)

    def test_capture_finally_cannot_reshow_stopped_panel(self):
        def stop_during_capture():
            (self.state/"stopped").write_text("physical ESC")
            raise RuntimeError("capture interrupted")
        self.session.backend.capture.side_effect=stop_during_capture
        with self.assertRaises(DeskError) as error:self.session.capture()
        self.assertEqual(error.exception.code,3)
        self.session.panel.show.assert_not_called()
        self.assertTrue((self.state/"stopped").exists())


if __name__=="__main__":unittest.main()
