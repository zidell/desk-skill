"""Linux pipe client for the shared PP-OCRv5 runtime."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desk_openvino
from desk_openvino import PYTHON,install,enabled,validate_rows

SHARED=Path(desk_openvino.__file__).resolve()


def worker():
    from accessibility_worker import JsonWorker
    class OpenVinoWorker(JsonWorker):
        def validate(self,result):
            rows=result.get("rows")
            validate_rows(rows)
    return OpenVinoWorker([str(PYTHON),"-I","-B","-u",str(SHARED),"--serve"])


def recognize(client,path,bounds,pump,on_started=None,event=None):
    from PIL import Image
    with Image.open(path) as im:w,h=im.size
    result=client.exchange({"path":str(path)},pump,20,on_started)
    rows=result["rows"]
    if event is not None and "inputs" in result:
        event.update(rec_hits=result["hits"],rec_inputs=result["inputs"])
    sx,sy=bounds[2]/w,bounds[3]/h
    lines=[]
    for x,y,width,height,text in rows:
        if x+width>w or y+height>h:raise ValueError("OCR 영역 초과")
        box=[bounds[0]+x*sx,bounds[1]+y*sy,width*sx,height*sy]
        lines.append(",".join(map(str,box))+"\t"+text)
    return lines
