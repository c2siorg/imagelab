import numpy as np

from app.operators.augmentation.color_jitter import ColorJitter, normalize_color_jitter_params
from app.services.python_exporter.generator import export_pipeline_to_python


def test_color_jitter_shapes_and_alpha_preserved():
    op = ColorJitter({"hue_shift": 20, "saturation_scale": 0.3, "value_scale": 0.3, "seed": 42})

    img_2d = np.full((32, 32), 120, dtype=np.uint8)
    out_2d = op.compute(img_2d)
    assert out_2d.shape == (32, 32)
    assert out_2d.dtype == np.uint8

    img_3d_gray = np.full((32, 32, 1), 120, dtype=np.uint8)
    out_3d_gray = op.compute(img_3d_gray)
    assert out_3d_gray.shape == (32, 32, 1)

    img_bgr = np.full((32, 32, 3), 120, dtype=np.uint8)
    out_bgr = op.compute(img_bgr)
    assert out_bgr.shape == (32, 32, 3)

    img_bgra = np.full((32, 32, 4), 120, dtype=np.uint8)
    img_bgra[:, :, 3] = 77
    out_bgra = op.compute(img_bgra)
    assert out_bgra.shape == (32, 32, 4)
    assert np.array_equal(out_bgra[:, :, 3], img_bgra[:, :, 3])


def test_color_jitter_clamping_and_invalid_params():
    low = {"hue_shift": -10, "saturation_scale": 5, "value_scale": -1}
    assert normalize_color_jitter_params(low) == (0.0, 1.0, 0.0, 0)
    high = {"hue_shift": 200, "saturation_scale": "nan", "value_scale": "inf"}
    assert normalize_color_jitter_params(high) == (90.0, 0.3, 0.3, 0)
    assert normalize_color_jitter_params({"hue_shift": "abc", "seed": "bad"}) == (15.0, 0.3, 0.3, 0)

    img = np.full((16, 16, 3), 120, dtype=np.uint8)
    # Negative seeds must not crash either the operator or the exported script
    neg_params = {"hue_shift": 15, "saturation_scale": 0.3, "value_scale": 0.3, "seed": -5}
    out = ColorJitter(neg_params).compute(img)
    assert out.shape == img.shape
    script = export_pipeline_to_python([{"type": "augmentation_colorjitter", "params": neg_params}])[0]
    assert "default_rng(None)" in script
    namespace: dict = {}
    exec(script, namespace)
    assert namespace["run_pipeline"](img.copy()).shape == img.shape


def test_color_jitter_changes_image_and_is_reproducible():
    rng = np.random.default_rng(12)
    bgr = rng.integers(30, 220, size=(24, 24, 3), dtype=np.uint8)
    params = {"hue_shift": 20, "saturation_scale": 0.4, "value_scale": 0.3, "seed": 42}

    first = ColorJitter(params).compute(bgr)
    second = ColorJitter(params).compute(bgr)
    assert not np.array_equal(first, bgr)
    assert np.array_equal(first, second)


def test_color_jitter_exporter_parity():
    rng = np.random.default_rng(7)
    bgr = rng.integers(20, 230, size=(24, 24, 3), dtype=np.uint8)
    bgra = np.dstack((bgr, np.full((24, 24), 180, dtype=np.uint8)))
    gray = bgr[:, :, 0]
    gray3d = gray[:, :, np.newaxis]
    params = {"hue_shift": 15, "saturation_scale": 0.4, "value_scale": 0.25, "seed": 99}

    script = export_pipeline_to_python([{"type": "augmentation_colorjitter", "params": params}])[0]
    assert "import numpy as np" in script
    namespace: dict = {}
    exec(script, namespace)

    for img in (gray, gray3d, bgr, bgra):
        expected = ColorJitter(params).compute(img)
        actual = namespace["run_pipeline"](img.copy())
        assert np.array_equal(actual, expected)
