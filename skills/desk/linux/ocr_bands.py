"""Split only between visually separate rows. No screen data leaves the session."""
import io
from concurrent.futures import ThreadPoolExecutor, wait


def spans(image, workers):
    from PIL import ImageChops
    width,height=image.size
    count=min(workers,height//200)
    if count<2:return [(0,height)]
    # Require an uninterrupted gutter across the entire capture. Vertical
    # separators are OK, but a single changed RGB pixel invalidates a row.
    rgb=image.convert("RGB")
    delta=ImageChops.difference(rgb.crop((0,1,width,height)),rgb.crop((0,0,width,height-1)))
    changed=delta.getprojection()[1]
    step=height//count
    cuts=[0]
    for index in range(1,count):
        target=index*height//count
        for offset in range(step//3):
            candidates=(target-offset,target+offset)
            gap=next((y for y in candidates if not any(changed[y-7:y+6])),None)
            if gap is not None:
                cuts.append(gap)
                break
    cuts.append(height)
    return list(zip(cuts,cuts[1:]))


def recognize(image, bands, scan, pump, on_started):
    def worker(start,end):
        data=io.BytesIO()
        image.crop((0,start,image.width,end)).save(data,format="PNG",compress_level=1)
        return scan(data.getvalue(),start)
    image.load()
    with ThreadPoolExecutor(max_workers=len(bands)) as pool:
        futures=[pool.submit(worker,*band) for band in bands]
        if on_started:on_started()
        while wait(futures,timeout=.025).not_done:pump(0)
        return [line for future in futures for line in future.result()]
