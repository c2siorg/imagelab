import numpy as np

from app.operators.augmentation.pixelate import Pixelate
from app.services.python_exporter import export_pipeline_to_python


def test_pixelate_preserves_shapes_and_alpha():
    rng = np.random.default_rng(5)
    bgr = rng.integers(0, 256, size=(24, 24, 3), dtype=np.uint8)
    alpha = np.full((24, 24), 190, dtype=np.uint8)
    bgra = np.dstack([bgr, alpha])
    gray = bgr[:, :, 0]
    gray3d = gray[:, :, np.newaxis]

    assert Pixelate({"block_size": 4}).compute(gray).shape == (24, 24)
    assert Pixelate({"block_size": 4}).compute(gray3d).shape == (24, 24, 1)
    assert Pixelate({"block_size": 4}).compute(bgr).shape == (24, 24, 3)

    out_bgra = Pixelate({"block_size": 4}).compute(bgra)
    assert out_bgra.shape == (24, 24, 4)
    assert np.array_equal(out_bgra[:, :, 3], alpha)


def test_pixelate_clamping_and_invalid_values():
    rng = np.random.default_rng(11)
    bgr = rng.integers(0, 256, size=(32, 32, 3), dtype=np.uint8)

    assert np.array_equal(Pixelate({"block_size": 1}).compute(bgr), Pixelate({"block_size": 2}).compute(bgr))
    assert np.array_equal(Pixelate({"block_size": 999}).compute(bgr), Pixelate({"block_size": 64}).compute(bgr))
    assert np.array_equal(Pixelate({"block_size": "inf"}).compute(bgr), Pixelate({"block_size": 12}).compute(bgr))
    assert np.array_equal(Pixelate({"block_size": "bad"}).compute(bgr), Pixelate({"block_size": 12}).compute(bgr))


def test_pixelate_exporter_parity():
    rng = np.random.default_rng(5)
    bgr = rng.integers(0, 256, size=(24, 24, 3), dtype=np.uint8)
    alpha = np.full((24, 24), 190, dtype=np.uint8)
    bgra = np.dstack([bgr, alpha])
    gray = bgr[:, :, 0]
    gray3d = gray[:, :, np.newaxis]

    params = {"block_size": "8.0"}
    code, unsupported = export_pipeline_to_python(
        steps=[{"type": "augmentation_pixelate", "params": params}],
        pipeline_name="Pixelate Test",
    )
    assert unsupported == []

    namespace: dict = {}
    exec(code, namespace)
    run_pipeline = namespace["run_pipeline"]

    for img in (gray, gray3d, bgr, bgra):
        expected = Pixelate(params).compute(img)
        actual = run_pipeline(img.copy())
        assert np.array_equal(actual, expected)
