import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.core.images import decode, encode
from backend.main import app
from backend.services import cache

client = TestClient(app)


def upload(im, fmt="PNG"):
    res = client.post("/api/analyze", files={"file": ("test", encode(im, fmt))})
    assert res.status_code == 200 and "Server-Timing" in res.headers
    return res.json()["id"]


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_flow(fmt):
    im = Image.open("frontend/public/coffee.png").convert("RGB").resize((1234, 654))
    payload = {"id": upload(im, fmt), "format": fmt}
    for action in ("grade", "preview"):
        res = client.post("/api/" + action, json=payload).json()
        assert res["config"]["reasons"] and not res["quality"]["issues"]
    res = client.post("/api/export", json=payload)
    assert res.headers["content-type"] == "image/" + fmt.lower()
    assert decode(res.content).size == im.size
    assert "X-Intensity" in res.headers


def test_errors():
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/styles").json()["styles"]) == 12
    assert client.get("/api/capabilities").json()["scene"] == "heuristics"
    assert (
        client.post("/api/analyze", files={"file": ("bad.jpg", b"xyz")}).status_code
        == 422
    )
    for field in [
        {"manual": {"temperature": 3}},
        {"style": "invalid"},
        {"intensity": -1},
        {"foo": 1},
    ]:
        assert (
            client.post("/api/grade", json={"id": "0" * 32, **field}).status_code == 422
        )
    assert client.post("/api/grade", json={"id": "0" * 32}).status_code == 404


def test_alpha_and_expiry():
    im = Image.new("RGBA", (64, 45), (10, 28, 157, 84))
    key = upload(im)
    r = client.post("/api/export", json={"id": key, "intensity": 0})
    assert decode(r.content).tobytes() == im.tobytes()
    assert (
        client.post("/api/export", json={"id": key, "format": "JPEG"}).status_code
        == 422
    )
    cache[key][0] -= 3600
    assert client.post("/api/preview", json={"id": key}).status_code == 404


def test_invalid_upload_and_limits(monkeypatch):
    from backend import api
    from backend.core import images

    monkeypatch.setattr(images, "LIMIT", 12)
    payload = encode(Image.new("RGB", (4, 4)), "PNG")
    assert (
        client.post("/api/analyze", files={"file": ("x", payload)}).status_code == 422
    )
    monkeypatch.setattr(api, "maximum", 8)
    assert (
        client.post("/api/analyze", files={"file": ("x", payload)}).status_code == 413
    )
    assert (
        client.post(
            "/api/grade", headers={"Sec-Fetch-Site": "cross-site"}, json={}
        ).status_code
        == 403
    )


def test_structure_preview_matches_export():
    import base64

    im = Image.open("frontend/public/coffee.png").convert("RGB")
    res = client.post(
        "/api/analyze", files={"file": ("coffee.png", encode(im, "PNG"))}
    ).json()
    assert len(res["analysis"]["structure"]["grid"][0]) == 32
    payload = {"id": res["id"], "colour_only": True, "manual": {"exposure": 1}}
    grade = client.post("/api/preview", json=payload).json()
    assert grade["config"]["colour_only"] and grade["config"]["exposure"] == 0
    assert grade["quality"]["mean_delta_e"] >= 5
    bypass = client.post("/api/preview", json={**payload, "intensity": 0}).json()
    assert bypass["quality"]["mean_delta_e"] == 0
    export = client.post("/api/export", json=payload)
    assert base64.b64decode(grade["preview"].split(",")[1]) == export.content
