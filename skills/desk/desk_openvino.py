"""Shared local OCR environment. Network access is confined to setup."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request

HOME=Path.home()/".cache/desk/openvino-v1"
PYTHON=HOME/("env/Scripts/python.exe" if os.name=="nt" else "env/bin/python")
MODELS={
    "det/ch_PP-OCRv5_det_mobile.onnx":"4d97c44a20d30a81aad087d6a396b08f786c4635742afc391f6621f5c6ae78ae",
    "rec/korean_PP-OCRv5_rec_mobile.onnx":"cd6e2ea50f6943ca7271eb8c56a877a5a90720b7047fe9c41a2e541a25773c9b",
}
READY=HOME/"ready"
# Python 3.13 turns 0o700 into an owner-only ACL on Windows. Created by an elevated
# process it locks out the same user's normal shell, so inherit the profile ACL there.
PRIVATE=0o777 if os.name=="nt" else 0o700

def valid(path,digest):
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==digest

def linux_runtime():
    env={**os.environ,"UV_CACHE_DIR":str(HOME/"cache"),"UV_PYTHON_INSTALL_DIR":str(HOME/"python")}
    uv=shutil.which("uv")
    if not uv:
        uv=HOME/"tools/bin/uv"
        if not uv.is_file():
            subprocess.run([sys.executable,"-m","pip","install","--target",str(HOME/"tools"),"uv==0.14.0"],check=True)
    if not PYTHON.is_file():
        subprocess.run([uv,"venv","--python","3.12",HOME/"env"],env=env,check=True)
    subprocess.run([uv,"pip","install","--python",PYTHON,"rapidocr==3.10.1","openvino==2026.5.1",
                    "pillow==13.0.0"],env=env,check=True)


def windows_runtime():
    # Keep setup independent of shell shims and the running desk environment.
    env={**os.environ,"PATH":os.pathsep.join([str(Path(sys._base_executable).parent),
                                             str(Path(os.environ["SystemRoot"])/"System32"),os.environ["SystemRoot"]])}
    if not PYTHON.is_file():
        subprocess.run([sys._base_executable,"-m","venv","--without-pip",HOME/"env"],env=env,check=True)
    subprocess.run([sys.executable,"-m","pip","--python",PYTHON,"install","--disable-pip-version-check",
                    "rapidocr==3.10.1","openvino==2026.5.1","pillow==13.0.0"],check=True,env=env)


def install():
    HOME.mkdir(parents=True,exist_ok=True,mode=PRIVATE)
    READY.unlink(missing_ok=True)
    if os.name=="nt":windows_runtime()
    else:linux_runtime()
    for name,digest in MODELS.items():
        path=HOME/Path(name).name
        if valid(path,digest):continue
        url="https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/PP-OCRv5/"+name
        # A temporary directory would leave its restrictive ACL on the moved model.
        target=path.with_name(path.name+".part")
        try:
            urllib.request.urlretrieve(url,target)
            if not valid(target,digest):raise RuntimeError("OCR 모델 체크섬 불일치")
            target.replace(path)
        finally:target.unlink(missing_ok=True)
    subprocess.run([PYTHON,"-I","-B",Path(__file__).resolve(),"--test"],check=True,timeout=90)
    READY.write_text("PP-OCRv5 · OpenVINO\n")


def enabled():
    try:
        return (os.environ.get("DESK_OCR_ENGINE","auto") not in ("tesseract","winrt")
                and READY.is_file() and PYTHON.is_file())
    except PermissionError:return False


def validate_rows(rows):
    if not isinstance(rows,list):raise ValueError("OCR 응답 오류")
    for row in rows:
        if (not isinstance(row,list) or len(row)!=5 or not isinstance(row[4],str)
                or not row[4].strip() or any(c in row[4] for c in "\t\r\n")
                or not all(isinstance(n,int) for n in row[:4])
                or min(row[:2])<0 or min(row[2:4])<=0):
            raise ValueError("OCR 좌표 오류")


class LineRecognizer:
    """Recognize each line on its own, in parallel, and reuse exact repeats.

    The stock recognizer pads six lines to the widest one, so one edited line
    changes the model input of its neighbours. A fixed width per line makes the
    text depend only on that line's pixels: independent of order and reusable.
    """
    MIN_WIDTH=320  # The model's nominal width. Tighter padding altered short labels.
    STEP=32
    LIMIT=2048

    def __init__(self,stock):
        from collections import OrderedDict
        import openvino
        self.decode=stock.postprocess_op
        model=openvino.Core().compile_model(stock.session.model,"CPU",
            {"PERFORMANCE_HINT":"THROUGHPUT","INFERENCE_PRECISION_HINT":"f32"})
        self.queue=openvino.AsyncInferQueue(model)
        self.queue.set_callback(self.done)
        self.entries=OrderedDict()
        self.hits=self.total=0

    @staticmethod
    def done(request,job):
        # Callback errors are swallowed by the queue. A missing result is caught below.
        output=request.get_output_tensor(0).data
        job["ids"],job["scores"]=output.argmax(-1),output.max(-1)

    def prepare(self,line):
        import math
        import cv2
        import numpy as np
        h,w=line.shape[:2]
        used=max(1,math.ceil(48*w/h))
        width=max(self.MIN_WIDTH,math.ceil(used/self.STEP)*self.STEP)
        data=np.zeros((1,3,48,width),np.float32)
        data[0,:,:,:used]=(cv2.resize(line,(used,48)).astype(np.float32).transpose(2,0,1)/255-.5)/.5
        return data,w/h,width/48

    def __call__(self,args):
        import time
        import numpy as np
        from rapidocr.ch_ppocr_rec.typings import TextRecOutput
        began=time.perf_counter()
        lines=[args.img] if isinstance(args.img,np.ndarray) else args.img
        keys=[(line.shape,hashlib.sha256(np.ascontiguousarray(line)).digest()) for line in lines]
        fresh={}
        for key,line in zip(keys,lines):
            if key not in self.entries and key not in fresh:
                data,ratio,padded=self.prepare(line)
                fresh[key]={"data":data,"ratio":ratio,"padded":padded}
        # Longest first keeps the last worker from finishing alone.
        for job in sorted(fresh.values(),key=lambda job:-job["data"].shape[3]):
            self.queue.start_async([job["data"]],job)
        self.queue.wait_all()
        found={key:self.entries[key] for key in keys if key in self.entries}
        for key,job in fresh.items():
            if "scores" not in job:raise RuntimeError("OCR 인식 실패")
            decoded,_=self.decode((job["ids"],job["scores"]),False,
                                  wh_ratio_list=[job["ratio"]],max_wh_ratio=job["padded"])
            found[key]=decoded[0]
        for key in keys:
            self.entries[key]=found[key]
            self.entries.move_to_end(key)
        while len(self.entries)>self.LIMIT:self.entries.popitem(last=False)
        self.total+=len(keys)
        self.hits+=len(keys)-len(fresh)
        texts,scores=zip(*(found[key] for key in keys))
        return TextRecOutput(lines,texts,scores,(None,)*len(lines),time.perf_counter()-began)


def load_engine():
    # No model, dictionary or other runtime downloads.
    def offline(event,args):
        if event in ("socket.connect","socket.getaddrinfo"):
            raise PermissionError("오프라인 OCR")
    sys.addaudithook(offline)
    from rapidocr import RapidOCR,EngineType,LangRec,ModelType,OCRVersion
    params={"Global.use_cls":False,"EngineConfig.openvino.inference_num_threads":min(6,os.cpu_count() or 1),
            "Rec.lang_type":LangRec.KOREAN,"Det.limit_side_len":1280,"Det.limit_type":"max"}
    for name,digest in MODELS.items():
        path=HOME/Path(name).name
        if not valid(path,digest):raise ValueError("OCR 모델 체크섬 불일치")
        key=name.split("/")[0].title()+"."
        params.update({key+"model_path":str(path),key+"engine_type":EngineType.OPENVINO,
                       key+"model_type":ModelType.MOBILE,key+"ocr_version":OCRVersion.PPOCRV5})
    engine=RapidOCR(params=params)
    engine.text_rec=LineRecognizer(engine._load_rec_model())
    from PIL import Image,ImageDraw,ImageFont
    sample=Image.new("RGB",(512,100),"white")
    ImageDraw.Draw(sample).text((30,15),"Desk 123",font=ImageFont.load_default(size=48),fill="black")
    if not engine(sample).txts:raise RuntimeError("OCR 자체 검사 실패")
    return engine


def read(engine,path):
    import math
    from PIL import Image
    with Image.open(path) as im:
        w,h=im.size
        result=engine(im.convert("RGB"))
    if result.boxes is None or not result.txts:return []
    rows=[]
    for box,txt in zip(result.boxes,result.txts,strict=True):
        x,y=box.min(axis=0)
        r,b=box.max(axis=0)
        x,y=max(0,math.floor(x)),max(0,math.floor(y))
        rows.append([x,y,min(w,math.ceil(r))-x,min(h,math.ceil(b))-y," ".join(txt.split())])
    return rows


def main():
    import json
    # Reserve stdout for the request protocol, including during native imports.
    with os.fdopen(os.dup(1),"w") as reply:
        os.dup2(2,1)
        engine=load_engine()
        if sys.argv[1:]==["--test"]:return
        for line in sys.stdin:
            request=json.loads(line)
            engine.text_rec.hits=engine.text_rec.total=0
            rows=read(engine,request["path"])
            print(json.dumps({"request_id":request["request_id"],"rows":rows,
                              "hits":engine.text_rec.hits,"inputs":engine.text_rec.total}),file=reply,flush=True)


if __name__=="__main__":main()
