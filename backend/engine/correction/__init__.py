import cv2
import numpy as np


def lut3d(x, table):
    n = len(table)
    if n < 2 or table.shape != (n, n, n, 3):
        raise ValueError("Expected cubic RGB LUT")
    pos = x.clip(0, 1) * (n - 1)
    base = np.minimum(pos.astype("int32"), n - 2)
    f = pos - base
    out = np.zeros_like(x)
    for offset in np.ndindex(2, 2, 2):
        w = np.where(offset, f, 1 - f).prod(axis=-1, keepdims=True)
        out += table[tuple(np.moveaxis(base + offset, -1, 0))] * w
    return out


def linearize(rgb):
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def srgb(lin):
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)


def luminance(lin):
    return (lin[..., 0] * 0.2126 + lin[..., 1] * 0.7152 + lin[..., 2] * 0.0722)[
        ..., None
    ]


def preserve_luminance(source, graded):
    # Project onto the source's constant-Y plane, then fit chroma inside the RGB cube.
    target = luminance(source)
    lin = linearize(graded.clip(0, 1))
    chroma = lin - luminance(lin)
    scale = np.minimum(
        1,
        np.minimum(
            (1 - target) / np.maximum(chroma.max(-1, keepdims=True), 1e-7),
            target / np.maximum(-chroma.min(-1, keepdims=True), 1e-7),
        ),
    )
    fitted = (target + scale * chroma).clip(0, 1)
    # Existing clipped whites and blacks have no chroma headroom. Count only
    # substantial compression in pixels where the original carries tone.
    excursion = np.max(np.abs((1 - scale) * chroma), axis=-1, keepdims=True)
    compressed = (excursion > 0.005) & (target > 0) & (target < 1)
    return srgb(fitted), int(compressed.sum())


def correct(x, p, field=None):
    source = linearize(x)
    t, j = p["temperature"], p["tint"]
    lin = source * (2 ** p["exposure"])
    if field is not None:
        # Compensate opposing casts only where the local analysis has neutral evidence.
        t = t - p["local_balance"] * field[..., 2].clip(-0.1, 0.1)
        j = j + p["local_balance"] * field[..., 3].clip(-0.08, 0.08)
    lin[..., 0] *= 1 + t + j / 2
    lin[..., 1] *= 1 - j
    lin[..., 2] *= 1 - t + j / 2
    if p.get("colour_only"):
        return srgb(lin)
    # Smooth shoulder above diffuse white
    excess = np.maximum(lin - 0.78, 0)
    lin = lin - excess + excess / (1 + excess / 0.22)
    z = srgb(lin)
    lightness = cv2.cvtColor(z, cv2.COLOR_RGB2GRAY)[..., None]
    u = ((lightness - p["black_point"]) / (p["white_point"] - p["black_point"])).clip(
        0, 1
    ) ** (1 / p["gamma"])
    u += (
        u
        * (1 - u)
        * (p["contrast"] * (u - 0.5) * 3 + p["shadows"] * (1 - u) + p["highlights"] * u)
    )
    u += p["blacks"] * (1 - u) ** 3 + p["whites"] * u**3
    return z + (u - lightness)


def grade(x, p, mask, lut=None, field=None):
    z = correct(x, p, field)
    h, lightness, s = cv2.split(cv2.cvtColor(z.clip(0, 1), cv2.COLOR_RGB2HLS))
    h = (h + p["hue"] * np.sin(np.deg2rad(h)) * s) % 360
    s *= 1 + p["saturation"] + p["vibrance"] * (1 - s)
    y = cv2.cvtColor(cv2.merge((h, lightness, s.clip(0, 1))), cv2.COLOR_HLS2RGB)
    lightness = lightness[..., None]
    cold, warm = p["balance"]
    y += y * (1 - y) * np.asarray(p["rgb_curves"], np.float32)
    tone_weight = 4 * lightness * (1 - lightness)
    if p.get("colour_only"):
        # Retain separation in deep shadows and bright midtones. True black
        # and white still remain unchanged after projecting to source luma.
        tone_weight = np.sqrt(tone_weight)
    y += tone_weight * (
        cold * (1 - lightness) * np.array([-0.65, 0.18, 0.55], np.float32)
        + warm * lightness * np.array([0.55, 0.12, -0.55], np.float32)
    )
    if lut is not None:
        if isinstance(lut, tuple):
            table, low, high = lut
            mapped = lut3d((y.clip(0, 1) - low) / (high - low), table)
            y += (mapped - y) * p["lut_strength"]
        else:
            y = lut3d(y, lut)
    if field is not None:
        focus, texture = field[..., 0], field[..., 1]
        attenuation = (0.27 * focus + p["detail_protection"] * texture).clip(0, 0.65)
        # Protect object colour and fine detail without filtering source pixels.
        y += (z - y) * attenuation[..., None]
    if p["protect"]:
        d = y - x
        y -= (
            mask[..., None]
            * 0.88
            * (d - cv2.cvtColor(d, cv2.COLOR_RGB2GRAY)[..., None])
        )
    y = x + p["intensity"] * (y - x)
    if not np.isfinite(y).all():
        raise ValueError("Non-finite render")
    if p.get("colour_only"):
        return preserve_luminance(linearize(x), y)
    # Compress chroma toward the achromatic axis to fit sRGB
    center = y.mean(-1, keepdims=True).clip(0, 1)
    diff = y - center
    scale = np.minimum(
        1,
        np.minimum(
            (1 - center) / np.maximum(diff.max(-1, keepdims=True), 1e-7),
            center / np.maximum(-diff.min(-1, keepdims=True), 1e-7),
        ),
    )
    return (center + scale * diff).clip(0, 1), int((scale < 0.999).sum())
