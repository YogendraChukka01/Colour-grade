"""Run from the repository root with python -m benchmarks.evaluate."""

import json
import platform
import resource
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageOps

from backend.core.images import decode, encode, small
from backend.engine import analyze, checked, predict
from backend.engine.correction import lut3d
from backend.engine.validation import metrics

cv2.setNumThreads(2)
output = Path("benchmarks/output")
output.mkdir(exist_ok=True)


def array(im):
    return np.asarray(im, np.float32) / 255


def as_image(x):
    return Image.fromarray(np.rint(x.clip(0, 1) * 255).astype("uint8"))


def samples():
    for path in sorted(Path("frontend/public").glob("*")):
        yield path.stem, decode(path.read_bytes()).convert("RGB")
    portrait = Image.open("frontend/public/astronaut.png").convert("RGB")
    for name, f in (("under", 0.25), ("bright", 1.28), ("over", 1.8)):
        yield name, ImageEnhance.Brightness(portrait).enhance(f)
    x = array(portrait)
    yield "warm indoor simulation", as_image(x * [1.1, 0.92, 0.7])
    yield (
        "mixed simulation",
        as_image(x * np.linspace([1.2, 0.9, 0.62], [0.62, 0.95, 1.16], portrait.width)),
    )
    for path in sorted(Path("datasets/licensed").glob("*.jpg")):
        im = decode(path.read_bytes())
        yield path.stem, im
        if path.stem == "china":
            yield "sunset simulation", as_image(array(im) * [1.18, 0.8, 0.52])
            yield "night simulation", as_image(array(im) ** 2.2 * [0.35, 0.42, 0.55])
            yield "previous LUT", as_image(lut3d(array(im), lut))
    for path in sorted(Path("datasets/local").glob("*")):
        if path.is_file():
            yield path.stem, small(decode(path.read_bytes()), 1024).convert("RGB")


grid = np.stack(
    np.meshgrid(*([np.linspace(0, 1, 17, dtype=np.float32)] * 3), indexing="ij"), -1
)
lut = (
    grid + (0.5 - grid.mean(-1, keepdims=True)) * np.array([-0.18, 0.035, 0.15])
).clip(0, 1)


def compare():
    rows = []
    results = {}
    for name, im in samples():
        a, m = analyze(im)
        result, p, q = checked(im, predict(a), m)
        variants = [
            im,
            ImageOps.autocontrast(im, cutoff=1),
            as_image(lut3d(array(im), lut)),
            result,
        ]
        row = Image.new("RGB", (1000, 195), "#161617")
        draw = ImageDraw.Draw(row)
        for j, (title, img) in enumerate(
            zip(["Original", "Auto contrast", "Fixed LUT", "Chroma"], variants)
        ):
            draw.text(
                (250 * j + 4, 3),
                name if j == 0 else title if j != 3 else p["style"],
                "white",
            )
            row.paste(ImageOps.contain(img, (246, 170)), (250 * j, 22))
        rows.append(row)
        results[name] = {
            "scene": a["scene"],
            "style": p["style"],
            "ev": p["exposure"],
            "intensity": p["intensity"],
            "retries": q["retries"],
            "metrics": [metrics(array(i)).round(5).tolist() for i in variants],
        }
        print(name, a["scene"], p["style"], p["intensity"], flush=True)
    sheet = Image.new("RGB", (1000, 195 * len(rows)))
    for i, row in enumerate(rows):
        sheet.paste(row, (0, i * 195))
    sheet.save(output / "sheet.jpg", quality=94)
    return results


def benchmark(w):
    im = Image.open("frontend/public/coffee.png").convert("RGB").resize((w, w * 2 // 3))
    src = encode(im, "JPEG")
    start = time.perf_counter()
    photo = decode(src)
    a, m = analyze(photo)
    t1 = time.perf_counter()
    p = predict(a)
    t2 = time.perf_counter()
    _, effective, _ = checked(small(photo), p, m)
    t3 = time.perf_counter()
    full, config, q = checked(photo, effective, m)
    encode(full, "JPEG")
    end = time.perf_counter()
    record = dict(
        size=photo.size,
        ms=[
            round(1000 * (b - a), 2)
            for a, b in zip([start, t1, t2, t3], [t1, t2, t3, end])
        ],
        peak_rss_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024),
        intensity=config["intensity"],
    )
    print(record, flush=True)
    return record


if __name__ == "__main__":
    results = dict(
        platform=platform.platform(),
        python=platform.python_version(),
        variants=["original", "autocontrast", "fixed", "adaptive"],
        metrics=[
            "highlight clipping",
            "shadow clipping",
            "high chroma",
            "contrast",
            "detail",
            "flat steps",
        ],
        images=compare(),
        stages=[
            "decode and analyze",
            "predict",
            "checked preview",
            "checked render and JPEG encode",
        ],
        runs=[benchmark(w) for w in (600, 1536, 3000, 4242)],
    )
    (output / "results.json").write_text(json.dumps(results, indent=2))
