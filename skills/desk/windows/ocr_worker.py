"""One CPU recognizer per visible Windows session. Exchange PNG and JSON bytes only."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from multiprocessing.connection import Client,Listener

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desk_openvino as engine


def endpoint(session):
    return r"\\.\pipe\desk-ocr-"+session


def start(state,session,flags):
    if not engine.enabled():return False
    (state/"ocr.auth").write_bytes(os.urandom(32))
    (state/"ocr-ready").unlink(missing_ok=True)
    with (state/"ocr-worker.log").open("ab") as log:
        proc=subprocess.Popen([engine.PYTHON,"-I","-B","-X","utf8",Path(__file__).resolve(),
                               str(state),session],stdin=subprocess.DEVNULL,
                              stdout=log,stderr=log,creationflags=flags)
    (state/"ocr.pid").write_text(str(proc.pid))
    return True


def serve(state,session):
    def watch():
        while True:
            time.sleep(.4)
            try:
                if ((state/"stopped").exists() or (state/"panel-close").exists()
                        or json.loads((state/"session.json").read_text(encoding="utf8"))["id"]!=session
                        or time.time()-(state/"heartbeat").stat().st_mtime>10):
                    os._exit(0)
            except (OSError,ValueError,KeyError):os._exit(0)
    threading.Thread(target=watch,daemon=True).start()
    key=(state/"ocr.auth").read_bytes()
    model=engine.load_engine()
    with Listener(endpoint(session),family="AF_PIPE",authkey=key) as listener:
        (state/"ocr-ready").write_text(session)
        while True:
            try:
                with listener.accept() as conn:
                    if not conn.poll(3):continue
                    data=conn.recv_bytes(128*1024*1024)
                    rows=engine.read(model,io.BytesIO(data))
                    conn.send_bytes(json.dumps(rows).encode())
            except (OSError,EOFError,ValueError):continue


def recognize(state,session,path,bounds,check_stop,alive):
    from PIL import Image
    deadline=time.monotonic()+20
    while True:
        check_stop()
        if not alive() or time.monotonic()>deadline:raise TimeoutError("OCR 준비 실패")
        try:
            if (state/"ocr-ready").read_text()==session:break
        except FileNotFoundError:pass
        time.sleep(.05)
    with Client(endpoint(session),family="AF_PIPE",authkey=(state/"ocr.auth").read_bytes()) as conn:
        data=path.read_bytes()
        conn.send_bytes(data)
        while not conn.poll(.05):
            check_stop()
            if time.monotonic()>deadline:raise TimeoutError("OCR 시간 초과")
        rows=json.loads(conn.recv_bytes(8*1024*1024))
    check_stop()
    engine.validate_rows(rows)
    with Image.open(io.BytesIO(data)) as im:w,h=im.size
    if list(bounds[2:])!=[w,h]:raise ValueError("캡처 크기 변경")
    result=[]
    for x,y,width,height,text in rows:
        if x+width>w or y+height>h:raise ValueError("OCR 영역 초과")
        result.append({"box":[bounds[0]+x,bounds[1]+y,width,height],"text":text})
    return result


if __name__=="__main__":
    serve(Path(sys.argv[1]),sys.argv[2])
