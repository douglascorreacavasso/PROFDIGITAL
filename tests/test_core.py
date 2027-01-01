import json, tempfile, unittest, wave, struct, os, shutil
from pathlib import Path
from PIL import Image
from profdigital.core import Store, step, validate, digest_lesson, export, sha
class Test(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.store=Store(self.root/"data")
        self.src=self.root/"sample.png";Image.new("RGB",(320,200),"#123448").save(self.src)
        self.wav=self.root/"voice.wav"
        with wave.open(str(self.wav),"wb") as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(8000);f.writeframes(struct.pack("<h",0)*8000)
        self.x=self.store.create("Aula fixture","PROFDIGITAL")
    def tearDown(self):self.temp.cleanup()
    def observed(self):
        s=step("Abrir tela", "Ação real no teste", "Tela visível", 2)
        s["image"]=self.store.import_image(self.src,"own","Imagem sintética de fixture")
        s["audio"]=self.store.import_audio(self.wav,"own","WAV silêncio sintético")
        s["arrows"]=[[.1,.1,.7,.7]];s["observed"]=True
        self.x["steps"].append(s);return s
    def approve(self):self.observed();self.x=self.store.save(self.x,True);return self.x
    def test_create_list(self):self.assertEqual(self.store.list(),[self.x])
    def test_invalid_title(self):
        with self.assertRaises(ValueError):self.store.create("","tema")
    def test_duplicate_media_dedup(self):
        a=self.store.import_image(self.src,"own","a");b=self.store.import_image(self.src,"own","b");self.assertEqual(a["file"],b["file"]);self.assertEqual(len(list(self.store.media.iterdir())),1)
    def test_rights_denied(self):
        with self.assertRaises(ValueError):self.store.import_image(self.src,"unknown","origem")
    def test_empty_review(self):
        with self.assertRaises(ValueError):self.store.save(self.x,True)
    def test_no_evidence(self):
        self.x["steps"].append(step("a","b","c",2))
        with self.assertRaises(ValueError):self.store.save(self.x,True)
    def test_concurrent_revision(self):
        y=self.store.save(self.x)
        with self.assertRaises(ValueError):self.store.save(self.x)
    def test_changed_review(self):
        self.approve();self.x["title"]="Alterado";self.assertNotEqual(self.x["approval"]["digest"],digest_lesson(self.x));self.x=self.store.save(self.x);self.assertIsNone(self.x["approval"])
    def test_bad_arrow(self):
        s=self.observed();s["arrows"]=[[0,0,1,2]]
        with self.assertRaises(ValueError):self.store.save(self.x)
    def test_tamper(self):
        s=self.observed();self.x=self.store.save(self.x,True);(self.store.media/s["image"]["file"]).write_bytes(b"changed")
        with self.assertRaises(ValueError):self.store.load(self.x["id"])
    def test_audio_duration(self):
        s=self.observed();self.assertTrue(validate(self.x,self.store.media));s["duration"]=float("nan")
        with self.assertRaises(ValueError):self.store.save(self.x)
    def test_bad_quiz(self):
        self.x["quiz"]=[{"question":"Q","options":["a","a"],"correct":0}]
        with self.assertRaises(ValueError):self.store.save(self.x)
    def test_approval_hash(self):
        self.approve();self.assertEqual(self.x["approval"]["digest"],digest_lesson(self.x))
    def test_export_no_approval(self):
        self.observed();self.x=self.store.save(self.x)
        with self.assertRaises(ValueError):export(self.store,self.x,self.root,False)
    def test_material_export(self):
        self.approve();p,r=export(self.store,self.x,self.root,False);self.assertTrue((p/"material.html").is_file());self.assertFalse(r["published"]);self.assertFalse(r["videoGenerated"])
        for f in r["files"]:self.assertEqual(sha((p/f["path"]).read_bytes()),f["sha256"])
        with self.assertRaises(ValueError):export(self.store,self.x,self.root,False)
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg/FFprobe ausente")
    def test_video(self):
        self.approve();p,r=export(self.store,self.x,self.root,True);self.assertTrue((p/"aula.mp4").stat().st_size>0);self.assertAlmostEqual(r["duration"],r["videoDuration"],delta=.15)
    def test_multistep_captions(self):
        self.observed();self.observed();self.x=self.store.save(self.x,True);p,r=export(self.store,self.x,self.root,False)
        self.assertEqual(r["duration"],4);v=(p/"legendas.vtt").read_text(encoding="utf-8")
        self.assertTrue(v.startswith("WEBVTT"));self.assertIn("00:00:00.000 --> 00:00:02.000",v);self.assertIn("00:00:02.000 --> 00:00:04.000",v)
    def test_caption_length(self):
        with self.assertRaises(ValueError):step("a","x"*201,"b",2)
    def test_unsafe_path(self):
        s=self.observed();s["image"]["file"]="../attack.png"
        with self.assertRaises(ValueError):self.store.save(self.x)
    def test_image_reject_invalid(self):
        self.src.write_text("bad")
        with self.assertRaises(Exception):self.store.import_image(self.src,"own","bad")
if __name__=="__main__":unittest.main(verbosity=2)

