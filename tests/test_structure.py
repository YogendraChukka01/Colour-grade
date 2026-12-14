import numpy as np
import pytest
from PIL import Image, ImageEnhance

from backend.engine import analyze, checked, predict, render
from backend.engine.analysis.structure import sample_field
from backend.engine.correction import linearize, luminance


def relative_light(im):
    return luminance(linearize(np.asarray(im.convert("RGB"), np.float32) / 255))


@pytest.mark.parametrize("brightness", [1, 1.28, 1.8])
def test_luminance_lock_with_clipped_highlights(brightness):
    im = Image.open("frontend/public/astronaut.png").convert("RGB")
    im = ImageEnhance.Brightness(im).enhance(brightness)
    a, mask = analyze(im)
    p = predict(a, colour_only=True, manual={"exposure": 1, "contrast": 1})
    assert p["exposure"] == p["contrast"] == 0
    out, config, _ = checked(im, p, mask)
    assert config["intensity"] > 0 and out.tobytes() != im.tobytes()
    np.testing.assert_allclose(relative_light(im), relative_light(out), atol=0.0045)


def test_mixed_light_and_detail_are_spatial():
    patch = np.full((128, 256, 3), [140, 130, 120], np.uint8)
    patch[:, 128:] = [120, 130, 140]
    im = Image.fromarray(patch)
    analysis, mask = analyze(im)
    p = predict(analysis, "Neutral professional", colour_only=True)
    grid = np.asarray(p["grid"])
    assert grid[:, 0, 2].mean() > 0 > grid[:, -1, 2].mean()
    out, _ = render(im, p, mask)
    global_only, _ = render(im, {**p, "local_balance": 0}, mask)
    assert (
        np.ptp(np.asarray(out), axis=2).mean()
        < np.ptp(np.asarray(global_only), axis=2).mean()
    )
    patch[:, :128:2] = 60
    analysis, _ = analyze(Image.fromarray(patch))
    grid = np.asarray(analysis["structure"]["grid"])
    assert grid[:, :10, 1].mean() > grid[:, -10:, 1].mean()


def test_position_continuity_and_transparency():
    im = Image.open("frontend/public/coffee.png").convert("RGBA").resize((1200, 800))
    im.paste((20, 80, 130, 0), (10, 20, 110, 120))
    a, mask = analyze(im)
    p = predict(a, "Cinematic", colour_only=True)
    field = np.asarray(p["grid"], np.float32)
    full = sample_field(field, *im.size, 0, 800)
    np.testing.assert_array_equal(
        sample_field(field, *im.size, 333, 666), full[333:666]
    )
    out, _ = render(im, p, mask)
    assert out.size == im.size
    assert out.getchannel("A").tobytes() == im.getchannel("A").tobytes()
    assert out.getpixel((50, 50)) == (20, 80, 130, 0)
    np.testing.assert_allclose(relative_light(im), relative_light(out), atol=0.0045)
    assert render(im, {**p, "intensity": 0}, mask)[0].tobytes() == im.tobytes()
