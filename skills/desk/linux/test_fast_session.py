"""Headless stream, OCR and command tests. No desktop capture or user input."""
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock,call,patch

from PIL import Image
import desk_linux as desk
import ocr_bands
from wayland import ShareNotApproved,Wayland
import wayland


class ActiveWindowTests(unittest.TestCase):
    def setUp(self):
        s=self.s=object.__new__(desk.Session)
        s.check=s.show_message=s.idle=Mock()
        s.backend=Mock(region=[0,0,800,600])
        self.window={"id":"42","box":[100,100,400,300]}
        s.current=Mock(return_value=self.window)
        s.capture=Mock(side_effect=lambda bounds:("image",bounds))
        s.observe=Mock()

    def test_identity_only_and_mismatch_skip_capture(self):
        self.assertEqual(self.s.dispatch(["front","--id","42"]),"활성 창 일치")
        for command in ("front","see","look","find","wait-for"):
            with self.assertRaises(desk.DeskError) as err:
                self.s.dispatch([command]+(["text"] if command in ("find","wait-for") else [])+["--id","99"])
            self.assertEqual(err.exception.code,6)
        self.s.capture.assert_not_called()

    def test_region_clipped_before_capture(self):
        self.s.dispatch(["see","--region","50,80,180,160","--id","42"])
        self.s.capture.assert_called_once_with([100,100,130,140])
        self.s.current.assert_called_with(self.window)

    def test_reject_invalid_requests(self):
        for flags in (["--region","0,0,40,40"],["--region","1,2,3"],["--id"],["--region","x,y,w,h"],
                      ["--id","42","--id","42"],["--region","0,0,100,-1"]):
            with self.assertRaises(desk.DeskError) as err:self.s.dispatch(["see",*flags])
            self.assertEqual(err.exception.code,2)
        self.s.capture.assert_not_called()

    def test_wait_rechecks_identity_each_time(self):
        self.s.observation={"elements":[]}
        self.s.pump=Mock()
        self.s.current.side_effect=[self.window,self.window,dict(self.window,id="43")]
        with self.assertRaises(desk.DeskError) as err:
            self.s.dispatch(["wait-for","title","2","--id","42","--region","110,120,30,40"])
        self.assertEqual(err.exception.code,6)
        self.s.capture.assert_called_once_with([110,120,30,40])


    def test_popup_prevents_region_capture_and_identity_fast_path(self):
        self.window["popups"]=[{"id":"43","box":[400,300,50,50]}]
        for args in (["front","--id","42"],["see","--region","110,110,40,40"]):
            with self.assertRaises(desk.DeskError) as err:self.s.dispatch(args)
            self.assertEqual(err.exception.code,6)
        self.s.capture.assert_not_called()

    def test_partial_ocr_requires_a_stable_surrounding_window(self):
        s=self.s
        transform=(100,100,1.5,1.5)
        old=Image.new("RGB",(600,450),"white")
        new=old.copy()
        region=[110,110,40,40]
        s.captured_view=(s.keywindow(self.window),transform,new)
        with self.assertRaises(desk.DeskError):s.check_outside(self.window,region)
        s.baseline=(s.keywindow(self.window),transform,old)
        new.putpixel((15,15),(0,0,0))
        s.check_outside(self.window,region)
        new.putpixel((75,15),(0,0,0))
        with self.assertRaises(desk.DeskError):s.check_outside(self.window,region)
        s.captured_view=(s.keywindow(dict(self.window,id="different")),transform,old)
        with self.assertRaises(desk.DeskError):s.check_outside(self.window,region)

    def caret_case(self):
        s=self.s
        s.backend.stream=True
        editor=dict(role="AXTextField",focused=True,enabled=True,box=[200,180,80,36],id="field")
        s.input_controls=Mock(return_value=[editor])
        old=Image.new("RGB",(400,300),"white")
        s.baseline=(s.keywindow(self.window),(100,100,1,1),old)
        change=old.copy()
        change.paste("black",(130,90,131,108))
        s.captured_view=(*s.baseline[:2],change)
        def resample(bounds):
            s.captured_view=s.baseline
            return "fresh",bounds
        s.capture.side_effect=resample
        region=[110,110,40,40]
        return lambda:s.check_outside(self.window,region,frame=("old",region))

    def test_caret_requires_new_frame_and_replaces_ocr_input(self):
        check=self.caret_case()
        self.assertEqual(check(),("fresh",[110,110,40,40]))
        self.s.capture.assert_called_once()

    def test_persistent_line_is_not_ignored(self):
        check=self.caret_case()
        self.s.capture.side_effect=lambda bounds:("fresh",bounds)
        with self.assertRaises(desk.DeskError):check()
        self.assertEqual(self.s.capture.call_count,2)

    def test_editor_replaced_during_resample(self):
        check=self.caret_case()
        editor=self.s.input_controls.return_value[0]
        self.s.input_controls.side_effect=[[editor],[dict(editor,id="other")]]
        with self.assertRaises(desk.DeskError):check()

    def test_unfocused_or_unknown_editor_cannot_trigger_retry(self):
        for reason in ("focus","dialog","access","native","extra"):
            check=self.caret_case()
            self.s.dialogs=["dialog"] if reason=="dialog" else []
            self.s.access_incomplete=reason=="access"
            if reason=="focus":self.s.input_controls.return_value[0]["focused"]=False
            if reason=="native":self.s.backend.stream=False
            if reason=="extra":self.s.captured_view[2].putpixel((160,100),(0,0,0))
            with self.assertRaises(desk.DeskError):check()
            self.s.capture.assert_not_called()

    def test_stop_during_resample(self):
        check=self.caret_case()
        self.s.capture.side_effect=desk.DeskError(3,"stop")
        with self.assertRaises(desk.DeskError) as error:check()
        self.assertEqual(error.exception.code,3)


    def test_new_modal_blocks_return_even_without_previous_focus(self):
        s=self.s
        s.expected=self.window
        s.expected_focus=None
        s.warnings=[]
        s.accessibility_worker=Mock()
        s.pump=Mock()
        for role in ("dialog","alert","password text"):
            s.accessibility_worker.request.return_value={"dialogs":[[role,"path"]],"bindings":[],"warnings":[]}
            with self.assertRaises(desk.DeskError) as err:s.key("return")
            self.assertEqual(err.exception.code,6)
        s.backend.chord.assert_not_called()

    def test_partial_guard_survives_quiet_action(self):
        s=self.s
        s.partial=[110,110,40,40]
        s.expected=self.window
        s.observation=None
        with self.assertRaises(desk.DeskError) as err:s.key("return")
        self.assertEqual(err.exception.code,6)
        s.backend.chord.assert_not_called()


class StreamTests(unittest.TestCase):
    def setUp(self):
        try:
            import gi
            gi.require_version("Gst","1.0")
            gi.require_version("GstVideo","1.0")
            from gi.repository import Gst,GstVideo
        except (ImportError,ValueError):
            self.skipTest("GStreamer bindings unavailable")
        Gst.init(None)
        if not all(Gst.ElementFactory.find(n) for n in ("videotestsrc","videoconvert","appsink")):
            self.skipTest("GStreamer test pipeline unavailable")
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        w=self.backend=object.__new__(Wayland)
        w.stream=True
        w.state=Path(folder.name)
        w.sink=w.session=w.pipeline=None
        w.Gst,w.GstVideo=Gst,GstVideo
        w.pump=time.sleep
        w.region=[0,0,320,180]
        self.addCleanup(w.close_stream)

    def test_latest_frame_and_shutdown(self):
        w=self.backend
        w.start_pipeline("videotestsrc is-live=true pattern=snow ! video/x-raw,width=320,height=180,framerate=25/1")
        w.discard_pending()
        first,bounds=w.capture()
        self.assertEqual(bounds,w.region)
        self.assertEqual(first.size,(320,180))
        self.assertNotEqual(first.tobytes(),w.capture()[0].tobytes())
        (w.state/"stopped").touch()
        with self.assertRaises(RuntimeError):w.capture()
        w.close_stream()
        self.assertIsNone(w.sink)
        self.assertIsNone(w.pipeline)

    def test_frozen_stream_cannot_return_a_previous_frame(self):
        w=self.backend
        w.sink=Mock()
        w.sink.get_property.return_value=False
        w.sink.emit.return_value=None
        w.pipeline=Mock()
        w.pipeline.get_bus.return_value.pop_filtered.return_value=None
        with self.assertRaisesRegex(RuntimeError,"새 화면"):w.read_frame(.02)


class DefaultCaptureTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
        w=self.w=object.__new__(Wayland)
        w.state=Path(folder.name);w.token=w.state/"portal-restore-token-x";w.token.touch()
        w.auto=w.stream=True;w.notice=""
        w.prepare_guard=Mock();w.close_stream=Mock();w.capture=Mock();w.start_stream=Mock()
        w.app_screen=lambda:[0,0,100,100];w.region=[0,0,100,100]
        screen=Mock();g=screen.geometry.return_value
        g.x.return_value=g.y.return_value=0;g.width.return_value=g.height.return_value=100
        p=patch("PyQt6.QtGui.QGuiApplication.primaryScreen",return_value=screen);p.start();self.addCleanup(p.stop)

    def test_approved_share_is_used(self):
        self.w.start()
        self.assertTrue(self.w.stream);self.assertEqual(self.w.notice,"")
        self.w.capture.assert_not_called()

    def test_revoked_share_falls_back_and_is_forgotten(self):
        self.w.start_stream.side_effect=ShareNotApproved("timeout")
        self.w.start()
        self.assertFalse(self.w.stream);self.assertFalse(self.w.token.exists())
        self.assertIn("--stream",self.w.notice)
        self.w.close_stream.assert_called_once();self.w.capture.assert_called_once()

    def test_other_monitor_is_never_used(self):
        self.w.region=[0,0,50,50]
        self.w.start()
        self.assertFalse(self.w.stream);self.assertFalse(self.w.token.exists())

    def test_temporary_failure_keeps_approval(self):
        self.w.start_stream.side_effect=OSError("pipewire")
        self.w.start()
        self.assertFalse(self.w.stream);self.assertTrue(self.w.token.exists())

    def test_stop_and_explicit_stream_do_not_fall_back(self):
        self.w.start_stream.side_effect=ShareNotApproved("cancel")
        (self.w.state/"stopped").touch()
        with self.assertRaises(RuntimeError):self.w.start()
        (self.w.state/"stopped").unlink();self.w.auto=False
        with self.assertRaises(RuntimeError):self.w.start()
        self.w.capture.assert_not_called();self.assertTrue(self.w.token.exists())

    def test_several_monitors_have_no_default_share(self):
        with patch("PyQt6.QtGui.QGuiApplication.screens",return_value=[Mock(),Mock()]):
            self.assertIsNone(wayland.share_token(self.w.state))


class SettledFrameTests(unittest.TestCase):
    def setUp(self):
        self.s=object.__new__(desk.Session)
        self.window={"id":"42"}
        self.s.captured_view=self.view("white")

    @staticmethod
    def view(color):return (["42"],(0,0,1,1),Image.new("RGB",(20,20),color))

    def frames(self,*colors):
        colors=iter(colors)
        def result_frame(window,check):
            color=next(colors)
            self.s.captured_view=self.view(color)
            return color,[0,0,20,20],window
        self.s.result_frame=Mock(side_effect=result_frame)

    def test_partly_painted_page_is_never_the_result(self):
        self.frames("gray","black","black","red")
        frame=self.s.settled(("white",[0,0,20,20],self.window),Mock())
        self.assertEqual(frame[0],"black")
        self.assertEqual(self.s.result_frame.call_count,3)

    def test_moving_page_ends_at_the_limit_with_its_last_frame(self):
        colors=[(i%256,0,0) for i in range(0,100000,9)]
        self.frames(*colors)
        frame=self.s.settled(("white",[0,0,20,20],self.window),Mock(),limit=.05)
        self.assertEqual(frame[0],self.s.captured_view[2].getpixel((0,0)))

    def test_changed_window_or_stop_is_not_hidden(self):
        self.s.result_frame=Mock(side_effect=desk.DeskError(3,"stop"))
        with self.assertRaises(desk.DeskError) as err:
            self.s.settled(("white",[0,0,20,20],self.window),Mock())
        self.assertEqual(err.exception.code,3)


class BandsTests(unittest.TestCase):
    def test_no_gaps_and_partial_changes(self):
        im=Image.new("RGB",(100,800),"white")
        self.assertEqual(len(ocr_bands.spans(im,4)),4)
        self.assertEqual(ocr_bands.spans(im,1),[(0,800)])
        for y in range(0,800,2):im.putpixel((42,y),(254,255,255))
        self.assertEqual(ocr_bands.spans(im,4),[(0,800)])

    def test_parallel_order_and_failure(self):
        barrier=threading.Barrier(3,timeout=3)
        im=Image.new("RGB",(100,400),"white")
        bands=ocr_bands.spans(im,2)
        def scan(data,y):
            barrier.wait()
            return [y]
        self.assertEqual(ocr_bands.recognize(im,bands,scan,time.sleep,barrier.wait),[0,200])
        def fail(data,y):
            if y:raise RuntimeError("OCR")
            return ["partial"]
        with self.assertRaises(RuntimeError):ocr_bands.recognize(im,bands,fail,time.sleep,None)

    def test_combined_masking_and_cache(self):
        session=object.__new__(desk.Session)
        session.ocr_languages=["kor","eng"]
        session.pump=time.sleep
        session.ocr_events=[]
        session.occluded_panel_box=None
        session.accessibility=Mock(return_value=[])
        header="level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        def fake(argv,**options):
            self.assertEqual(argv[1],"stdin")
            self.assertTrue(options["input_data"].startswith(b"\x89PNG"))
            return header+"5\t1\t1\t1\t1\t1\t20\t40\t80\t20\t96\tSample\n"
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            policy=folder/"rules.json"
            policy.write_text('{"rules":[{"literal":"Sample"}]}')
            path=folder/"test.png"
            Image.new("RGB",(400,400),"white").save(path)
            with patch.object(desk,"STATE",folder),patch.object(desk.FUSION,"USER_RULES",policy),patch.object(desk.FUSION,"_RULES",None),patch.dict("os.environ",DESK_OCR_WORKERS="2"),patch("os.cpu_count",return_value=2),patch.object(desk,"run",side_effect=fake) as run:
                for _ in range(2):
                    elements,_=session.recognize(path,[0,0,400,400],{})
                    self.assertEqual([e["name"] for e in elements],["******","******"])
                self.assertEqual(run.call_count,2)
                self.assertEqual(session.ocr_events[0]["bands"],2)
                self.assertEqual(session.ocr_events[1]["use"],"cache")
                desk.FUSION.redact_image(path,desk.FUSION.ocr_rows(folder/"ocr.tsv"),0,0,400)
                with Image.open(path) as image:
                    for y in (45,245):self.assertEqual(image.getpixel((30,y)),(48,48,48))

    def test_screen_offsets_and_invalid_tsv(self):
        header="level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        row="5\t1\t1\t1\t1\t1\t20\t40\t80\t20\t96\tSample\n"
        self.assertEqual(desk.Session.parse_lines(header+row,[10,20,500,300],.5,.5,200),["20.0,140.0,40.0,10.0\tSample"])
        with self.assertRaises(desk.DeskError):desk.Session.parse_lines("",[0,0,1,1],1,1,0)


class SequenceTests(unittest.TestCase):
    def setUp(self):
        self.s=object.__new__(desk.Session)
        self.s.expected={"epoch":"1"}
        self.s.current=Mock(return_value=self.s.expected)
        self.s.quiet=False
        self.s.dispatch=Mock(return_value="result")
        self.actions=[{"kind":"key","args":["primary+f"]},{"kind":"type","text":"sample"}]

    def test_only_last_action_requests_observation(self):
        self.assertEqual(self.s.sequence([json.dumps(self.actions)]),"result")
        self.assertEqual(self.s.dispatch.call_args_list,[call(["-q","key","primary+f"]),call(["type","sample"])])

    def test_validate_before_any_input(self):
        for extra in ({"kind":"begin"},{"kind":"click","args":[2,3]},{"kind":"type","text":"--force"}):
            with self.assertRaises(desk.DeskError):self.s.sequence([json.dumps(self.actions+[extra])])
        self.s.dispatch.assert_not_called()

    def test_stop_or_change_does_not_continue(self):
        for code in (3,6):
            self.s.dispatch.reset_mock()
            self.s.current.side_effect=[self.s.expected,self.s.expected,desk.DeskError(code,"stop")]
            with self.assertRaises(desk.DeskError) as err:self.s.sequence([json.dumps(self.actions)])
            self.assertEqual(err.exception.code,code)
            self.s.dispatch.assert_called_once()


if __name__=="__main__":unittest.main()
