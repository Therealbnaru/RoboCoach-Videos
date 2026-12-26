import unittest
from unittest.mock import patch
from types import SimpleNamespace
from auto import select, fingerprint, public_url

NAME = 'RE-V5RC-26-4961_gogNT8nHRmM'
VID = 'gogNT8nHRmM'
ROW = {"id": 123, "proposal":{"at":5,"id":VID}}


class TestQueue(unittest.TestCase):
    def test_resume_and_change(self):
        jobs = {NAME:[(ROW,10)]}
        state = {NAME:{"source":"public","rows":{"123":{"key":fingerprint(ROW,"public")}}}}
        self.assertIsNone(select(jobs,state,{},100))
        self.assertEqual(select(jobs,state,{VID:77},100)[3],"77")
        changed = {NAME:[(dict(ROW, red=["123A"]),10)]}
        self.assertEqual(select(changed,state,{},100)[2],NAME)

    def test_cooldown_and_limit(self):
        jobs = {NAME:[(dict(ROW,id=i),10) for i in range(30)]}
        state = {NAME:{"source":"public","retry":200}}
        self.assertIsNone(select(jobs,state,{},100))
        self.assertEqual(len(select(jobs,state,{},201)[4]),12)
        self.assertEqual(select(jobs,state,{},100,VID)[2],NAME)

    @patch("auto.subprocess.run")
    def test_blocked_media(self, run):
        run.return_value = SimpleNamespace(returncode=1,stderr="Sign in to confirm")
        self.assertEqual(public_url(VID),(None,None,"sign_in_required"))
        run.return_value = SimpleNamespace(returncode=0,stdout="150\nhttps://example.org/test")
        self.assertEqual(public_url(VID),(None,None,"unsupported_media"))
