import numpy as np
import pytest

from app.operators.filtering.custom_kernel import CustomKernel
from app.services.python_exporter import export_pipeline_to_python


def test_custom_kernel_presets_and_shapes():
    rng = np.random.default_rng(11)
    bgr = rng.integers(0, 256, size=(20, 20, 3), dtype=np.uint8)
    alpha = np.full((20, 20), 180, dtype=np.uint8)
    bgra = np.dstack([bgr, alpha])

    for preset in ("SHARPEN", "EDGE", "EMBOSS", "BOX"):
        out = CustomKernel({"preset": preset, "normalize": preset == "BOX"}).compute(bgra)
        assert out.shape == (20, 20, 4)
        assert out.dtype == np.uint8
        assert np.array_equal(out[:, :, 3], alpha)

    gray = bgr[:, :, 0]
    assert CustomKernel({"preset": "SHARPEN"}).compute(gray).shape == (20, 20)
    gray3d = gray[:, :, np.newaxis]
    assert CustomKernel({"preset": "SHARPEN"}).compute(gray3d).shape == (20, 20, 1)

    # Default Box Blur (normalize=False) must preserve a constant image instead of saturating to white
    flat = np.full((16, 16, 3), 100, dtype=np.uint8)
    assert np.array_equal(CustomKernel({"preset": "BOX"}).compute(flat), flat)


def test_custom_kernel_5x5_and_validation():
    img = np.full((16, 16), 100, dtype=np.uint8)
    row = ",".join(["1"] * 5)
    k5 = ";".join([row] * 5)
    out = CustomKernel({"preset": "CUSTOM", "kernel": k5, "normalize": True}).compute(img)
    assert out.shape == (16, 16)
    assert int(out.mean()) == 100

    with pytest.raises(ValueError):
        CustomKernel({"preset": "CUSTOM", "kernel": "1,2;3,4"}).compute(img)
    with pytest.raises(ValueError):
        CustomKernel({"preset": "CUSTOM", "kernel": "1,,2,3; 0,0,0; 0,0,0"}).compute(img)
    with pytest.raises(ValueError):
        CustomKernel({"preset": "CUSTOM", "kernel": "1e39,0,0; 0,0,0; 0,0,0"}).compute(img)


def test_custom_kernel_zero_sum_decimal_tolerance():
    img = np.full((16, 16), 100, dtype=np.uint8)
    for k in ("0.1,0.6,-0.7; 0,0,0; 0,0,0", "33.3,66.6,-99.9; 0,0,0; 0,0,0"):
        out = CustomKernel({"preset": "CUSTOM", "kernel": k, "normalize": True}).compute(img)
        assert int(out.max()) == 0


def test_custom_kernel_exporter_parity():
    rng = np.random.default_rng(3)
    img = rng.integers(0, 256, size=(16, 16, 3), dtype=np.uint8)
    params = {"preset": "SHARPEN", "normalize": True}
    expected = CustomKernel(params).compute(img)

    code, unsupported = export_pipeline_to_python(
        steps=[{"type": "filtering_customkernel", "params": params}],
        pipeline_name="Custom Kernel Test",
    )
    assert unsupported == []
    ns: dict = {}
    exec(code, ns)
    actual = ns["run_pipeline"](img.copy())
    assert np.array_equal(actual, expected)
