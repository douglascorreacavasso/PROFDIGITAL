import os, tempfile, json
os.environ["QT_QPA_PLATFORM"]="windows"
from pathlib import Path
from PyQt6.QtWidgets import QApplication
from profdigital.app import App
from profdigital.core import Store, export
app=QApplication([])
with tempfile.TemporaryDirectory() as d:
    root=Path(d); w=App(Store(root/"data"));w.setAttribute(__import__("PyQt6.QtCore",fromlist=["Qt"]).Qt.WidgetAttribute.WA_DontShowOnScreen, True);w.show();app.processEvents()
    assert w.tabs.count()==4
    w.title.setText("Como criar um roteiro");w.topic.setText("PROFDIGITAL");w.new_lesson()
    w.instruction.setText("Criar aula e acrescentar passo");w.caption.setText("Roteiro criado no programa");w.expected.setText("Passo listado na biblioteca");w.duration.setValue(2);w.add_step();app.processEvents()
    assert w.steps.count()==1
    capture=root/"captura.png";assert w.tabs.widget(0).grab().save(str(capture))
    w.set_image(capture,"own","Captura real da interface PROFDIGITAL em teste sintético")
    w.add_arrow([.12,.1,.45,.55]);w.mark_observed(True)
    w.question.setText("Qual é a primeira etapa?");w.options.setText("Biblioteca|Publicação");w.correct.setValue(1);w.add_quiz()
    w.review.setChecked(True);w.approve()
    assert w.lesson["approval"] and len(w.lesson["steps"])==1 and len(w.lesson["quiz"])==1
    for i in range(4):w.tabs.setCurrentIndex(i);app.processEvents();assert w.tabs.widget(i).isVisible()
    w.start_export(root,True)
    assert w.worker.wait(120000);app.processEvents()
    p=next(root.glob("aula-*"));r=json.loads((p/"recibo.json").read_text(encoding="utf-8"));assert "Exportação local" in w.outlog.toPlainText()
    assert (p/"aula.mp4").exists() and len(r["files"])>=5 and not r["published"]
    out=Path("provas");out.mkdir(exist_ok=True)
    for i in range(4):
        w.tabs.setCurrentIndex(i);app.processEvents();assert w.grab().save(str(out/f"P07-T0{i+1}-SMOKE.png"))
    (out/"SMOKE-UI.json").write_text(json.dumps({"platform":"Qt windows Windows","tabs":4,"lessonSteps":1,"quiz":1,"observed":True,"exportVideo":True,"receipt":r,"note":"Captura real da própria interface em fixture sintética; sem uso externo."},indent=2,ensure_ascii=False),encoding="utf-8")
    w.close()
print("UI nativa: 4 telas, roteiro, captura real interna, seta, revisão, quiz e MP4/SRT/material OK")

