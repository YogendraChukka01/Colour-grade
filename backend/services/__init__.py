import base64
import os
import secrets
from time import monotonic

from backend.core.images import decode, encode, small
from backend.engine import analyze, checked, predict
from backend.engine.correction.cube import read_cube

ttl = int(os.getenv("TTL_SECONDS", "1800"))
cache = {}
luts = {}


def prune():
    cutoff = monotonic() - ttl
    for items in (cache, luts):
        for key in list(items):
            if items[key][0] < cutoff:
                del items[key]


def register_lut(data):
    try:
        lut = read_cube(data)
    except (ValueError, OverflowError) as exc:
        raise ValueError("Invalid .cube file. " + str(exc)[:160]) from exc
    prune()
    if len(luts) >= 8:
        del luts[min(luts, key=lambda key: luts[key][0])]
    key = secrets.token_hex(16)
    luts[key] = [monotonic(), lut]
    return {"lut_id": key, "size": len(lut[0])}


def url(im):
    return "data:image/png;base64," + base64.b64encode(encode(im, "PNG")).decode()


def ingest(data):
    im = decode(data)
    preview = small(im)
    analysis, mask = analyze(preview)
    key = secrets.token_hex(16)
    prune()
    if len(cache) >= 12:
        del cache[min(cache, key=lambda k: cache[k][0])]
    cache[key] = [monotonic(), data, preview, analysis, mask]
    return dict(
        id=key,
        width=im.width,
        height=im.height,
        alpha=im.mode == "RGBA",
        analysis=analysis,
        original=url(preview),
    )


def process(req, action):
    prune()
    if req.id not in cache:
        raise KeyError()
    item = cache[req.id]
    item[0] = monotonic()
    _, data, preview, a, mask = item
    p = predict(
        a,
        req.style,
        req.intensity,
        req.protect,
        req.manual,
        colour_only=req.colour_only,
    )
    lut = None
    if req.lut_id and req.lut_strength:
        if req.lut_id not in luts:
            raise ValueError("The LUT expired. Import the .cube file again.")
        luts[req.lut_id][0] = monotonic()
        lut = luts[req.lut_id][1]
    p["lut_strength"] = req.lut_strength
    result, p, q = checked(preview, p, mask, lut=lut)
    if action == "export":
        full, p, q = checked(decode(data), p, mask, lut=lut)
        return encode(full, req.format), p["intensity"], q
    p.pop("grid", None)
    return dict(
        config=p, quality=q, preview=url(result) if action == "preview" else None
    )
