"""Recognition overlay: everything at once, faint, no animation."""
import json
import os
from pathlib import Path
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PyQt6 import QtGui,QtWidgets
from widget import Marks

APP=QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
STYLE=json.loads((Path(__file__).parents[1]/"widget.json").read_text())


class MarksTests(unittest.TestCase):
    def setUp(self):
        self.m=Marks(STYLE);self.addCleanup(self.m.hide)
        self.m.scan([{"box":[20,y,60,20],"src":["O"]} for y in (20,280)],[0,0,200,320])

    def alphas(self):
        im=QtGui.QImage(200,320,QtGui.QImage.Format.Format_ARGB32);im.fill(0)
        self.m.render(im,flags=QtWidgets.QWidget.RenderFlag(0))
        return [im.pixelColor(50,y).alpha() for y in (20,280)]

    def test_top_and_bottom_appear_together_and_translucent(self):
        top,bottom=self.alphas()
        self.assertEqual(top,bottom)
        self.assertAlmostEqual(top/255,STYLE["scanOpacityPercent"]/100,delta=.05)

    def test_drawn_once_and_then_removed(self):
        self.assertEqual(self.m.timer.interval(),STYLE["scanMilliseconds"])
        self.m.started=time.monotonic()-STYLE["scanMilliseconds"]/1000
        self.m.animate()
        self.assertFalse(self.m.isVisible());self.assertFalse(self.m.timer.isActive())


if __name__=="__main__":unittest.main()
