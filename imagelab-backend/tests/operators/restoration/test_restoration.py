import numpy as np

from app.operators.restoration.dehaze import Dehaze
from app.operators.restoration.shadow_highlight import ShadowHighlight
from app.services.python_exporter import export_pipeline_to_python


def test_restoration_operators_preserve_shapes_and_alpha():
    rng = np.random.default_rng(19)
    bgr = rng.integers(20, 230, size=(24, 24, 3), dtype=np.uint8)
    alpha = np.full((24, 24), 150, dtype=np.uint8)
    bgra = np.dstack([bgr, alpha])
    gray = bgr[:, :, 0]
    gray3d = gray[:, :, np.newaxis]

    for cls, params in (
        (Dehaze, {"strength": 0.7}),
        (ShadowHighlight, {"shadows": 40, "highlights": 30}),
    ):
        assert cls(params).compute(gray).shape == (24, 24)
        assert cls(params).compute(gray3d).shape == (24, 24, 1)
        assert cls(params).compute(bgr).shape == (24, 24, 3)
        out_bgra = cls(params).compute(bgra)
        assert out_bgra.shape == (24, 24, 4)
        assert np.array_equal(out_bgra[:, :, 3], alpha)


def test_dehaze_identity_and_increases_contrast():
    rng = np.random.default_rng(7)
    clean = rng.integers(0, 256, size=(32, 32, 3), dtype=np.uint8)
    # Simulate uniform atmospheric haze veiling the image toward bright gray
    hazy = np.clip(0.35 * clean + 0.65 * 220.0, 0, 255).astype(np.uint8)

    np.testing.assert_array_equal(Dehaze({"strength": 0.0}).compute(hazy), hazy)
    dehazed = Dehaze({"strength": 0.9}).compute(hazy)
    assert float(dehazed.std()) > float(hazy.std())


def test_shadow_highlight_is_monotonic_at_max_highlights():
    ramp = np.tile(np.arange(256, dtype=np.uint8), (8, 1))
    out = ShadowHighlight({"shadows": 0, "highlights": 100}).compute(ramp)
    row = out[0].astype(np.int32)
    assert np.all(np.diff(row) >= 0)


def test_restoration_non_finite_params_fallback():
    img = np.full((16, 16, 3), 120, dtype=np.uint8)
    assert Dehaze({"strength": "nan"}).compute(img).shape == (16, 16, 3)
    assert ShadowHighlight({"shadows": "nan", "highlights": "inf"}).compute(img).shape == (16, 16, 3)


def test_restoration_exporter_parity():
    rng = np.random.default_rng(23)
    img = rng.integers(20, 230, size=(24, 24, 3), dtype=np.uint8)
    steps = [
        {"type": "restoration_dehaze", "params": {"strength": 0.75}},
        {"type": "restoration_shadowhighlight", "params": {"shadows": 40, "highlights": 30}},
    ]
    expected = ShadowHighlight(steps[1]["params"]).compute(Dehaze(steps[0]["params"]).compute(img))

    code, unsupported = export_pipeline_to_python(steps=steps, pipeline_name="Restoration Test")
    assert unsupported == []
    ns: dict = {}
    exec(code, ns)
    actual = ns["run_pipeline"](img.copy())
    assert np.array_equal(actual, expected)
