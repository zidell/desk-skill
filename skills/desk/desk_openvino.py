"""Shared local OCR environment. Network access is confined to setup."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request

HOME=Path.home()/".cache/desk/openvino-v1"
PYTHON=HOME/("env/Scripts/python.exe" if os.name=="nt" else "env/bin/python")
MODELS={
    "det/ch_PP-OCRv5_det_mobile.onnx":"4d97c44a20d30a81aad087d6a396b08f786c4635742afc391f6621f5c6ae78ae",
    "rec/korean_PP-OCRv5_rec_mobile.onnx":"cd6e2ea50f6943ca7271eb8c56a877a5a90720b7047fe9c41a2e541a25773c9b",
}
READY=HOME/"ready"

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
    HOME.mkdir(parents=True,exist_ok=True,mode=0o700)
    READY.unlink(missing_ok=True)
    if os.name=="nt":windows_runtime()
    else:linux_runtime()
    for name,digest in MODELS.items():
        path=HOME/Path(name).name
        if valid(path,digest):continue
        url="https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/PP-OCRv5/"+name
        with tempfile.TemporaryDirectory(dir=HOME) as tmp:
            target=Path(tmp)/path.name
            urllib.request.urlretrieve(url,target)
            if not valid(target,digest):raise RuntimeError("OCR 모델 체크섬 불일치")
            target.replace(path)
    subprocess.run([PYTHON,"-I","-B",Path(__file__).resolve(),"--test"],check=True,timeout=90)
    READY.write_text("PP-OCRv5 · OpenVINO\n")


def enabled():
    return (os.environ.get("DESK_OCR_ENGINE","auto") not in ("tesseract","winrt")
            and READY.is_file() and PYTHON.is_file())


def validate_rows(rows):
    if not isinstance(rows,list):raise ValueError("OCR 응답 오류")
    for row in rows:
        if (not isinstance(row,list) or len(row)!=5 or not isinstance(row[4],str)
                or not row[4].strip() or any(c in row[4] for c in "\t\r\n")
                or not all(isinstance(n,int) for n in row[:4])
                or min(row[:2])<0 or min(row[2:4])<=0):
            raise ValueError("OCR 좌표 오류")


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
            rows=read(engine,request["path"])
            print(json.dumps({"request_id":request["request_id"],"rows":rows}),file=reply,flush=True)


if __name__=="__main__":main()
