"""Session-scoped visual link paths, with no display or real input."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock,patch
from PIL import Image
import desk_linux as desk


class LinkTests(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        state=patch.object(desk,"STATE",self.root)
        state.start()
        self.addCleanup(state.stop)
        (self.root/"user-input").write_text("0")
        s=self.s=object.__new__(desk.Session)
        self.bounds=[0,0,100,80]
        self.window=dict(id="7",pid=1,box=self.bounds,epoch="0")
        s.links={}
        s.quiet=False
        s.current=Mock(return_value=self.window)
        s.show_message=Mock()
        s.input_controls=Mock(return_value=[])
        s.front_region=Mock(return_value=self.bounds)
        s.baseline=s.captured_view=True
        self.frames=[]
        for i,name in enumerate(("first","middle","last")):
            path=self.root/(name+".png")
            Image.new("RGB",(100,80),(100,i,80)).save(path)
            self.frames.append((path,self.bounds,self.window))
            s.observation=self.view(i)
            s.link_mark([name,"--confirmed","1"] if i<2 else [name])
        s.expected=self.window
        s.observation=self.view(0)
        s.result_frame=Mock(side_effect=self.frames)
        s.click=Mock(side_effect=lambda x,y,requested,verify:verify([]))
        def observe(frame):
            s.observation=self.view(2)
            return "masked result"
        s.observe=Mock(side_effect=observe)
        self.route=["first","middle","last"]

    def view(self,i):
        item=dict(kind="글자",src=["O"],name="Link",box=[10+20*i,20,10,10])
        return dict(window=self.window,region=self.bounds,image=str(self.frames[i][0]),
                    elements=[item],bindings=[])

    def test_only_final_screen_is_recognized(self):
        result=self.s.link_run(self.route)
        self.assertIn("masked result",result)
        self.assertEqual([c.args for c in self.s.click.call_args_list],[(15,25),(35,25)])
        self.s.observe.assert_called_once_with(frame=self.frames[-1])
        self.assertFalse(self.s.quiet)

    def test_changed_pixel_blocks_first_click(self):
        path=self.frames[0][0]
        with Image.open(path) as im:
            im.putpixel((99,79),(0,0,0))
            im.save(path)
        with self.assertRaises(desk.DeskError) as error:self.s.link_run(self.route)
        self.assertEqual(error.exception.code,6)
        self.s.click.assert_not_called()
        self.assertIsNone(self.s.expected)

    def test_wrong_intermediate_frame_no_second_click(self):
        self.s.result_frame.side_effect=[self.frames[0],self.frames[2]]
        with patch.object(desk.time,"monotonic",side_effect=[0,1,7]):
            with self.assertRaises(desk.DeskError):self.s.link_run(self.route)
        self.s.click.assert_called_once()
        self.s.observe.assert_not_called()

    def test_unknown_or_missing_link_rejected_before_start(self):
        for route in (["first","unknown"],["first","last","middle"],["first","first"]):
            with self.assertRaises(desk.DeskError):self.s.link_run(route)
        self.s.click.assert_not_called()

    def test_modal_popup_and_active_controls_block(self):
        for popup,dialogs,controls in (([1],[],[]),([],["dialog"],[]),([],[],[{}])):
            with self.assertRaises(desk.DeskError):
                self.s.dialogs=dialogs
                self.s.link_guard({"popups":popup},controls)

    def test_no_partial_or_masked_registration(self):
        self.s.partial=self.bounds
        with self.assertRaises(desk.DeskError):self.s.link_mark(["bad","--confirmed","1"])
        self.s.partial=None
        self.s.observation["elements"][0]["name"]="******"
        with self.assertRaises(desk.DeskError):self.s.link_mark(["bad","--confirmed","1"])
        self.assertNotIn("bad",self.s.links)

    def test_stop_does_not_resume(self):
        self.s.result_frame.side_effect=[self.frames[0],desk.DeskError(3,"stop")]
        with self.assertRaises(desk.DeskError) as error:self.s.link_run(self.route)
        self.assertEqual(error.exception.code,3)
        self.s.click.assert_called_once()

    def test_wrong_window_or_geometry(self):
        self.s.current.return_value=dict(self.window,id="8")
        with self.assertRaises(desk.DeskError):self.s.link_run(self.route)
        self.s.click.assert_not_called()
        self.s.current.return_value=self.window
        self.s.result_frame.side_effect=[(self.frames[0][0],[10,0,100,80],self.window)]
        with self.assertRaises(desk.DeskError):self.s.link_run(self.route)
        self.s.click.assert_not_called()


if __name__=="__main__":unittest.main()
