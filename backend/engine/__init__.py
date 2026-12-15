import cv2
import numpy as np
from PIL import Image

from backend.core.images import small

from .analysis import analyze as analyze
from .analysis.structure import sample_field
from .correction import grade
from .grading import predict as predict
from .validation import validate


def render(im, p, mask, lut=None):
    if not p["intensity"]:
        return im, 0.0
    w, h = im.size
    mask = cv2.resize(mask, (w, h))
    grid = np.asarray(p["grid"], dtype=np.float32) / 1000 if "grid" in p else None
    out = Image.new(im.mode, im.size)
    count = 0
    step = max(1, 400000 // w)
    for top in range(0, h, step):
        end = min(h, top + step)
        tile = im.crop((0, top, w, end))
        x = np.asarray(tile.convert("RGB"), np.float32) / 255
        field = sample_field(grid, w, h, top, end) if grid is not None else None
        y, n = grade(x, p, mask[top:end], lut, field)
        if tile.mode == "RGBA":
            hidden = np.asarray(tile.getchannel("A")) == 0
            y[hidden] = x[hidden]
        count += n
        part = Image.fromarray(np.rint(y * 255).astype("uint8"))
        if im.mode == "RGBA":
            part.putalpha(tile.getchannel("A"))
        out.paste(part, (0, top))
    return out, count / (w * h)


def checked(im, p, mask, *, lut=None):
    def sample(image):
        return np.asarray(small(image).convert("RGB"), np.float32) / 255

    source = sample(im)
    history = []
    for scale in (1, 0.7, 0.45, 0.2, 0):
        config = {**p, "intensity": p["intensity"] * scale}
        out, gamut = render(im, config, mask, lut=lut)
        if out.size != im.size:
            raise ValueError("Resolution changed")
        graded = sample(out)
        q = validate(source, graded, mask, gamut)
        if not q["issues"]:
            visible = (
                np.asarray(small(im).getchannel("A")) > 0
                if im.mode == "RGBA"
                else slice(None)
            )
            colour_delta = (
                cv2.cvtColor(graded, cv2.COLOR_RGB2Lab)
                - cv2.cvtColor(source, cv2.COLOR_RGB2Lab)
            )[visible]
            mean_delta_e = (
                np.linalg.norm(colour_delta, axis=-1).mean() if colour_delta.size else 0
            )
            return (
                out,
                config,
                {
                    **q,
                    "retries": history,
                    "mean_delta_e": round(float(mean_delta_e), 2),
                },
            )
        history.append(q["issues"])
    raise ValueError("Unsafe output")
