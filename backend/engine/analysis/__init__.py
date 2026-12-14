import cv2
import numpy as np

from backend.core.images import small

from ..protection import skin
from ..segmentation import model, regions
from .structure import measure_structure


def distribution(x):
    return np.percentile(x.reshape(-1, 3), [5, 50, 95], axis=0).round(3).tolist()


def analyze(im):
    preview = small(im)
    rgb = np.asarray(preview.convert("RGB"))
    alpha = (
        np.asarray(preview.getchannel("A"), np.float32) / 255
        if preview.mode == "RGBA"
        else np.ones(rgb.shape[:2], np.float32)
    )
    if preview.mode == "RGBA":
        visible = alpha > 0
        rgb = rgb.copy()
        rgb[~visible] = rgb[visible].mean(0) if visible.any() else 0
    face, n = regions(rgb)
    x = rgb.astype(np.float32) / 255
    mask = skin(x, face)
    h, s, v = cv2.split(cv2.cvtColor(x, cv2.COLOR_RGB2HSV))
    lab = cv2.cvtColor(x, cv2.COLOR_RGB2Lab)
    y = lab[:, :, 0] / 100
    low, mid, high = np.percentile(y, [1, 50, 99])
    neutral = (s < 0.2) & (v > 0.2) & (v < 0.94)
    structure = measure_structure(x, lab, face, mask, neutral, alpha)
    cast = x[neutral].mean(0) if neutral.any() else np.zeros(3)
    cast = cast - cast.mean()
    warmth = float(cast[0] - cast[2])
    green = ((h > 70) & (h < 165) & (s > 0.22)).mean()
    blue = ((h > 180) & (h < 250) & (s > 0.24)).mean()
    orange = ((h < 52) & (s > 0.35) & (v > 0.35)).mean()
    edges = cv2.Canny(rgb, 80, 160) > 0
    lines = cv2.HoughLinesP(
        edges.astype("uint8"),
        1,
        np.pi / 180,
        45,
        minLineLength=max(10, max(y.shape) // 8),
        maxLineGap=4,
    )
    linear = min(1, len(lines) / 40) if lines is not None else 0
    sky = ((h > 180) & (h < 250) & (s > 0.18) & (v > 0.48))[
        : max(1, len(h) // 3)
    ].mean()
    scores = {
        "Portrait": 0.92 if n else 0,
        "Landscape": min(0.8, green * 0.5 + sky * 0.7 + min(green, sky) * 2),
        "Nature": min(0.86, green * 3),
        "Urban": linear * 0.6 + blue * 0.25,
        "Architecture": linear * 0.9 * (1 - s.mean()) + min(0.22, edges.mean() * 1.5),
        "Indoor": 0.43 * (1 - blue - green)
        + min(0.25, abs(warmth) * 4) * min(1, neutral.mean() * 10),
        "Night": min(0.9, (y < 0.22).mean() * 1.1) * min(1, high / 0.52),
        "Golden hour": min(0.8, orange * 1.3 + max(0, warmth) * 3)
        * (0.55 if neutral.mean() < 0.01 else 1),
        "Food": min(0.56, (orange + green) * edges.mean() * 12),
        "Mixed": 0.41,
    }
    scene = max(scores, key=scores.get)
    palette = small(im, 200).convert("RGB").quantize(6)
    colors = palette.getpalette()

    def color(i):
        return "#" + bytes(colors[i * 3 : i * 3 + 3]).hex()

    H, W = y.shape
    sides = [
        y[: max(1, H // 3)],
        y[-max(1, H // 3) :],
        y[:, : max(1, W // 3)],
        y[:, -max(1, W // 3) :],
    ]
    means = [a.mean() for a in sides]
    result = dict(
        structure=structure,
        scene=scene,
        confidence=min(0.95, float(scores[scene])),
        scores={k: round(float(v), 3) for k, v in scores.items()},
        method="Scene heuristics · "
        + ("YuNet" if model() is not None else "Haar")
        + " faces",
        faces=n,
        subject_luminance=float(y[face > 0].mean()) if n else None,
        background_luminance=float(y[face == 0].mean()) if (face == 0).any() else None,
        light=["Top", "Bottom", "Left", "Right"][np.argmax(means)]
        if np.ptp(means) > 0.12
        else "Diffuse / uncertain",
        palette=[color(i) for _, i in sorted(palette.getcolors(), reverse=True)],
        histogram=[np.histogram(c, 64, (0, 256))[0].tolist() for c in cv2.split(rgb)],
        lab=distribution(lab),
        hsv=distribution(cv2.merge((h, s, v))),
        cast=cast.tolist(),
        temperature="Uncertain"
        if neutral.mean() < 0.02
        else "Warm"
        if warmth > 0.025
        else "Cool"
        if warmth < -0.025
        else "Neutral",
    )
    stats = dict(
        luminance=y.mean(),
        low=low,
        median=mid,
        high=high,
        dynamic_range=high - low,
        under=(y < 0.15).mean(),
        over=(y > 0.9).mean(),
        shadows=(v <= 0.005).mean(),
        highlights=(v >= 0.995).mean(),
        saturation=s.mean(),
        colour_contrast=lab[:, :, 1:].std(axis=(0, 1)).mean(),
        warm=orange,
        cool=blue,
        neutral=neutral.mean(),
        skin=(mask > 0.48).mean(),
    )
    result.update({k: round(float(z), 5) for k, z in stats.items()})
    return result, mask
