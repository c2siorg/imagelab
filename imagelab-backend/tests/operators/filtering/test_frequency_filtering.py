import numpy as np

from app.operators.filtering.fft_spectrum import FFTSpectrum
from app.operators.filtering.frequency_filter import FrequencyFilter
from app.services.python_exporter import export_pipeline_to_python


def test_fft_spectrum_preserves_shapes_and_alpha():
    gray = np.full((24, 24), 100, dtype=np.uint8)
    gray[8:16, 8:16] = 220
    assert FFTSpectrum({}).compute(gray).shape == (24, 24)

    gray3d = gray[:, :, np.newaxis]
    assert FFTSpectrum({}).compute(gray3d).shape == (24, 24, 1)

    bgr = np.dstack([gray, gray, gray])
    assert FFTSpectrum({}).compute(bgr).shape == (24, 24, 3)

    alpha = np.full((24, 24), 77, dtype=np.uint8)
    bgra = np.dstack([bgr, alpha])
    out_bgra = FFTSpectrum({}).compute(bgra)
    assert out_bgra.shape == (24, 24, 4)
    assert np.array_equal(out_bgra[:, :, 3], alpha)


def test_frequency_filter_low_and_high_pass_preserve_shapes_and_alpha():
    rng = np.random.default_rng(7)
    img = rng.integers(0, 256, size=(32, 32, 3), dtype=np.uint8)
    alpha = np.full((32, 32), 200, dtype=np.uint8)
    bgra = np.dstack([img, alpha])

    for ftype in ("IDEAL", "BUTTERWORTH", "GAUSSIAN"):
        for mode in ("LOW_PASS", "HIGH_PASS"):
            op = FrequencyFilter({"filter_type": ftype, "pass_mode": mode, "d0": 10, "order": 2})
            out = op.compute(bgra)
            assert out.shape == (32, 32, 4)
            assert out.dtype == np.uint8
            assert np.array_equal(out[:, :, 3], alpha)

    gray3d = img[:, :, :1]
    assert FrequencyFilter({"d0": 12}).compute(gray3d).shape == (32, 32, 1)


def test_frequency_filter_odd_dimensions_flat_image_high_pass():
    flat = np.full((17, 19), 200, dtype=np.uint8)
    out = FrequencyFilter({"filter_type": "GAUSSIAN", "pass_mode": "HIGH_PASS", "d0": 1}).compute(flat)
    assert out.shape == (17, 19)
    assert int(out.max()) == 0


def test_exported_fft_spectrum_script_includes_numpy_and_runs():
    code, unsupported = export_pipeline_to_python(
        steps=[{"type": "filtering_fftspectrum", "params": {}}],
        pipeline_name="FFT Test",
    )
    assert unsupported == []
    assert "import numpy as np" in code
