import unittest,tempfile,json,subprocess,shutil,wave
from pathlib import Path
from PIL import Image
from profdigital.core import Store,step,export
class SilentTest(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name);self.store=Store(self.p/"data")
        self.im=self.p/"fixture.png";Image.new("RGB",(320,180),"#245566").save(self.im)
        self.x=self.store.create("Aula propria","Fixture")
    def tearDown(self):self.t.cleanup()
    def add(self,caption,audio=None):
        s=step("Acao sintetica",caption,"Estado observado",2)
        s["image"]=self.store.import_image(self.im,"own","Fixture original");s["observed"]=True
        if audio:s["audio"]=self.store.import_audio(audio,"own","PCM zero sintetico, nao voz")
        self.x["steps"].append(s)
    def assert_tracks(self,p,want):
        r=subprocess.run(["ffprobe","-v","error","-show_entries","stream=codec_type","-of","json",str(p/"aula.mp4")],capture_output=True,text=True,check=True)
        types=[s["codec_type"] for s in json.loads(r.stdout)["streams"]];self.assertEqual(types.count("audio"),want);self.assertEqual(types.count("video"),1)
    def test_two_silent_steps_no_track(self):
        self.add("Primeira etapa");self.add("Segunda etapa");x=self.store.save(self.x,True);p,r=export(self.store,x,self.p,True)
        self.assert_tracks(p,0);self.assertEqual(r["audioMode"],"silent");self.assertEqual(r["audioTracks"],0);self.assertAlmostEqual(r["videoDuration"],4,delta=.15)
    def test_linked_pcm_mixed_steps(self):
        a=self.p/"silence.wav"
        with wave.open(str(a),"wb") as wf:wf.setnchannels(1);wf.setsampwidth(2);wf.setframerate(8000);wf.writeframes(b"\x00\x00"*8000)
        self.add("Com WAV",a);self.add("Sem WAV");x=self.store.save(self.x,True);p,r=export(self.store,x,self.p,True)
        self.assert_tracks(p,1);self.assertEqual(r["audioMode"],"wav-linked");self.assertEqual(r["audioTracks"],1)
    def test_no_video_track_not_measured(self):
        self.add("Documento");x=self.store.save(self.x,True);_,r=export(self.store,x,self.p,False)
        self.assertIsNone(r["audioTracks"]);self.assertEqual(r["audioMode"],"not-rendered")
