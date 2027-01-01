import json,tempfile,unittest,copy,shutil
from pathlib import Path
from PIL import Image
from profdigital.core import Store,step,export,verify_export,canonical,sha
class AuditR02(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.store=Store(self.root/"data")
        src=self.root/"fixture.png";Image.new("RGB",(100,80),"blue").save(src)
        self.lesson=self.store.create("Fixture","Local")
        s=step("Abrir fixture","Ver a forma","Cor azul",1)
        s["image"]=self.store.import_image(src,"own","Fixture sintética");s["observed"]=True
        self.lesson["steps"].append(s);self.lesson=self.store.save(self.lesson,True)
        self.path,self.r=export(self.store,self.lesson,self.root,False)
    def tearDown(self):self.tmp.cleanup()
    def reseal(self): (self.path/"recibo.json").write_bytes(canonical(self.r))
    def test_read_only(self):
        before={p.name:p.read_bytes() for p in self.path.iterdir()}
        r=verify_export(self.path,self.lesson)
        self.assertEqual(r["filesVerified"],5);self.assertTrue(r["matchedExpectedRevision"])
        self.assertIsNone(verify_export(self.path)["matchedExpectedRevision"])
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.path.iterdir()})
    def test_byte_tamper_same_size(self):
        p=self.path/"material.html";b=p.read_bytes();p.write_bytes(bytes([b[0]^1])+b[1:])
        with self.assertRaisesRegex(ValueError,"Hash divergente"):verify_export(self.path)
    def test_extra_or_missing(self):
        (self.path/"outro.txt").write_text("fixture")
        with self.assertRaises(ValueError):verify_export(self.path)
        (self.path/"outro.txt").unlink();(self.path/"legendas.vtt").unlink()
        with self.assertRaises(ValueError):verify_export(self.path)
    def test_relative_traversal(self):
        self.r["files"][0]["path"]="../fixture.png";self.reseal()
        with self.assertRaises(ValueError):verify_export(self.path)
    def test_duplicate_entry(self):
        self.r["files"][1]=self.r["files"][0];self.reseal()
        with self.assertRaises(ValueError):verify_export(self.path)
    def test_duplicate_json_key(self):
        p=self.path/"recibo.json";p.write_bytes(p.read_bytes().replace(b"{",b'{"schema":"fake",',1))
        with self.assertRaisesRegex(ValueError,"duplicada"):verify_export(self.path)
    def test_mismatched_revision(self):
        latest=self.store.save(self.lesson,True)
        self.assertTrue(verify_export(self.path)["integrity"])
        with self.assertRaisesRegex(ValueError,"revis"):verify_export(self.path,latest)
    def test_mismatched_video_metadata(self):
        self.r["audioTracks"]=0;self.reseal()
        with self.assertRaises(ValueError):verify_export(self.path)
    def test_resealed_lesson_without_approval(self):
        p=self.path/"aula.json";x=copy.deepcopy(self.lesson);x["approval"]=None;p.write_bytes(canonical(x))
        for f in self.r["files"]:
            if f["path"]=="aula.json":f["sha256"]=sha(p.read_bytes());f["bytes"]=p.stat().st_size
        self.reseal()
        with self.assertRaises(ValueError):verify_export(self.path)
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg/FFprobe absent")
    def test_video_integrity(self):
        rev=self.store.save(self.lesson,True);path,_=export(self.store,rev,self.root,True)
        result=verify_export(path,rev)
        self.assertTrue(result["videoGenerated"]);self.assertEqual(result["filesVerified"],6)
if __name__=="__main__":unittest.main()
