"""Synthetic pixel movement and isolated local OCR probes."""
import unittest
from unittest.mock import Mock,patch
from PIL import Image
import desk_linux as desk
import scroll_ocr


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.old=Image.linear_gradient("L").resize((800,800)).convert("RGB")
        # Unique rows in the overlap and an unchanged header.
        for y in range(800):self.old.putpixel((400,y),(y%256,y//256,40))
        self.new=self.old.copy()
        self.new.paste(self.old.crop((0,300,800,800)),(0,100))
        self.new.paste("blue",(0,600,800,800))

    def test_both_directions(self):
        for a,b,up,dy in ((self.old,self.new,False,-200),(self.new,self.old,True,200)):
            canvas,shift,pixels=scroll_ocr.probe(a,b,up)
            self.assertEqual(shift,dy)
            self.assertLess(pixels,800*800)
            self.assertTrue(canvas.height)
        self.assertIsNone(scroll_ocr.probe(self.old,self.new,True))

    def test_new_text_has_its_own_ocr_input_with_context(self):
        for before,after,up in ((self.old,self.new,False),(self.new,self.old,True)):
            image,dy,_=scroll_ocr.probe(before,after,up)
            bands=scroll_ocr.bands(image,dy,3)
            edge=(0,392) if up else (408,800)
            self.assertIn(edge,bands)
            strip=(0,edge[0],800,edge[1])
            self.assertEqual(image.crop(strip).tobytes(),after.crop(strip).tobytes())

    def test_overlay_remains_in_probe(self):
        self.new.putpixel((140,251),(255,0,20))
        canvas,_,_=scroll_ocr.probe(self.old,self.new,False)
        self.assertIn((1,(255,0,20)),canvas.getcolors(10000))

    def test_no_jump_or_unreliable_jump(self):
        self.assertIsNone(scroll_ocr.probe(self.old,self.old,False))
        self.assertIsNone(scroll_ocr.probe(self.old,self.new.resize((800,700)),False))
        blank=Image.new("RGB",(800,800))
        self.assertIsNone(scroll_ocr.probe(blank,blank,True))

    def session(self):
        s=object.__new__(desk.Session)
        s.captured_view=(1,2,self.new)
        s.input_controls=Mock(return_value=[])
        s.front_region=Mock(return_value=[0,0,800,800])
        s.ocr_events=[]
        s.ocr_languages=["eng"]
        s.pump=Mock()
        return s

    def check_probe(self,s):
        return s.seek_miss((1,2,self.old),(None,[0,0,800,800],{}),"find me",False)

    def test_only_miss_can_skip(self):
        s=self.session()
        with patch("ocr_bands.recognize",side_effect=[["Other"],["Find","Me"],[],desk.DeskError(2,"timeout")]):
            self.assertTrue(self.check_probe(s))
            for _ in range(3):self.assertFalse(self.check_probe(s))
        self.assertIsNone(s.ocr_cache)
        self.assertNotIn("Other",str(s.ocr_events))

    def test_stop_propagates(self):
        with patch("ocr_bands.recognize",side_effect=desk.DeskError(3,"stop")):
            with self.assertRaises(desk.DeskError) as error:self.check_probe(self.session())
            self.assertEqual(error.exception.code,3)

    def test_controls_or_changed_bounds_require_full_view(self):
        s=self.session()
        s.input_controls.return_value=["button"]
        self.assertFalse(self.check_probe(s))
        s.input_controls.return_value=[]
        s.captured_view=(2,2,self.new)
        self.assertFalse(self.check_probe(s))
        self.assertFalse(s.ocr_events)


if __name__=="__main__":unittest.main()
