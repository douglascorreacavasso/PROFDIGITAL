import os,tempfile
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from pathlib import Path
from PIL import Image
from PyQt6.QtWidgets import QApplication
from profdigital.core import Store,step,export
from profdigital.app import App
app=QApplication([])
with tempfile.TemporaryDirectory() as d:
    root=Path(d);store=Store(root/"data");p=root/"fixture.png";Image.new("RGB",(100,80),"blue").save(p)
    x=store.create("Fixture","Local");s=step("Abrir fixture","Forma azul","Forma",1);s["image"]=store.import_image(p,"own","Fixture");s["observed"]=True;x["steps"].append(s);x=store.save(x,True)
    path,_=export(store,x,root,False)
    w=App(store);w.lesson=x;w.start_audit(path,True);assert w.audit_worker.wait(10000);app.processEvents()
    assert "matchedExpectedRevision" in w.outlog.toPlainText() and w.audit_btn.isEnabled()
    (path/"material.html").write_bytes(b"tampered")
    w.start_audit(path,False);assert w.audit_worker.wait(10000);app.processEvents()
    assert w.outlog.toPlainText().startswith("HOLD") and w.export_btn.isEnabled()
    w.close()
print("GUI 4/4: auditoria com revisão, alteração recusada, botões liberados e fechamento seguro")
