import unittest
import tempfile
import os
import sys
from pathlib import Path
from unittest.mock import patch
import worker as w
import auto


class WorkerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root/"recordings").mkdir()
        for mock in [patch.object(w,"DATA",root),patch.object(w,"refresh",return_value={}),
                     patch.object(w,"git",return_value="fixture"),
                     patch.object(w,"publish",return_value="test only")]:
            mock.start()
            self.addCleanup(mock.stop)
        d = w.load(w.ROOT/"vision/wave-example.json")["direct"]
        self.groups = {"RE-V5RC-26-5280_"+d["video"]:[(d["row"],5)]}
        self.id = d["video"]

    def test_pause(self):
        (w.DATA/"PAUSE").touch()
        w.run()
        w.refresh.assert_not_called()
        self.assertEqual(w.load(w.DATA/"status.json")["state"],"paused by user")

    @patch.object(w,"blocked",return_value=None)
    @patch.object(auto,"public_url",return_value=(None,None,"sign_in_required"))
    def test_backoff(self, media, _):
        with patch.object(auto,"inventory",return_value=self.groups):
            w.run()
            w.run()
            self.assertEqual(media.call_count,1)
            self.assertEqual(w.load(w.DATA/"status.json")["saved_matches"],0)

    @patch.object(w,"blocked",return_value=None)
    @patch.object(auto,"public_url",side_effect=AssertionError("local file should win"))
    def test_resume(self, media, _):
        import shutil
        f = w.DATA/"recordings"/(self.id+".mp4")
        if os.environ.get("WAVE_TEST_FILE"):
            shutil.copyfile(os.environ["WAVE_TEST_FILE"],f)
        else:
            self.skipTest("Set WAVE_TEST_FILE for the real footage check")
        os.utime(f,(1,1))
        with patch.object(auto,"inventory",return_value=self.groups):
            w.run()
            first = w.load(w.DATA/"status.json")
            self.assertEqual((first["scanned"],first["supported"]),(1,1))
            w.run()
            second = w.load(w.DATA/"status.json")
            self.assertEqual((second["scanned"],second["saved_matches"]),(0,1))


if __name__=="__main__":
    unittest.main()
