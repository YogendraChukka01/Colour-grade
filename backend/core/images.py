import io
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps

LIMIT = int(os.getenv("MAX_PIXELS", "48000000"))
# A single LittleCMS sRGB profile keeps the creation date stable across server starts.
SRGB = ImageCms.ImageCmsProfile(str(Path(__file__).with_name("srgb.icc")))


def decode(data):
    try:
        with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as im:
            if (
                im.width * im.height > LIMIT
                or max(im.size) > 32000
                or getattr(im, "is_animated", False)
            ):
                raise ValueError()
            icc = im.info.get("icc_profile")
            im = ImageOps.exif_transpose(im)
            alpha = (
                im.convert("RGBA").getchannel("A")
                if "A" in im.getbands() or "transparency" in im.info
                else None
            )
            if icc:
                if im.mode not in ("CMYK", "L", "RGB"):
                    im = im.convert("RGB")
                im = ImageCms.profileToProfile(
                    im,
                    ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                    SRGB,
                    outputMode="RGB",
                )
            elif im.mode.startswith("I;16"):
                im = Image.fromarray((np.asarray(im) >> 8).astype("uint8")).convert(
                    "RGB"
                )
            else:
                im = im.convert("RGB")
            im.info.clear()
            if alpha is not None:
                im.putalpha(alpha)
            return im
    except Exception as e:
        raise ValueError(
            "Invalid, animated, oversized or unsupported image or colour profile"
        ) from e


def small(im, size=1024):
    ratio = size / max(im.size)
    if ratio >= 1:
        return im
    return im.resize(
        tuple(max(1, round(d * ratio)) for d in im.size), Image.Resampling.LANCZOS
    )


def encode(im, fmt):
    out = io.BytesIO()
    if fmt == "JPEG" and im.mode == "RGBA":
        raise ValueError("Use PNG or WebP to preserve alpha")
    if fmt == "WEBP" and max(im.size) > 16383:
        raise ValueError("WebP limits dimensions to 16383. Choose PNG.")
    im.save(out, format=fmt, quality=96, subsampling=0, icc_profile=SRGB.tobytes())
    return out.getvalue()
