from io import BytesIO

import numpy as np
import pytest
from PIL import Image

from backend.core.images import decode, encode
from backend.engine import analyze, checked, predict, render, validate
from backend.engine.correction import grade, lut3d
from backend.engine.grading import styles
from backend.models.faces import verified


@pytest.mark.parametrize("value", [0, 1, 128, 254, 255])
def test_extremes(value):
    im = Image.new("RGB", (1, 1), (value,) * 3)
    a, m = analyze(im)
    for style in styles:
        p = predict(a, style)
        assert abs(p["exposure"]) <= 1.35
        out, p, q = checked(im, p, m)
        assert out.size == im.size and not q["issues"]


def test_adapts():
    dark, light = [
        predict(analyze(Image.new("RGB", (80, 30), (i,) * 3))[0]) for i in (38, 202)
    ]
    assert dark["exposure"] > 0 > light["exposure"]
    assert dark["gamma"] > light["gamma"]


def test_deterministic():
    im = Image.open("frontend/public/astronaut.png").convert("RGB")
    a, m = analyze(im)
    assert a["faces"] >= 1
    a2, m2 = analyze(im)
    assert a == a2
    assert np.array_equal(m, m2)
    p = predict(a)
    result = render(im, p, m)[0]
    assert result.tobytes() == render(im, p, m)[0].tobytes() != im.tobytes()
    assert render(im, {**p, "intensity": 0}, m)[0].tobytes() == im.tobytes()


def test_lut():
    x = np.random.default_rng(2).random((20, 30, 3), dtype=np.float32)
    lut = np.stack(np.meshgrid(*([np.linspace(0, 1, 5)] * 3), indexing="ij"), axis=-1)
    np.testing.assert_allclose(lut3d(x, lut), x, atol=1e-6)


def test_protect():
    x = np.array(
        [[[0.31, 0.19, 0.14], [0.63, 0.4, 0.32], [0.9, 0.7, 0.59]]], np.float32
    )
    a, m = analyze(Image.fromarray((x * 255).astype("uint8")))
    for val in (True, False):
        y, _ = grade(x, predict(a, "Teal and orange", protect=val), np.ones_like(m))
        if val:
            protected = np.ptp(y - x, axis=-1)
    assert (protected < np.ptp(y - x, axis=-1)).all()


def test_diagnostics():
    x = np.zeros((8, 8, 3), np.float32)
    assert "highlights" in validate(x, x + 1, x[:, :, 0], 0)["issues"]
    with pytest.raises(ValueError):
        validate(x, x + np.nan, x[:, :, 0], 0)
    assert not verified(b"invalid")


def test_exif():
    buf = BytesIO()
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (27, 48)).save(buf, "JPEG", exif=exif)
    out = decode(buf.getvalue())
    assert out.size == (48, 27)
    assert not out.getexif()
    assert decode(encode(out, "PNG")).size == out.size


def test_quality_rollback():
    im = Image.open("frontend/public/coffee.png").convert("RGB")
    a, m = analyze(im)
    _, p, q = checked(
        im, predict(a, manual={"blacks": -1, "contrast": 1, "shadows": -1}), m
    )
    assert q["retries"] and p["intensity"] < 1


def test_yunet_decoding():
    from backend.models.runtime import boxes_from_heads

    heads = {}
    for stride in (8, 16, 32):
        n = (320 // stride) ** 2
        for name, features in (("cls", 1), ("obj", 1), ("bbox", 4)):
            heads[f"{name}_{stride}"] = np.zeros((1, n, features))
    assert boxes_from_heads(heads) is None
    heads["cls_8"][0, 41] = heads["obj_8"][0, 41] = 1
    np.testing.assert_allclose(boxes_from_heads(heads), [[4, 4, 8, 8]])


def test_low_light_portrait():
    from PIL import ImageEnhance

    im = Image.open("frontend/public/astronaut.png").convert("RGB")
    a, _ = analyze(ImageEnhance.Brightness(im).enhance(0.25))
    assert predict(a)["exposure"] > 0.6


def test_alpha_preserved():
    im = Image.new("RGBA", (80, 42), (91, 82, 73, 143))
    a, m = analyze(im)
    out, _ = render(im, predict(a), m)
    assert out.getchannel("A").tobytes() == im.getchannel("A").tobytes()


def test_export_profile_stable():
    im = Image.new("RGB", (50, 30), (110, 120, 130))
    first = encode(im, "PNG")
    assert encode(decode(first), "PNG") == first
