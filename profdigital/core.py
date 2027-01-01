"""Local-only evidence-first lesson authoring; no screen scraping, automation or uploads."""
from __future__ import annotations
import hashlib, json, os, re, secrets, shutil, subprocess, tempfile, wave, math, html
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SCHEMA="profdigital.lesson/1"
MAX_IMAGE=40*1024*1024
def sha(b): return hashlib.sha256(b).hexdigest()
def canonical(x): return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def fail(v,m):
    if not v: raise ValueError(m)
def text(x,n=1000):
    fail(isinstance(x,str) and 0<len(x.strip())<=n and not any(ord(c)<32 and c not in "\n\t" for c in x),"Texto inválido")
    return x.strip()
def identifier(x):
    fail(isinstance(x,str) and re.fullmatch(r"[a-f0-9]{32}",x),"Identificador inválido")
    return x
def num(x,lo,hi):
    fail(type(x) in (int,float) and math.isfinite(x) and lo<=x<=hi,"Valor fora dos limites")
    return x
def digest_lesson(x):
    return sha(canonical({k:v for k,v in x.items() if k not in ("approval","revision")}))
def asset(path,rights,origin):
    fail(rights in ("own","authorized","public-domain"),"Direitos não confirmados")
    return {"file":path.name,"sha256":sha(path.read_bytes()),"rights":rights,"origin":text(origin,400)}
def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,n=tempfile.mkstemp(dir=path.parent,prefix=".write-")
    try:
        with os.fdopen(fd,"wb") as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(n,path)
    finally:
        if Path(n).exists():Path(n).unlink()
def secure_file(root,name):
    fail(isinstance(name,str) and re.fullmatch(r"[a-f0-9]{64}\.(png|wav)",name),"Nome de mídia inválido")
    p=root/name; fail(p.is_file() and not p.is_symlink() and p.resolve().parent==root.resolve(),"Mídia ausente ou não canônica")
    return p
def audio_duration(p):
    with wave.open(str(p),"rb") as f:
        fail(f.getcomptype()=="NONE" and f.getnchannels() in (1,2) and f.getsampwidth() in (1,2,3,4) and 8000<=f.getframerate()<=96000,"WAV PCM inválido")
        d=f.getnframes()/f.getframerate()
    fail(.01<=d<=120,"Narração deve ter até 120 segundos")
    return d
def validate(lesson,media=None,require_evidence=False):
    fail(isinstance(lesson,dict) and set(lesson)=={"schema","id","title","topic","revision","steps","quiz","approval"} and lesson["schema"]==SCHEMA,"Esquema de aula inválido")
    identifier(lesson["id"]);text(lesson["title"],160);text(lesson["topic"],160)
    fail(type(lesson["revision"]) is int and lesson["revision"]>=0,"Revisão inválida")
    steps=lesson["steps"];fail(isinstance(steps,list) and len(steps)<=100,"Até 100 passos")
    ids=set()
    for s in steps:
        fail(isinstance(s,dict) and set(s)=={"id","instruction","caption","duration","image","audio","arrows","observed","expected"},"Passo inválido")
        ident=identifier(s["id"]);fail(ident not in ids,"Passo duplicado");ids.add(ident)
        text(s["instruction"]);text(s["caption"],200);text(s["expected"]);num(s["duration"],1,120)
        fail(type(s["observed"]) is bool and isinstance(s["arrows"],list) and len(s["arrows"])<=20,"Anotação inválida")
        for a in s["arrows"]:
            fail(isinstance(a,list) and len(a)==4,"Seta inválida")
            for v in a:num(v,0,1)
            fail((a[0],a[1])!=(a[2],a[3]),"Seta sem comprimento")
        for kind in ("image","audio"):
            a=s[kind]
            if a is None:continue
            fail(isinstance(a,dict) and set(a)=={"file","sha256","rights","origin"} and a["rights"] in ("own","authorized","public-domain") and re.fullmatch(r"[a-f0-9]{64}",a["sha256"]),"Mídia sem proveniência")
            text(a["origin"],400)
            fail(a["file"]==a["sha256"]+(".png" if kind=="image" else ".wav"),"Hash de mídia divergente")
            if media is not None:
                p=secure_file(media,a["file"]);fail(sha(p.read_bytes())==a["sha256"],"Mídia adulterada")
                if kind=="audio":fail(audio_duration(p)<=s["duration"]+.05,"Narração maior que o passo")
        if require_evidence:fail(s["observed"] and s["image"] is not None,"Passo sem evidência revisada")
    fail(isinstance(lesson["quiz"],list) and len(lesson["quiz"])<=30,"Quiz inválido")
    for q in lesson["quiz"]:
        fail(isinstance(q,dict) and set(q)=={"question","options","correct"} and isinstance(q["options"],list) and 2<=len(q["options"])<=6 and type(q["correct"]) is int and 0<=q["correct"]<len(q["options"]),"Questão inválida")
        text(q["question"],500)
        for a in q["options"]:text(a,200)
        fail(len(set(q["options"]))==len(q["options"]),"Alternativas duplicadas")
    approval=lesson["approval"]
    fail(approval is None or isinstance(approval,dict) and set(approval)=={"digest","reviewed"} and approval["reviewed"] is True and approval["digest"]==digest_lesson(lesson),"Revisão vencida")
    if require_evidence:fail(bool(steps),"Aula vazia")
    return lesson
class Store:
    def __init__(self,root):
        self.root=Path(root).resolve();self.root.mkdir(parents=True,exist_ok=True)
        self.media=self.root/"media";self.media.mkdir(exist_ok=True)
        self.lessons=self.root/"lessons";self.lessons.mkdir(exist_ok=True)
        fail(self.media.resolve().parent==self.root and self.lessons.resolve().parent==self.root,"Pastas não canônicas")
    def create(self,title,topic):
        x={"schema":SCHEMA,"id":secrets.token_hex(16),"title":text(title,160),"topic":text(topic,160),"revision":0,"steps":[],"quiz":[],"approval":None}
        p=self.lessons/(x["id"]+".json");fail(not p.exists(),"Aula existente");atomic(p,canonical(x));return x
    def list(self):
        return [self.load(p.stem) for p in sorted(self.lessons.glob("*.json")) if re.fullmatch(r"[a-f0-9]{32}",p.stem)]
    def load(self,i):
        p=self.lessons/(identifier(i)+".json");fail(p.is_file() and not p.is_symlink() and p.resolve().parent==self.lessons.resolve(),"Aula não localizada")
        return validate(json.loads(p.read_text(encoding="utf-8")),self.media)
    def save(self,x,review=False):
        i=identifier(x["id"]); lock=self.lessons/(i+".lock")
        try:fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        except FileExistsError:raise ValueError("Aula em gravação ou recuperação manual necessária")
        try:
            os.close(fd)
            old=self.load(i);fail(x["revision"]==old["revision"],"Revisão concorrente; recarregue")
            out=json.loads(canonical(x));out["revision"]+=1;out["approval"]=None
            validate(out,self.media,review)
            if review:out["approval"]={"digest":digest_lesson(out),"reviewed":True}
            atomic(self.lessons/(out["id"]+".json"),canonical(out));return out
        finally:lock.unlink()
    def import_image(self,source,rights,origin):
        fail(rights in ("own","authorized","public-domain"),"Direitos não confirmados");text(origin,400)
        source=Path(source);fail(source.is_file() and source.stat().st_size<=MAX_IMAGE,"Imagem acima do limite")
        with Image.open(source) as im:
            fail(im.format in ("PNG","JPEG","WEBP") and im.width*im.height<=20_000_000 and not getattr(im,"is_animated",False),"Imagem não suportada")
            im=im.convert("RGB")
            import io
            b=io.BytesIO();im.save(b,"PNG");raw=b.getvalue()
        p=self.media/(sha(raw)+".png")
        if not p.exists():atomic(p,raw)
        fail(not p.is_symlink() and sha(p.read_bytes())==sha(raw),"Mídia adulterada")
        return asset(p,rights,origin)
    def import_audio(self,source,rights,origin):
        fail(rights in ("own","authorized","public-domain"),"Direitos não confirmados");text(origin,400)
        p=Path(source);fail(p.is_file() and p.stat().st_size<=30*1024*1024,"Áudio acima do limite");audio_duration(p)
        b=p.read_bytes();dst=self.media/(sha(b)+".wav")
        if not dst.exists():atomic(dst,b)
        fail(not dst.is_symlink() and sha(dst.read_bytes())==sha(b),"Mídia adulterada")
        return asset(dst,rights,origin)
def step(instruction,caption,expected,duration):
    return {"id":secrets.token_hex(16),"instruction":text(instruction),"caption":text(caption,200),"expected":text(expected),"duration":num(duration,1,120),"image":None,"audio":None,"arrows":[],"observed":False}
def render(store,s,size=(960,540)):
    from PIL import ImageOps
    W,H=size;im=Image.new("RGB",size,(9,24,36));draw=ImageDraw.Draw(im)
    src=Image.open(secure_file(store.media,s["image"]["file"]));src.thumbnail((W-32,H-100))
    x=(W-src.width)//2;y=(H-100-src.height)//2+12;im.paste(src,(x,y))
    for a in s["arrows"]:
        x1,y1,x2,y2=x+a[0]*src.width,y+a[1]*src.height,x+a[2]*src.width,y+a[3]*src.height
        draw.line((x1,y1,x2,y2),fill="#49d7ed",width=5);ang=math.atan2(y2-y1,x2-x1)
        draw.polygon([(x2,y2),(x2-20*math.cos(ang-.5),y2-20*math.sin(ang-.5)),(x2-20*math.cos(ang+.5),y2-20*math.sin(ang+.5))],fill="#49d7ed")
    font=ImageFont.load_default(size=18);draw.rectangle((0,H-84,W,H),fill="#122b38")
    import textwrap
    draw.multiline_text((16,H-78),"\n".join(textwrap.wrap(s["caption"],width=85)[:3]),fill="#e8f5fa",font=font,spacing=3)
    return im
def timestamp(sec):
    n=round(sec*1000);h,n=divmod(n,3600000);m,n=divmod(n,60000);s,n=divmod(n,1000);return f"{h:02}:{m:02}:{s:02},{n:03}"
def ff(cmd,cwd,timeout=180):
    res=subprocess.run(cmd,cwd=cwd,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,check=False)
    if res.returncode:raise RuntimeError(res.stderr[-1200:])
    return res.stdout
def export(store,lesson,out_parent,video=True):
    persisted=store.load(lesson["id"]);fail(persisted==lesson,"Salve a revisão antes de exportar")
    validate(lesson,store.media,True);fail(lesson["approval"] is not None,"Revise e aprove a aula antes de exportar")
    out_parent=Path(out_parent).resolve();fail(out_parent.is_dir(),"Selecione pasta de saída")
    target=out_parent/("aula-"+lesson["id"]+"-r"+str(lesson["revision"]))
    fail(not target.exists(),"Exportação existente; não sobrescreve")
    total=sum(s["duration"] for s in lesson["steps"]);fail(total<=3600,"Aula acima de 1h")
    has_audio=any(s["audio"] is not None for s in lesson["steps"])
    with tempfile.TemporaryDirectory(dir=out_parent,prefix=".profdigital-") as tmp:
        d=Path(tmp);final=d/"final";final.mkdir();rows=[];vtt=[];t=0;clips=[]
        for i,s in enumerate(lesson["steps"],1):
            name=f"passo-{i:03}.png";render(store,s).save(final/name)
            rows.append(f"{i}\n{timestamp(t)} --> {timestamp(t+s['duration'])}\n{s['caption'].replace('-->','→')}\n");vtt.append(f"{timestamp(t).replace(chr(44),chr(46))} --> {timestamp(t+s['duration']).replace(chr(44),chr(46))}\n{html.escape(s['caption'].replace('-->','→'))}\n");t+=s["duration"]
            if video:
                bin=shutil.which("ffmpeg");fail(bin is not None,"FFmpeg não localizado")
                clip=f"clip-{i:03}.mp4";clips.append(clip)
                inp=([ "-i",str(secure_file(store.media,s["audio"]["file"]))] if s["audio"] else ["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]) if has_audio else []
                aud=["-af","apad","-c:a","aac","-ar","48000","-ac","2"] if has_audio else ["-an"]
                ff([bin,"-hide_banner","-loglevel","error","-nostdin","-loop","1","-framerate","25","-i",str(final/name),*inp,"-t",str(s["duration"]),"-c:v","libx264","-pix_fmt","yuv420p","-r","25",*aud,"-threads","2",clip],d)
        (final/"legendas.srt").write_text("\n".join(rows),encoding="utf-8")
        (final/"legendas.vtt").write_text("WEBVTT\n\n"+"\n".join(vtt),encoding="utf-8")
        esc=html.escape;items=[]
        for i,s in enumerate(lesson["steps"],1):
            items.append(f'<article><h2>{i}. {esc(s["instruction"])}</h2><img src="passo-{i:03}.png"><p>{esc(s["caption"])}</p><p>Resultado observado: {esc(s["expected"])}</p><small>Origem: {esc(s["image"]["origin"])} · {esc(s["image"]["rights"])}</small></article>')
        quiz="".join("<li>"+esc(q["question"])+"<ol>"+"".join("<li>"+esc(o)+"</li>" for o in q["options"])+"</ol></li>" for q in lesson["quiz"])
        (final/"material.html").write_text('<!doctype html><meta charset="utf-8"><title>'+esc(lesson["title"])+'</title><style>body{max-width:900px;margin:auto;font:18px system-ui}img{max-width:100%}article{margin:2rem 0}</style><h1>'+esc(lesson["title"])+"</h1>"+"".join(items)+"<h2>Exercícios</h2><ol>"+quiz+"</ol>",encoding="utf-8")
        (final/"aula.json").write_bytes(canonical(lesson))
        measured=None;audio_tracks=None
        if video:
            (d/"lista.txt").write_text("\n".join("file '"+n+"'" for n in clips),encoding="utf-8")
            ff([bin,"-hide_banner","-loglevel","error","-nostdin","-f","concat","-safe","1","-i","lista.txt","-c","copy",str(final/"aula.mp4")],d)
            probe=shutil.which("ffprobe");fail(probe is not None,"FFprobe não localizado")
            measured=float(ff([probe,"-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(final/"aula.mp4")],d))
            streams=json.loads(ff([probe,"-v","error","-show_entries","stream=codec_type","-of","json",str(final/"aula.mp4")],d))["streams"]
            audio_tracks=sum(x["codec_type"]=="audio" for x in streams)
            fail(audio_tracks==int(has_audio) and sum(x["codec_type"]=="video" for x in streams)==1,"Faixas de video/audio divergentes")
            fail(abs(measured-total)<=max(.15,.06*len(clips)),"Duração exportada divergente")
        receipt={"schema":"profdigital.export/1","lessonId":lesson["id"],"revision":lesson["revision"],"lessonSha":digest_lesson(lesson),"duration":total,"videoDuration":measured,"videoGenerated":video,"audioTracks":audio_tracks,"audioMode":("wav-linked" if has_audio else "silent") if video else "not-rendered","published":False,"files":[{"path":p.name,"sha256":sha(p.read_bytes()),"bytes":p.stat().st_size} for p in sorted(final.iterdir())]}
        (final/"recibo.json").write_bytes(canonical(receipt));verify_export(final,lesson);fail(not target.exists(),"Destino existente");final.rename(target)
    return target,receipt



def _read_unique_json(path,limit,with_hash=False):
    def pairs(values):
        out={}
        for k,v in values:
            fail(k not in out,"JSON com chave duplicada");out[k]=v
        return out
    def bad_constant(_):raise ValueError("Número não finito")
    with path.open("rb") as f:raw=f.read(limit+1)
    fail(len(raw)<=limit,"JSON acima do limite")
    value=json.loads(raw.decode("utf8"),object_pairs_hook=pairs,parse_constant=bad_constant)
    return (value,sha(raw)) if with_hash else value

def verify_export(folder,expected_lesson=None):
    """Read-only integrity audit of local export files, not proof of authorship. """
    root=Path(folder)
    fail(root.is_dir() and not root.is_symlink() and not root.is_junction(),"Pasta de exportação inválida")
    root=root.resolve()
    def local(name):
        fail(isinstance(name,str) and re.fullmatch(r"(recibo\.json|aula\.json|aula\.mp4|legendas\.(srt|vtt)|material\.html|passo-[0-9]{3}\.png)",name),"Nome de saída inválido")
        p=root/name
        fail(p.is_file() and not p.is_symlink() and not p.is_junction() and p.resolve().parent==root,"Arquivo de saída ausente ou não canônico")
        return p
    r,rsha=_read_unique_json(local("recibo.json"),2*1024*1024,True)
    fail(type(r) is dict and set(r)=={"schema","lessonId","revision","lessonSha","duration","videoDuration","videoGenerated","audioTracks","audioMode","published","files"} and r["schema"]=="profdigital.export/1" and r["published"] is False,"Recibo de exportação inválido")
    identifier(r["lessonId"]);fail(type(r["revision"]) is int and r["revision"]>=0,"Revisão inválida")
    fail(type(r["lessonSha"]) is str and re.fullmatch(r"[a-f0-9]{64}",r["lessonSha"]),"Digest da aula inválido")
    total=num(r["duration"],1,3600);fail(type(r["videoGenerated"]) is bool,"Modo de vídeo inválido")
    lesson=validate(_read_unique_json(local("aula.json"),4*1024*1024),require_evidence=True)
    fail(lesson["approval"] is not None and lesson["id"]==r["lessonId"] and lesson["revision"]==r["revision"] and digest_lesson(lesson)==r["lessonSha"],"Aula/revisão não corresponde ao recibo")
    fail(math.isclose(sum(x["duration"] for x in lesson["steps"]),total,rel_tol=1e-12),"Duração da aula divergente")
    matched=None
    if expected_lesson is not None:
        validate(expected_lesson,require_evidence=True)
        fail(expected_lesson==lesson,"Aula exportada difere da revisão esperada")
        matched=True
    has_audio=any(x["audio"] is not None for x in lesson["steps"])
    names={"aula.json","legendas.srt","legendas.vtt","material.html",*(f"passo-{i:03}.png" for i in range(1,len(lesson["steps"])+1))}
    if r["videoGenerated"]:
        names.add("aula.mp4");measured=num(r["videoDuration"],.01,3606)
        fail(abs(measured-total)<=max(.15,.06*len(lesson["steps"])) and type(r["audioTracks"]) is int and r["audioTracks"]==int(has_audio) and r["audioMode"]==("wav-linked" if has_audio else "silent"),"Metadados de vídeo divergentes")
    else:fail(r["videoDuration"] is None and r["audioTracks"] is None and r["audioMode"]=="not-rendered","Metadados de material sem vídeo divergentes")
    entries=r["files"]
    fail(type(entries) is list and len(entries)==len(names),"Manifesto incompleto")
    seen=set()
    for x in entries:
        fail(type(x) is dict and set(x)=={"path","sha256","bytes"} and type(x["path"]) is str and x["path"] in names and x["path"] not in seen,"Entrada de manifesto inválida")
        fail(type(x["sha256"]) is str and re.fullmatch(r"[a-f0-9]{64}",x["sha256"]) and type(x["bytes"]) is int and 0<=x["bytes"]<=20*1024**3,"Metadados de arquivo inválidos")
        seen.add(x["path"]);p=local(x["path"])
        fail(p.stat().st_size==x["bytes"],"Tamanho divergente: "+x["path"])
        h=hashlib.sha256();n=0
        with p.open("rb") as f:
            for b in iter(lambda:f.read(1024*1024),b""):
                n+=len(b);fail(n<=x["bytes"],"Arquivo mudou durante leitura");h.update(b)
        fail(n==x["bytes"] and h.hexdigest()==x["sha256"],"Hash divergente: "+x["path"])
    fail(seen==names and {p.name for p in root.iterdir()}==names|{"recibo.json"},"Arquivos de exportação ausentes ou adicionais")
    _,endsha=_read_unique_json(local("recibo.json"),2*1024*1024,True)
    fail(rsha==endsha,"Recibo mudou durante verificação")
    return {"schema":"profdigital.export-integrity/1","integrity":True,"filesVerified":len(seen),"lessonSha":r["lessonSha"],"revision":r["revision"],"matchedExpectedRevision":matched,"videoGenerated":r["videoGenerated"],"receiptSha":rsha,"scope":"Integridade local e consistência declarada. Não é assinatura, auditoria de direitos, prova de autoria ou revalidação audiovisual."}
