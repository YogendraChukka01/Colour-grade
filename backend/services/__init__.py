import base64
import os
import secrets
from time import monotonic

from backend.core.images import decode, encode, small
from backend.engine import analyze, checked, predict

ttl = int(os.getenv("TTL_SECONDS", "1800"))
cache = {}


def prune():
    for k in list(cache):
        if monotonic() - cache[k][0] > ttl:
            del cache[k]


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
    result, p, q = checked(preview, p, mask)
    if action == "export":
        full, p, q = checked(decode(data), p, mask)
        return encode(full, req.format), p["intensity"], q
    p.pop("grid", None)
    return dict(
        config=p, quality=q, preview=url(result) if action == "preview" else None
    )
