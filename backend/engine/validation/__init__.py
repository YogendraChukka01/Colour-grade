import cv2
import numpy as np


def metrics(x):
    y = cv2.cvtColor(x, cv2.COLOR_RGB2GRAY)
    return np.array(
        [
            (x.max(-1) >= 254 / 255).mean(),
            (x.max(-1) <= 1 / 255).mean(),
            (np.ptp(x, axis=-1) > 0.9).mean(),
            y.std(),
            np.abs(cv2.Laplacian(y, cv2.CV_32F)).mean(),
            (np.diff(y, axis=1) == 0).mean() if y.shape[1] > 1 else 0,
        ]
    )


def validate(x, y, mask, gamut):
    if x.shape != y.shape or not np.isfinite(y).all():
        raise ValueError("Invalid render")
    src = metrics(x)
    dst = metrics(y)
    d = dst - src
    skin = mask > 0.5
    shift = 0
    if skin.any():
        delta = y[skin] - x[skin]
        shift = np.abs(delta - delta.mean(1, keepdims=True)).mean()
    flags = dict(
        highlights=d[0] > 0.018,
        shadows=d[1] > 0.015,
        oversaturation=d[2] > 0.035,
        contrast=d[3] > 0.09,
        detail=dst[4] < 0.68 * src[4] - 0.002,
        banding=d[5] > 0.15,
        skin=shift > 0.055,
        gamut=gamut > 0.15,
    )
    names = [
        "highlight_clip",
        "shadow_clip",
        "high_chroma",
        "contrast",
        "detail",
        "flat_steps",
    ]
    return dict(
        before=dict(zip(names, src.tolist())),
        after=dict(zip(names, dst.tolist())),
        skin_shift=float(shift),
        gamut_compressed=gamut,
        issues=[k for k, v in flags.items() if v],
    )
