"""Offline worker contract, fallback and redaction without installed models."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch
from PIL import Image
import desk_linux as desk
import openvino_ocr as ov


class OpenVinoTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)
        self.path=self.folder/"screen.png"
        Image.new("RGB",(200,100),"white").save(self.path)
        self.s=s=object.__new__(desk.Session)
        s.ocr_worker=Mock()
        s.pump=Mock()
        s.check=Mock()
        s.ocr_languages=["kor","eng"]
        s.ocr_events=[]
        s.warnings=[]
        s._ocr_lines=Mock(return_value=["1,1,5,5\tFallback"])
        self.bounds=[20,50,100,50]

    def test_scaling_and_reuse(self):
        controls=Mock()
        def exchange(payload,pump,timeout,on_started):
            on_started()
            return {"rows":[[20,10,100,60,"목차"]]}
        self.s.ocr_worker.exchange.side_effect=exchange
        for _ in range(2):
            lines=self.s.ocr_lines(self.path,self.bounds,on_started=controls)
            self.assertEqual(lines,["30.0,55.0,50.0,30.0\t목차"])
        self.s.ocr_worker.exchange.assert_called_once()
        self.assertEqual(controls.call_count,2)
        self.assertEqual(self.s.ocr_events[-1],{"use":"cache","engine":"openvino","rows":1})
        self.s._ocr_lines.assert_not_called()

    def test_empty_crash_timeout_and_invalid_geometry_fall_back(self):
        for result in ({"rows":[]},EOFError(),TimeoutError(),{"rows":[[199,0,8,8,"bad"]]}):
            self.s.ocr_cache=None
            self.s.ocr_worker.exchange.side_effect=[result]
            self.assertEqual(self.s.ocr_lines(self.path,self.bounds),["1,1,5,5\tFallback"])
            self.assertIn("fallback",self.s.ocr_events[-1])
            self.assertEqual(self.s.ocr_events[-1]["engine"],"tesseract")

    def test_stop_does_not_retry(self):
        self.s.ocr_worker.exchange.side_effect=desk.DeskError(3,"stop")
        with self.assertRaises(desk.DeskError) as err:self.s.ocr_lines(self.path,self.bounds)
        self.assertEqual(err.exception.code,3)
        self.s._ocr_lines.assert_not_called()

    def test_bad_protocol(self):
        client=ov.worker()
        for rows in (None,[[1,2,0,4,"bad"]],[[0,0,10,10,"abc\tdef"]],[[0,0,1,1,"a\nb"]]):
            with self.assertRaises(ValueError):client.validate({"rows":rows})

    def test_no_partial_image_on_both_failures(self):
        self.s.ocr_worker.exchange.side_effect=EOFError()
        self.s._ocr_lines.side_effect=desk.DeskError(2,"unavailable")
        with self.assertRaises(desk.DeskError):self.s.ocr_lines(self.path,self.bounds,"image")
        self.assertIsNone(self.s.ocr_cache)

    def test_redaction_covers_entire_detected_line_in_both_outputs(self):
        rows=[([10,20,130,15],"Mobile 010-1234-5678"),([20,60,100,15],"Settings")]
        for marked in (True,False):
            out=self.folder/"shown.png"
            if marked:desk.FUSION.draw_marks([],self.path,0,0,200,out,rows=rows,whole_lines=True)
            else:desk.FUSION.redact_image(self.path,rows,0,0,200,out,whole_lines=True)
            with Image.open(out) as im:
                self.assertEqual(im.crop((10,20,140,35)).getcolors(),[(1950,(48,48,48))])
                self.assertEqual(im.getpixel((40,65)),(255,255,255))

    def test_opt_out_and_install_marker(self):
        with patch.object(ov.desk_openvino,"PYTHON",self.path),patch.object(ov.desk_openvino,"READY",self.folder/"ready"):
            with patch.dict(os.environ,DESK_OCR_ENGINE="auto"):
                self.assertFalse(ov.enabled())
                ov.desk_openvino.READY.touch()
                self.assertTrue(ov.enabled())
            with patch.dict(os.environ,DESK_OCR_ENGINE="tesseract"):
                self.assertFalse(ov.enabled())


if __name__=="__main__":unittest.main()
