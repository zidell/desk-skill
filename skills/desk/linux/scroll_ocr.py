"""Local negative search only. Never use a probe as click or redaction evidence."""
from collections import Counter


def displacement(before, after, up):
    # Vote with unique scanlines. Repeated blank lines carry no information.
    def unique(image):
        w,h=image.size
        data=image.crop((w//8,0,w-w//8,h)).tobytes()
        stride=len(data)//h
        rows={}
        for y in range(h):
            line=data[y*stride:(y+1)*stride]
            rows[line]=None if line in rows else y
        return rows
    old=unique(before)
    votes=Counter(y-old[line] for line,y in unique(after).items()
                  if y is not None and old.get(line) is not None and old[line]!=y)
    if not votes:return None
    dy,count=votes.most_common(1)[0]
    if count<32 or (dy>0)!=up or abs(dy)*4>after.height*3:return None
    return dy


def probe(before, after, up):
    """Keep changed tiles with context, including fixed panels and overlays."""
    from PIL import Image,ImageChops
    if before.size!=after.size or min(after.size)<400:return None
    dy=displacement(before,after,up)
    if dy is None:return None
    w,h=after.size
    fixed=ImageChops.difference(before,after)
    moved=ImageChops.difference(ImageChops.offset(before,0,dy),after)
    # Disallow wraparound matches in the newly exposed part.
    moved.paste("white",(0,0,w,dy) if up else (0,h+dy,w,h))
    mask=Image.new("L",(w,h))
    for y in range(0,h,48):
        for x in range(0,w,160):
            tile=(x,y,min(x+160,w),min(y+48,h))
            if fixed.crop(tile).getbbox() and moved.crop(tile).getbbox():
                mask.paste(255,(max(0,x-160),max(0,y-32),min(x+320,w),min(y+80,h)))
    # Re-read the previous viewport edge, including lines clipped during scroll.
    edge=min(h,abs(dy)+192)
    mask.paste(255,(0,0,w,edge) if up else (0,h-edge,w,h))
    pixels=mask.histogram()[255]
    if not pixels or pixels>.8*w*h:return None
    canvas=Image.new("RGB",(w,h),"white")
    canvas.paste(after,mask=mask)
    return canvas,dy,pixels


def bands(image,dy,workers):
    # Separate the full-width edge from masked tiles so their artificial
    # boundaries cannot change Tesseract layout analysis of the new text.
    import ocr_bands
    edge=abs(dy)+192
    start=0 if dy>0 else image.height-edge
    end=start+edge
    rest=(end,image.height) if dy>0 else (0,start)
    strip=image.crop((0,start,image.width,end))
    parts=ocr_bands.spans(strip,max(1,workers-1))
    return sorted([rest]+[(start+a,start+b) for a,b in parts])
