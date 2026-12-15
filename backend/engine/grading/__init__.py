import numpy as np

# Target median lightness, tonal span, saturation, warmth, shadow cooling, toe lift
targets = {
    "Natural DSLR": (0.53, 0.88, 0.32, 0.01, 0.01, 0),
    "Cinematic": (0.48, 0.89, 0.27, 0.035, 0.065, 0.022),
    "Teal and orange": (0.5, 0.9, 0.36, 0.075, 0.11, 0.015),
    "Dark moody": (0.39, 0.82, 0.23, 0.005, 0.05, 0.012),
    "Warm cinematic": (0.52, 0.86, 0.31, 0.075, 0.035, 0.018),
    "Golden hour": (0.56, 0.85, 0.37, 0.085, 0.012, 0.014),
    "Analog film": (0.52, 0.8, 0.28, 0.045, 0.03, 0.05),
    "Soft portrait": (0.58, 0.79, 0.27, 0.026, 0.006, 0.018),
    "Nature enhancement": (0.54, 0.91, 0.4, 0.015, 0.015, 0),
    "Urban cinematic": (0.47, 0.91, 0.26, 0.012, 0.075, 0.016),
    "Neutral professional": (0.51, 0.87, 0.29, 0, 0, 0),
}
styles = ["Auto", *targets]
controls = [
    "exposure",
    "contrast",
    "highlights",
    "shadows",
    "temperature",
    "tint",
    "saturation",
    "vibrance",
    "blacks",
    "whites",
]


def bound(x, b=1):
    return round(float(np.clip(x, -b, b)), 5)


def predict(
    a, style="Auto", intensity=1, protect=True, manual=None, *, colour_only=False
):
    automatic = style == "Auto"
    if automatic:
        style = (
            {
                "Portrait": "Soft portrait",
                "Nature": "Nature enhancement",
                "Urban": "Urban cinematic",
                "Golden hour": "Golden hour",
                "Night": "Cinematic",
                "Architecture": "Natural DSLR"
                if colour_only
                else "Neutral professional",
                "Indoor": "Natural DSLR" if colour_only else "Neutral professional",
                "Landscape": "Natural DSLR",
                "Food": "Warm cinematic",
            }.get(a["scene"], "Natural DSLR")
            if a["confidence"] > 0.48
            else "Natural DSLR"
        )
    m, span, sat, warm, cool, lift = targets[style]
    night = a["scene"] == "Night"
    r, g, b = a["cast"]
    neutral = min(1, a["neutral"] * 8) * (0.18 if a["scene"] == "Golden hour" else 1)
    strength = (
        (0.45 + 0.5 * a["confidence"])
        * (1 - 0.5 * a["saturation"])
        * (0.75 if protect and not a["faces"] else 1)
    )
    if colour_only:
        # The luma lock removes the visible contribution of the tone curve.
        strength *= 2.25 + 1.1 * (1 - a["median"])
        if automatic:
            strength *= min(1, a["saturation"] / 0.07)
    delta = m * (0.46 if night else 1) - a["median"]
    if a.get("subject_luminance") is not None:
        delta = 0.6 * delta + 0.4 * (m - a["subject_luminance"])
    contrast = bound((span - a["dynamic_range"]) * 0.58, 0.2)
    chroma = bound((sat - a["saturation"]) * 0.45, 0.16) * strength
    if colour_only:
        # Keep pale colours and greens visible even when the whole-frame mean
        # saturation is already close to the style target.
        if style == "Nature enhancement":
            chroma = max(chroma, 0.09 * strength)
        if style == "Natural DSLR":
            warm, cool = 0.026, 0.031
        elif style == "Soft portrait":
            warm, cool = 0.048, 0.024
        chroma = bound(chroma, 0.27)
    p = dict(
        exposure=bound(delta * (3.2 if a["high"] < 0.48 else 2.1), 1.35),
        contrast=contrast,
        highlights=-min(0.35, a["over"] + 0.04),
        shadows=min(0.22, a["under"] * 0.48) * (0.32 if night else 1),
        temperature=bound((b - r) * neutral, 0.09),
        tint=bound(g * neutral, 0.06),
        saturation=chroma,
        vibrance=chroma * 1.6,
        blacks=lift * strength,
        whites=(1 - a["high"]) * 0.09,
    )
    for k, v in (manual or {}).items():
        p[k] = bound(
            p[k]
            + v
            * dict(
                exposure=1.5, temperature=0.2, tint=0.14, blacks=0.1, whites=0.15
            ).get(k, 0.5),
            2 if k == "exposure" else 0.8,
        )
    p.update(
        style=style,
        intensity=intensity,
        protect=protect,
        gamma=1 + bound(delta * 0.14, 0.07),
        black_point=min(0.035, a["low"] * 0.14),
        white_point=max(0.95, 1 - (1 - a["high"]) * 0.1),
        balance=[cool * strength, warm * strength],
        rgb_curves=[warm * strength, 0, -cool * strength],
        hue=bound((a["cool"] - a["warm"]) * 8, 5) * strength,
        confidence=a["confidence"],
        reasons=[
            f"Median L* {a['median'] * 100:.1f} → exposure {p['exposure']:+.2f} EV",
            f"{a['over']:.1%} bright pixels · highlight roll-off {abs(p['highlights']):.0%}",
            f"{a['neutral']:.0%} neutral samples · {a['temperature'].lower()} estimate",
            f"{a['scene']} cues · {style}",
        ],
    )
    structure = a.get("structure", {})
    p["colour_only"] = colour_only
    p["local_balance"] = round(
        min(0.8, structure.get("mixed_light", 0) * 2.5)
        * (0.35 if a["scene"] == "Golden hour" else 1),
        4,
    )
    p["detail_protection"] = round(0.25 + 0.5 * structure.get("detail", 0), 4)
    if structure:
        p["grid"] = structure["grid"]
    if colour_only:
        for name in (
            "exposure",
            "contrast",
            "highlights",
            "shadows",
            "blacks",
            "whites",
            "black_point",
        ):
            p[name] = 0
        p["white_point"] = p["gamma"] = 1
        p["reasons"][:2] = [
            "Original luminance preserved",
            f"{structure['shadows']:.0%} shadows · {structure['highlights']:.0%} highlights"
            if structure
            else "Tone adjustments bypassed",
        ]
    if p["local_balance"] > 0.1:
        p["reasons"].append(
            "Local white balance follows neutral samples in differently lit areas"
        )
    if structure:
        p["reasons"].append(
            "Fine detail and areas of visual focus receive gentler colour shifts"
        )
    return p
