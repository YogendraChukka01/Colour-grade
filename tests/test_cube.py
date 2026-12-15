import base64

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.core.images import decode, encode
from backend.engine.correction import lut3d
from backend.engine.correction.cube import read_cube
from backend.main import app

IDENTITY = b"""TITLE "Identity"
LUT_3D_SIZE 2
DOMAIN_MIN 0 0 0
DOMAIN_MAX 1 1 1
0 0 0
1 0 0
0 1 0
1 1 0
0 0 1
1 0 1
0 1 1
1 1 1
"""


def test_cube_axis_order():
    table, low, high = read_cube(IDENTITY)
    colours = np.array([[[0.13, 0.86, 0.39], [1, 0, 0]]], dtype=np.float32)
    np.testing.assert_allclose(lut3d((colours - low) / (high - low), table), colours)


@pytest.mark.parametrize(
    "data",
    [
        b"LUT_1D_SIZE 2\n0 0 0\n1 1 1",
        b"LUT_3D_SIZE 66",
        IDENTITY.replace(b"1 1 1\n", b"NaN 1 1\n"),
        IDENTITY + b"1 1 1",
        IDENTITY.split(b"0 0 1")[0],
        IDENTITY.replace(b"DOMAIN_MIN 0 0 0", b"DOMAIN_MIN 2 2 2"),
    ],
)
def test_reject_invalid_cube(data):
    with pytest.raises(ValueError):
        read_cube(data)


def test_lut_preview_export_and_zero_strength():
    client = TestClient(app)
    im = Image.open("frontend/public/coffee.png").convert("RGB")
    photo = client.post(
        "/api/analyze", files={"file": ("photo.png", encode(im, "PNG"))}
    )
    muted = b"LUT_3D_SIZE 2\n" + b"\n".join(
        f"{red * 0.8} {green * 0.95} {blue}".encode()
        for blue in (0, 1)
        for green in (0, 1)
        for red in (0, 1)
    )
    uploaded = client.post("/api/luts", files={"file": ("muted.cube", muted)})
    assert uploaded.status_code == 200, uploaded.text
    settings = {"id": photo.json()["id"], "colour_only": True}
    base = client.post("/api/preview", json=settings).json()["preview"]
    settings["lut_id"] = uploaded.json()["lut_id"]
    with_lut = client.post("/api/preview", json=settings)
    assert with_lut.status_code == 200, with_lut.text
    preview = with_lut.json()["preview"]
    assert preview != base
    result = client.post("/api/export", json=settings)
    assert result.status_code == 200, result.text
    assert base64.b64decode(preview.split(",")[1]) == result.content
    assert decode(result.content).size == im.size
    zero = client.post("/api/preview", json={**settings, "lut_strength": 0})
    assert zero.json()["preview"] == base
    assert (
        client.post("/api/luts", files={"file": ("bad.cube", b"invalid")}).status_code
        == 422
    )
