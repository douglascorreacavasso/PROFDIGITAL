"""Native desktop interface, evidence import is explicitly initiated by user."""
import sys, tempfile, json
from pathlib import Path
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QPen, QFontDatabase, QFont
from PyQt6.QtWidgets import (QApplication,QWidget,QMainWindow,QVBoxLayout,QHBoxLayout,QFormLayout,QTabWidget,QLabel,QPushButton,QLineEdit,QListWidget,QTextEdit,QSpinBox,QCheckBox,QFileDialog,QMessageBox,QInputDialog)
from .core import Store, step, export, render, validate, verify_export
STYLE="""QWidget{background:#091824;color:#e8f5fa;font-family:'Segoe UI';font-size:14px} QTabWidget::pane,QGroupBox{border:1px solid #345566;border-radius:12px;background:#102431} QTabBar::tab{background:#122b38;padding:12px 20px;border:1px solid #345566;border-radius:9px} QTabBar::tab:selected{color:#49d7ed;border-color:#49d7ed} QPushButton{background:#173d49;border:1px solid #49d7ed;border-radius:8px;padding:8px;color:#e8f5fa} QPushButton:hover{background:#1c5262} QLineEdit,QTextEdit,QListWidget,QSpinBox{background:#102431;border:1px solid #345566;border-radius:8px;padding:7px} QLabel#heading{color:#49d7ed;font-size:28px;font-weight:700} QLabel#status{color:#9edbea} QCheckBox{padding:6px}"""
BASE=Path(__file__).resolve().parents[1]
def init_font():
    import os
    for n in ('segoeui.ttf','segoeuib.ttf'):
        f=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/n
        if f.is_file():QFontDatabase.addApplicationFont(str(f))
    QApplication.instance().setFont(QFont('Segoe UI',10))
class DragLabel(QLabel):
    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and self.window().windowHandle():self.window().windowHandle().startSystemMove()
class Preview(QLabel):
    selected=pyqtSignal(list)
    def __init__(self):
        super().__init__("Importe a evidência de uma ação real.");self.setMinimumSize(430,260);self.setAlignment(Qt.AlignmentFlag.AlignCenter);self.original=None;self.points=[];self.arrows=[]
    def load(self,path,arrows):
        self.original=QPixmap(str(path)) if path else None;self.points=[];self.arrows=list(arrows);self.refresh()
    def refresh(self):
        if self.original is None or self.original.isNull():self.clear();self.setText("Sem captura.");return
        p=self.original.scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
        painter=QPainter(p);painter.setPen(QPen(QColor("#49d7ed"),4))
        for a in self.arrows:
            from math import atan2,sin,cos
            x,y,X,Y=a[0]*p.width(),a[1]*p.height(),a[2]*p.width(),a[3]*p.height()
            painter.drawLine(int(x),int(y),int(X),int(Y));angle=atan2(Y-y,X-x)
            painter.drawLine(int(X),int(Y),int(X-18*cos(angle-.55)),int(Y-18*sin(angle-.55)))
            painter.drawLine(int(X),int(Y),int(X-18*cos(angle+.55)),int(Y-18*sin(angle+.55)))
        painter.end();self.setPixmap(p)
    def resizeEvent(self,event):super().resizeEvent(event);self.refresh()
    def mousePressEvent(self,event):
        p=self.pixmap()
        if not p or p.isNull():return
        x=(event.position().x()-(self.width()-p.width())/2)/p.width();y=(event.position().y()-(self.height()-p.height())/2)/p.height()
        if not 0<=x<=1 or not 0<=y<=1:return
        self.points.append((x,y))
        if len(self.points)==2:
            a=[v for pair in self.points for v in pair]; self.points=[];self.selected.emit(a)
class Worker(QThread):
    result=pyqtSignal(object,object); error=pyqtSignal(str)
    def __init__(self,store,lesson,d,video):super().__init__();init_font();self.store=store;self.lesson=lesson;self.d=d;self.video=video
    def run(self):
        try:
            p,r=export(self.store,self.lesson,self.d,self.video);self.result.emit(p,r)
        except Exception as e:self.error.emit(str(e))
class AuditWorker(QThread):
    result=pyqtSignal(object);error=pyqtSignal(str)
    def __init__(self,folder,expected):super().__init__();self.folder=folder;self.expected=expected
    def run(self):
        try:self.result.emit(verify_export(self.folder,self.expected))
        except Exception as e:self.error.emit(str(e))
class App(QMainWindow):
    def __init__(self,store):
        super().__init__();self.store=store;self.lesson=None;self.idx=None;self.worker=None;self.audit_worker=None;self.setWindowTitle("PROFDIGITAL • Estúdio de aulas");self.setWindowIcon(QIcon(str(BASE/"assets/P07-ICON.png")));self.setWindowFlags(Qt.WindowType.Window|Qt.WindowType.FramelessWindowHint);self.resize(1160,740);self.setStyleSheet(STYLE)
        central=QWidget();central.setObjectName("shell");central.setStyleSheet("QWidget#shell{border:1px solid #345566;border-radius:18px}");self.setCentralWidget(central);v=QVBoxLayout(central)
        bar=QHBoxLayout();h=DragLabel("PROFDIGITAL");h.setObjectName("heading");bar.addWidget(h);bar.addWidget(QLabel("Estúdio de aulas · evidência antes da publicação"));bar.addStretch()
        for label,func in [("—",self.showMinimized),("□",lambda:self.showNormal() if self.isMaximized() else self.showMaximized()),("×",self.close)]:
            b=QPushButton(label);b.setFixedWidth(42);b.clicked.connect(func);bar.addWidget(b)
        v.addLayout(bar);self.tabs=QTabWidget();v.addWidget(self.tabs,1);self.status=QLabel("Selecione ou crie uma aula.");self.status.setObjectName("status");v.addWidget(self.status);self.setup();self.refresh_library()
    def button(self,label,fn,lay):
        b=QPushButton(label);b.clicked.connect(lambda checked=False:self.guard(fn));lay.addWidget(b);return b
    def guard(self,fn):
        try:fn()
        except Exception as e:self.status.setText("Atenção: "+str(e))
    def setup(self):
        w=QWidget();v=QVBoxLayout(w);f=QFormLayout();self.title=QLineEdit();self.topic=QLineEdit();f.addRow("Título",self.title);f.addRow("Tema / ferramenta",self.topic);v.addLayout(f)
        self.button("Nova aula",self.new_lesson,v);self.library=QListWidget();self.library.itemDoubleClicked.connect(lambda _:self.guard(self.open_lesson));v.addWidget(self.library);self.button("Abrir selecionada",self.open_lesson,v);v.addWidget(QLabel("Roteiro: ações reais, resultados esperados e evidências individuais."));self.steps=QListWidget();self.steps.itemClicked.connect(lambda _:self.guard(self.select_step));v.addWidget(self.steps)
        form=QFormLayout();self.instruction=QLineEdit();self.caption=QLineEdit();self.expected=QLineEdit();self.duration=QSpinBox();self.duration.setRange(1,120);self.duration.setValue(4)
        for k,x in [("Passo / ação",self.instruction),("Legenda",self.caption),("Resultado esperado",self.expected),("Duração em segundos",self.duration)]:form.addRow(k,x)
        v.addLayout(form);row=QHBoxLayout()
        for name,fn in [("Acrescentar passo",self.add_step),("Atualizar passo",self.update_step),("Mover ↑",lambda:self.move(-1)),("Mover ↓",lambda:self.move(1)),("Remover passo",self.remove_step),("Salvar",self.save)]:self.button(name,fn,row)
        v.addLayout(row);self.tabs.addTab(w,"01  Biblioteca e roteiro")
        w=QWidget();v=QVBoxLayout(w);self.demolabel=QLabel("Selecione passo na Biblioteca.");v.addWidget(self.demolabel);self.preview=Preview();self.preview.selected.connect(lambda a:self.guard(lambda:self.add_arrow(a)));v.addWidget(self.preview,1)
        row=QHBoxLayout();self.button("Importar captura autorizada",self.import_image,row);self.button("Capturar apenas este roteiro",self.capture_own,row);self.button("Limpar setas",self.clear_arrows,row);v.addLayout(row)
        v.addWidget(QLabel("Seta: clique na origem e depois no destino dentro da captura. Não há captura global automática."))
        self.observed=QCheckBox("Conferi a ação real e seu resultado; captura corresponde ao passo.");self.observed.toggled.connect(lambda v:self.guard(lambda:self.mark_observed(v)));v.addWidget(self.observed);self.tabs.addTab(w,"02  Demonstração e anotação")
        w=QWidget();v=QVBoxLayout(w);self.timeline=QListWidget();self.timeline.itemClicked.connect(lambda _:self.guard(self.select_timeline));v.addWidget(self.timeline,1);self.audio_label=QLabel("Narração: opcional WAV PCM de voz própria/autorizada.");v.addWidget(self.audio_label);row=QHBoxLayout();self.button("Importar WAV",self.import_audio,row);self.button("Remover narração",self.remove_audio,row);v.addLayout(row)
        f=QFormLayout();self.question=QLineEdit();self.options=QLineEdit();self.correct=QSpinBox();self.correct.setRange(1,6);f.addRow("Pergunta",self.question);f.addRow("Alternativas separadas por |",self.options);f.addRow("Resposta correta (nº)",self.correct);v.addLayout(f)
        self.button("Acrescentar pergunta",self.add_quiz,v);self.quizzes=QListWidget();v.addWidget(self.quizzes);self.button("Testar resposta",self.quiz_try,v);self.button("Remover pergunta",self.remove_quiz,v);self.tabs.addTab(w,"03  Editor de lições")
        w=QWidget();v=QVBoxLayout(w);v.addWidget(QLabel("Revisão final e exportação local. Nenhum upload ou publicação automática."));self.review=QCheckBox("Conferi todos os passos, legendas, direitos e resultados observados.");v.addWidget(self.review);self.button("Aprovar revisão",self.approve,v)
        self.video=QCheckBox("Gerar vídeo MP4 (FFmpeg / FFprobe)");self.video.setChecked(True);v.addWidget(self.video);self.export_btn=self.button("Exportar material, legendas e recibo",self.export_dialog,v);self.audit_pin=QCheckBox("Comparar com a revisão aberta");v.addWidget(self.audit_pin);self.audit_btn=self.button("Verificar pacote exportado (somente leitura)",self.audit_dialog,v);self.outlog=QTextEdit();self.outlog.setReadOnly(True);v.addWidget(self.outlog);self.tabs.addTab(w,"04  Exportação")
    def refresh_library(self):
        self.library.clear();self.ids=[]
        for x in self.store.list():self.ids.append(x["id"]);self.library.addItem(x["title"]+" · r"+str(x["revision"]))
    def new_lesson(self):
        self.lesson=self.store.create(self.title.text(),self.topic.text());self.idx=None;self.refresh_library();self.refresh()
    def open_lesson(self):
        i=self.library.currentRow()
        if i<0:raise ValueError("Selecione uma aula")
        self.lesson=self.store.load(self.ids[i]);self.idx=None;self.refresh()
    def required(self):
        if self.lesson is None:raise ValueError("Abra uma aula")
        return self.lesson
    def current(self):
        x=self.required()
        if self.idx is None or not 0<=self.idx<len(x["steps"]):raise ValueError("Selecione um passo")
        return x["steps"][self.idx]
    def invalidate(self):self.required()["approval"]=None;self.review.setChecked(False)
    def refresh(self):
        x=self.required();self.title.setText(x["title"]);self.topic.setText(x["topic"]);self.steps.clear();self.timeline.clear();t=0
        for i,s in enumerate(x["steps"]):
            self.steps.addItem(f'{i+1}. {s["instruction"]} · '+("evidência revisada" if s["observed"] else "pendente"))
            self.timeline.addItem(f'{t:.1f}–{t+s["duration"]:.1f}s · {s["caption"]} · '+("WAV" if s["audio"] else "sem voz"));t+=s["duration"]
        self.quizzes.clear()
        for q in x["quiz"]:self.quizzes.addItem(q["question"])
        if self.idx is not None and self.idx<len(x["steps"]):self.steps.setCurrentRow(self.idx);self.render_step()
        self.status.setText(f'{x["title"]} · revisão {x["revision"]} · {len(x["steps"])} passos · '+("aprovada" if x["approval"] else "em edição"))
    def add_step(self):
        s=step(self.instruction.text(),self.caption.text(),self.expected.text(),self.duration.value());self.required()["steps"].append(s);self.idx=len(self.lesson["steps"])-1;self.invalidate();self.refresh()
    def update_step(self):
        s=self.current();new=step(self.instruction.text(),self.caption.text(),self.expected.text(),self.duration.value())
        for k in ("instruction","caption","expected","duration"):s[k]=new[k]
        s["observed"]=False;self.invalidate();self.refresh()
    def select_step(self):self.idx=self.steps.currentRow();self.render_step()
    def render_step(self):
        s=self.current()
        for field,k in [(self.instruction,"instruction"),(self.caption,"caption"),(self.expected,"expected")]:field.setText(s[k])
        self.duration.setValue(int(s["duration"]));self.demolabel.setText(s["instruction"])
        self.preview.load(self.store.media/s["image"]["file"] if s["image"] else None,s["arrows"])
        self.observed.blockSignals(True);self.observed.setChecked(s["observed"]);self.observed.blockSignals(False)
        self.audio_label.setText("Narração vinculada" if s["audio"] else "Sem narração; importe WAV autorizado.")
    def move(self,n):
        s=self.current();i=self.idx+n
        if 0<=i<len(self.lesson["steps"]):self.lesson["steps"][self.idx],self.lesson["steps"][i]=self.lesson["steps"][i],s;self.idx=i;self.invalidate();self.refresh()
    def select_timeline(self):
        self.idx=self.timeline.currentRow();self.render_step()
    def remove_step(self):
        self.current();self.lesson["steps"].pop(self.idx);self.idx=None;self.invalidate();self.refresh()
    def save(self):
        x=self.required();x["title"]=self.title.text().strip();x["topic"]=self.topic.text().strip();self.lesson=self.store.save(x);self.refresh_library();self.refresh()
    def rights(self):
        rights,ok=QInputDialog.getItem(self,"Direitos","Confirme os direitos da mídia:",["own","authorized","public-domain"],0,False)
        if not ok:return None
        origin,ok=QInputDialog.getText(self,"Origem","Ferramenta / autoria / autorização:")
        return (rights,origin) if ok else None
    def import_image(self):
        self.current();f,_=QFileDialog.getOpenFileName(self,"Captura de passo real","","Imagens (*.png *.jpg *.jpeg *.webp)")
        if not f:return
        r=self.rights()
        if r:self.set_image(f,*r)
    def set_image(self,f,rights,origin):
        s=self.current();s["image"]=self.store.import_image(f,rights,origin);s["arrows"]=[];s["observed"]=False;self.invalidate();self.refresh()
    def capture_own(self):
        self.current()
        if QMessageBox.question(self,"Captura local","Capturar somente a aba Biblioteca deste PROFDIGITAL?")!=QMessageBox.StandardButton.Yes:return
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"capture.png";self.tabs.widget(0).grab().save(str(p));self.set_image(p,"own","Captura autorizada da aba Biblioteca do PROFDIGITAL")
    def add_arrow(self,a):
        s=self.current()
        if not s["image"] or len(s["arrows"])>=20 or a[:2]==a[2:]:raise ValueError("Seta inválida")
        s["arrows"].append(a);s["observed"]=False;self.invalidate();self.refresh()
    def clear_arrows(self):
        s=self.current();s["arrows"]=[];s["observed"]=False;self.invalidate();self.refresh()
    def mark_observed(self,v):
        s=self.current()
        if v and not s["image"]:self.observed.blockSignals(True);self.observed.setChecked(False);self.observed.blockSignals(False);raise ValueError("Importe a evidência")
        s["observed"]=v;self.invalidate();self.refresh()
    def import_audio(self):
        self.current();f,_=QFileDialog.getOpenFileName(self,"Narração autorizada","","WAV PCM (*.wav)")
        if f:
            r=self.rights()
            if r:self.current()["audio"]=self.store.import_audio(f,*r);self.invalidate();self.refresh()
    def remove_audio(self):self.current()["audio"]=None;self.invalidate();self.refresh()
    def add_quiz(self):
        x=self.required();q={"question":self.question.text(),"options":[v.strip() for v in self.options.text().split("|")],"correct":self.correct.value()-1};candidate=json.loads(json.dumps(x));candidate["approval"]=None;candidate["quiz"].append(q);validate(candidate,self.store.media);x["quiz"].append(q);self.invalidate();self.refresh()
    def remove_quiz(self):
        x=self.required();i=self.quizzes.currentRow()
        if i<0:raise ValueError("Selecione uma pergunta")
        x["quiz"].pop(i);self.invalidate();self.refresh()
    def quiz_try(self):
        i=self.quizzes.currentRow()
        if i<0:raise ValueError("Selecione pergunta")
        q=self.lesson["quiz"][i];a,ok=QInputDialog.getItem(self,q["question"],"Escolha:",q["options"],0,False)
        if ok:self.status.setText("Correto!" if q["options"].index(a)==q["correct"] else "Revise a lição e tente novamente.")
    def approve(self):
        if not self.review.isChecked():raise ValueError("Confirme a revisão final")
        x=self.required();x["title"]=self.title.text().strip();x["topic"]=self.topic.text().strip();self.lesson=self.store.save(x,True);self.refresh_library();self.refresh();self.outlog.setPlainText("Revisão vinculada ao hash da aula. Alterações exigem nova revisão.")
    def export_dialog(self):
        x=self.required();folder=QFileDialog.getExistingDirectory(self,"Pasta para exportação")
        if not folder:return
        self.start_export(folder,self.video.isChecked())
    def audit_dialog(self):
        folder=QFileDialog.getExistingDirectory(self,"Pasta de pacote exportado")
        if folder:self.start_audit(folder,self.audit_pin.isChecked())
    def start_audit(self,folder,pin=False):
        if (self.audit_worker and self.audit_worker.isRunning()) or (self.worker and self.worker.isRunning()):raise ValueError("Operação local ativa")
        expected=json.loads(json.dumps(self.required())) if pin else None
        self.audit_btn.setEnabled(False);self.export_btn.setEnabled(False)
        self.audit_worker=AuditWorker(folder,expected);self.audit_worker.result.connect(self.audit_done);self.audit_worker.error.connect(self.audit_error);self.audit_worker.start()
        self.status.setText("Verificando integridade local; nenhuma alteração de arquivos.")
    def audit_done(self,r):
        self.outlog.setPlainText(json.dumps(r,ensure_ascii=False,indent=2));self.status.setText("Integridade do pacote verificada localmente; não é assinatura.");self.audit_btn.setEnabled(True);self.export_btn.setEnabled(True)
    def audit_error(self,message):
        self.outlog.setPlainText("HOLD: "+message);self.status.setText("Verificação recusada.");self.audit_btn.setEnabled(True);self.export_btn.setEnabled(True)
    def start_export(self,folder,video):
        if self.audit_worker and self.audit_worker.isRunning():raise ValueError("Verificação ativa")
        if self.worker and self.worker.isRunning():raise ValueError("Exportação ativa")
        self.audit_btn.setEnabled(False);self.export_btn.setEnabled(False);self.worker=Worker(self.store,json.loads(json.dumps(self.required())),folder,video);self.worker.error.connect(self.export_error);self.worker.result.connect(self.export_done);self.worker.start()
    def export_error(self,s):self.audit_btn.setEnabled(True);self.status.setText("Falha de exportação: "+s);self.export_btn.setEnabled(True)
    def export_done(self,p,r):self.audit_btn.setEnabled(True);self.outlog.setPlainText("Exportação local: "+str(p)+"\n"+json.dumps(r,ensure_ascii=False,indent=2));self.status.setText("Material exportado; não publicado.");self.export_btn.setEnabled(True)
    def closeEvent(self,e):
        if self.audit_worker and self.audit_worker.isRunning():e.ignore();self.status.setText("Aguarde a verificação.");return
        if self.worker and self.worker.isRunning():e.ignore();self.status.setText("Aguarde a exportação.");return
        super().closeEvent(e)
def main():
    import argparse
    parser=argparse.ArgumentParser(description="PROFDIGITAL P07 - candidato local")
    parser.add_argument("--version",action="version",version="PROFDIGITAL 0.2.0 candidato")
    parser.add_argument("--profile",type=Path,default=BASE/"dados-r011-candidate",help="pasta de perfil escolhida")
    args=parser.parse_args()
    app=QApplication([sys.argv[0]]);app.setApplicationName("PROFDIGITAL")
    folder=args.profile
    w=App(Store(folder));w.show();return app.exec()
if __name__=="__main__":raise SystemExit(main())

