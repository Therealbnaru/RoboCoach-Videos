import unittest
from copy import deepcopy
from pathlib import Path

import cv2
import numpy as np
from tesserocr import PyTessBaseAPI, PSM
from scan import candidates, decide, observe, read_json

ROOT = Path(__file__).resolve().parent
ROW = read_json(ROOT/"wave-example.json")["direct"]["row"]


def samples():
    return [dict(second=t, match="R16 2-1", red=["9039J","2982Z"], blue=["2145V","4610W"],
                 phase="AUTONOMOUS", timer=f"0:{21-t:02}") for t in (8,10,12,14)]


class TestScan(unittest.TestCase):
    def test_supported(self):
        result = decide(ROW, samples(), 5, 153)
        self.assertEqual(result["status"], "ocr_supported")
        self.assertEqual(result["suggested"], {"at":1,"end":141})

    def test_wrong_match_or_alliances(self):
        for bad in [{"red":["9039J","2982X"]},{"match":"R16 2-2"},{"red":ROW["blue"],"blue":ROW["red"]}]:
            frames = samples()
            frames[1].update(bad)
            self.assertEqual(decide(ROW, frames, 5, 153)["status"], "review")

    def test_clock_and_bounds(self):
        for frames in [samples()[:2], [dict(s,timer="0:10") for s in samples()],
                       [dict(s,phase="DRIVER") for s in samples()]]:
            self.assertEqual(decide(ROW, frames, 5, 153)["status"], "review")
        for predicted, duration in [(5,110),(25,153)]:
            self.assertEqual(decide(ROW, samples(), predicted, duration)["status"], "review")

    def test_corrections_and_holds(self):
        row = dict(ROW,confidence="review",proposal={"id":"4K5bARB8FCo","at":1})
        key = str(row["id"])
        event = {"rows":{key:row}}
        config = {"decisions":{}}
        def jobs():
            return list(candidates(event, "4K5bARB8FCo", config))
        before = deepcopy(event)
        self.assertEqual(jobs(),[(row,6)])
        self.assertEqual(before,event)
        config["decisions"][key] = {"hold":True}
        self.assertFalse(jobs())
        config["decisions"].clear()
        for field,value in [("reason","Existing timing hold"),("confidence","verified"),("previous",{"at":1})]:
            row[field]=value
            self.assertFalse(jobs())
            row.update(confidence="review",reason="")

    def test_real_ocr_engine(self):
        layout = read_json(ROOT/"wave.json")
        image = np.zeros((1434,2550,3),np.uint8)
        def draw(box, text):
            x,y,x2,y2 = [n*3 for n in box]
            scale=min((x2-x-12)/cv2.getTextSize(text,0,1,2)[0][0], (y2-y)*0.85/24)
            cv2.putText(image,text,(x+6,y2-8),0,scale,(255,255,255),2,cv2.LINE_AA)
        draw(layout["timer"],"0:12")
        draw(layout["match"],"R16 2-1")
        with PyTessBaseAPI(path=str(ROOT/"tessdata"),lang="eng",psm=PSM.SINGLE_LINE) as api:
            result=observe(api,image,layout,9)
        self.assertEqual(result["timer"],"0:12")
        self.assertEqual(result["match"].replace(" ",""),"R162-1")


if __name__=="__main__":
    unittest.main()
