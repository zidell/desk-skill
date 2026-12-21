"""One CPU recognizer per visible Windows session. Exchange PNG and JSON bytes only."""
import hashlib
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


class RowCache:
    """Reuse exact normalized model inputs only, never boxes or decoded labels."""
    def __init__(self, infer, limit=256):
        from collections import OrderedDict
        self.infer = infer
        self.limit = limit
        self.entries = OrderedDict()
        self.hits = self.total = 0

    def __call__(self, batch):
        import numpy as np
        keys = [(row.shape, row.dtype.str, hashlib.sha256(row.tobytes()).digest()) for row in batch]
        values = [self.entries.get(key) for key in keys]
        missing = [i for i, v in enumerate(values) if v is None]
        self.total += len(keys)
        self.hits += len(keys)-len(missing)
        if missing:
            ids, scores = self.infer(batch if len(missing)==len(keys) else batch[missing])
            for i, labels, confidence in zip(missing, ids, scores, strict=True):
                values[i] = (labels.copy(), confidence.copy())
        for key, value in zip(keys, values):
            self.entries[key] = value
            self.entries.move_to_end(key)
            if len(self.entries)>self.limit:
                self.entries.popitem(last=False)
        return tuple(np.stack(column) for column in zip(*values))


def serve(state,session):
    def watch():
        failures=0
        while True:
            time.sleep(.4)
            try:
                if ((state/"stopped").exists() or (state/"panel-close").exists()
                        or not (state/"session.json").exists()):
                    os._exit(0)
                if json.loads((state/"session.json").read_text(encoding="utf8"))["id"]!=session:
                    os._exit(0)
                # The panel replaces its heartbeat file on every tick. A
                # single transient sharing failure does not end the session.
                if time.time()-(state/"heartbeat").stat().st_mtime<=10:
                    failures=0
                    continue
            except (OSError,ValueError,KeyError):pass
            failures+=1
            if failures>=5:
                print("OCR 종료: 패널 상태를 확인하지 못했습니다",file=sys.stderr,flush=True)
                os._exit(0)
    threading.Thread(target=watch,daemon=True).start()
    key=(state/"ocr.auth").read_bytes()
    model=engine.load_engine()
    rec = model.text_rec.session
    cache = RowCache(rec.infer_argmax)
    rec.infer_argmax = cache
    previous=None
    with Listener(endpoint(session),family="AF_PIPE",authkey=key) as listener:
        (state/"ocr-ready").write_text(session)
        while True:
            try:
                with listener.accept() as conn:
                    if not conn.poll(3):continue
                    data=conn.recv_bytes(128*1024*1024)
                    digest=hashlib.sha256(data).digest()
                    cached=previous is not None and previous[0]==digest
                    cache.hits = cache.total = 0
                    if cached:rows=previous[1]
                    else:
                        previous=None
                        rows=engine.read(model,io.BytesIO(data))
                        if rows:previous=(digest,rows)
                    conn.send_bytes(json.dumps({"rows":rows,"cached":cached,"hits":cache.hits,"inputs":cache.total}).encode())
                    del data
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
        response=json.loads(conn.recv_bytes(8*1024*1024))
        if not isinstance(response,dict):raise ValueError("OCR 응답 오류")
        rows=response.get("rows")
    check_stop()
    engine.validate_rows(rows)
    with Image.open(io.BytesIO(data)) as im:w,h=im.size
    if list(bounds[2:])!=[w,h]:raise ValueError("캡처 크기 변경")
    result=[]
    for x,y,width,height,text in rows:
        if x+width>w or y+height>h:raise ValueError("OCR 영역 초과")
        result.append({"box":[bounds[0]+x,bounds[1]+y,width,height],"text":text})
    return result,response.get("cached") is True,response.get("hits",0),response.get("inputs",0)


if __name__=="__main__":
    serve(Path(sys.argv[1]),sys.argv[2])
