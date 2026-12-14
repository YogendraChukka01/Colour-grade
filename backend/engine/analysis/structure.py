"""Spatial guidance for grading. Only measurements are filtered, never source pixels."""

import cv2
import numpy as np


def _mean(values, weights):
    return float(np.sum(values * weights) / max(weights.sum(), 1e-6))


def measure_structure(rgb, lab, face, skin, neutral, alpha):
    height, width = face.shape
    longest = max(height, width)
    ratio = min(1, 32 / longest)
    grid_size = (
        max(1, round(width * ratio)),
        max(1, round(height * ratio)),
    )

    def pool(field):
        return cv2.resize(field, grid_size, interpolation=cv2.INTER_AREA)

    light = lab[..., 0] / 100
    # Estimate texture over two scales to distinguish fine patterns from flat regions.
    fine = np.abs(light - cv2.GaussianBlur(light, (0, 0), 1.2))
    coarse = np.abs(light - cv2.GaussianBlur(light, (0, 0), max(2, longest / 100)))
    detail = np.clip(16 * fine + 4 * coarse, 0, 1)
    mass = pool(alpha)
    count = np.maximum(mass, 1e-6)

    def average(field):
        return pool(field * alpha) / count

    texture = average(detail)
    # Contrast with the outer frame is a cue for visual attention, not object identity.
    yy, xx = np.indices(mass.shape, dtype=np.float32)
    radius = np.maximum(
        np.abs((2 * xx + 1) / grid_size[0] - 1), np.abs((2 * yy + 1) / grid_size[1] - 1)
    )
    rim = mass * (radius > 0.75)
    if not rim.any():
        rim = mass
    distance = np.zeros_like(mass)
    for channel in cv2.split(lab):
        cells = average(channel)
        distance += (cells - _mean(cells, rim)) ** 2
    saliency = (0.7 * np.clip(np.sqrt(distance) / 50, 0, 1) + 0.3 * texture) * (
        1 - 0.55 * radius
    )
    focus = np.where(mass > 0, np.maximum(saliency, average(face)), 0)

    # Near-neutral midtones provide evidence for spatially varying illumination.
    # Regress weak estimates toward the global cast to avoid tinting colourful objects.
    reference = alpha * neutral * (1 - skin)
    evidence = pool(reference)

    def smooth(field):
        return cv2.GaussianBlur(field, (0, 0), 1.5, borderType=cv2.BORDER_REPLICATE)

    support = smooth(evidence)

    def residual(channel):
        local = smooth(pool(reference * channel))
        return (local - support * _mean(channel, reference)) / (support + 0.08)

    red, green, blue = cv2.split(rgb)
    warmth = residual(red - blue)
    tint = residual(green - (red + blue) * 0.5)
    cast = np.hypot(warmth, tint)
    mixed = _mean(np.clip(cast / 0.045, 0, 1), mass)
    # Store a compact, resolution-independent field with signed cast components.
    field = np.stack((focus, texture, warmth, tint), axis=-1)
    grid = np.rint(field * 1000).astype(np.int16)
    return dict(
        focus_source="Face + visual contrast" if face.any() else "Visual contrast",
        focus_area=round(_mean((focus > 0.45), mass), 4),
        detail=round(_mean(detail, alpha), 4),
        mixed_light=round(mixed, 4),
        shadows=round(_mean(light < 0.3, alpha), 4),
        highlights=round(_mean(light > 0.75, alpha), 4),
        grid=grid.tolist(),
    )


def sample_field(grid, width, height, top, end):
    """Use absolute coordinates so adjacent render strips share one continuous field."""
    rows, cols = grid.shape[:2]
    x = (np.arange(width, dtype=np.float32) + 0.5) * cols / width - 0.5
    y = (np.arange(top, end, dtype=np.float32) + 0.5) * rows / height - 0.5
    return cv2.remap(
        grid, *np.meshgrid(x, y), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
    )
