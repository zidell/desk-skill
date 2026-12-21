"""Guarded navigation, without a display or injected system events."""
import json
import unittest
from unittest.mock import Mock,patch
import desk_linux as desk


def button(name,x=10):
    return dict(name=name,id=name,role="AXButton",box=[x,10,20,20],enabled=True)


class NavigationTests(unittest.TestCase):
    def setUp(self):
        s=self.s=object.__new__(desk.Session)
        self.window=dict(id="id",pid=12,box=[0,0,400,300],epoch="0")
        s.current=Mock(return_value=self.window)
        s.backend=Mock(region=self.window["box"],stream=False)
        s.show_message=Mock()
        s.quiet=False
        s.baseline=s.captured_view=True
        s.observation=dict(window=self.window,region=self.window["box"],bindings=[button("One")])
        self.steps=[dict(click="One",expect="Two"),dict(click="Two",expect="Three")]
        self.page=0
        def controls(window):
            return [button(["One","Two","Three"][self.page],10+50*self.page)]
        def click(x,y,requested,verify):
            verify(controls(self.window))
            self.assertTrue(s.quiet)
            self.page+=1
            s.observation=None
        s.click=Mock(side_effect=click)
        s.input_controls=Mock(side_effect=controls)
        s.result_frame=Mock(return_value=("frame",[0,0,400,300],self.window))
        def observe(frame):
            s.observation=dict(bindings=controls(self.window))
            return "final"
        s.observe=Mock(side_effect=observe)
        for name in ("observe","invalidate"):
            p=patch.object(desk.CLICK,name)
            p.start()
            self.addCleanup(p.stop)

    def execute(self,**kwargs):
        return self.s.navigate([json.dumps(dict(steps=self.steps,**kwargs))])

    def test_fresh_coordinates_and_single_final_recognition(self):
        self.assertIn("final",self.execute())
        self.assertEqual([c.args for c in self.s.click.call_args_list],[(20,20),(70,20)])
        self.s.observe.assert_called_once()
        desk.CLICK.observe.assert_called_once()
        self.assertFalse(self.s.quiet)

    def test_invalid_tail_cannot_execute_first_click(self):
        for tail in (dict(click="Two",expect="Two"),dict(click="Two",expect="Three",force=True),{},None):
            self.steps[-1]=tail
            with self.assertRaises(desk.DeskError) as err:self.execute()
            self.assertEqual(err.exception.code,2)
        self.s.click.assert_not_called()

    def test_ambiguous_disabled_stale_and_ocr_only(self):
        for targets in ([button("One"),button("One")],[dict(button("One"),enabled=False)],
                        [button("One"),button("Two")],[],[dict(button("One"),role="AXTextField")]):
            with self.assertRaises(desk.DeskError):
                self.s.navigation_target(targets,self.steps[0],None)

    def test_modal_and_explicit_stop_override_expected_result(self):
        s=self.s
        s.input_controls.side_effect=lambda w:[button("Two"),button("Stop",90)]
        with self.assertRaises(desk.DeskError) as err:self.execute(stopOn=["Stop"])
        self.assertEqual(err.exception.code,6)
        s.click.assert_called_once()
        self.assertIsNone(s.observation)
        s.dialogs=["modal"]
        with self.assertRaises(desk.DeskError):s.navigation_check(self.window,[],set(),waiting=True)

    def test_no_replay_on_expired_wait(self):
        self.s.input_controls.side_effect=lambda w:[]
        with patch.object(desk.time,"monotonic",side_effect=[0,4]):
            with self.assertRaisesRegex(desk.DeskError,"예상한 화면"):self.execute()
        self.s.click.assert_called_once()

    def test_stop_is_propagated_immediately(self):
        self.s.input_controls.side_effect=desk.DeskError(3,"stop")
        with self.assertRaises(desk.DeskError) as err:self.execute()
        self.assertEqual(err.exception.code,3)
        self.s.click.assert_called_once()
        self.s.observe.assert_not_called()

    def test_replaced_target_during_approach(self):
        def approach(x,y,requested,verify):
            verify([dict(button("One"),id="replacement")])
        self.s.click.side_effect=approach
        with self.assertRaisesRegex(desk.DeskError,"이동 대상"):self.execute()
        self.s.result_frame.assert_not_called()

    def test_incomplete_controls_only_allowed_while_waiting(self):
        self.s.access_incomplete=True
        self.s.navigation_check(self.window,[],set(),waiting=True)
        with self.assertRaises(desk.DeskError):self.execute()
        self.s.click.assert_not_called()


if __name__=="__main__":unittest.main()
