import tracemalloc

import numpy as np
import pytest

from app.exceptions import MemoryLimitExceededException
from app.operators.frequency.dft_spectrum import BYTES_PER_PIXEL, DftSpectrum
from app.operators.registry import get_operator


def test_block_is_registered():
    assert get_operator("frequency_dftspectrum") is DftSpectrum


@pytest.mark.parametrize("shape", [(32, 48), (32, 48, 1), (32, 48, 3), (32, 48, 4)])
def test_output_is_grayscale_uint8_of_the_same_size(shape):
    image = np.random.default_rng(0).integers(0, 256, shape, dtype=np.uint8)
    result = DftSpectrum({}).compute(image)
    assert result.shape == (32, 48)
    assert result.dtype == np.uint8


def test_flat_image_has_all_energy_at_the_centre():
    result = DftSpectrum({}).compute(np.full((32, 32), 100, dtype=np.uint8))
    assert result[16, 16] == 255
    assert np.count_nonzero(result) == 1


def test_vertical_stripes_show_peaks_on_the_horizontal_axis():
    # A pattern that repeats every 8 columns has energy at +/- 4 cycles along x
    stripes = np.tile(np.array([0] * 4 + [255] * 4, dtype=np.uint8), (64, 8))
    result = DftSpectrum({"log_scale": False}).compute(stripes)
    assert result[32, 32 - 8] > 0
    assert result[32, 32 + 8] > 0
    assert result[32 - 8, 32] == 0


def test_log_scale_brightens_weak_frequencies():
    image = np.random.default_rng(1).integers(0, 256, (32, 32), dtype=np.uint8)
    linear = DftSpectrum({"log_scale": False}).compute(image)
    log = DftSpectrum({"log_scale": "TRUE"}).compute(image)
    assert log.mean() > linear.mean()


def test_black_image_gives_black_spectrum():
    result = DftSpectrum({}).compute(np.zeros((16, 16, 3), dtype=np.uint8))
    assert not result.any()


def test_refuses_when_the_working_memory_is_over_the_budget(monkeypatch):
    monkeypatch.setattr("app.utils.image.MAX_WORKING_MEMORY_BYTES", 1024)
    with pytest.raises(MemoryLimitExceededException):
        DftSpectrum({}).compute(np.zeros((40, 50, 3), dtype=np.uint8))


@pytest.mark.parametrize("shape", [(16, 20), (17, 19), (16, 19), (17, 20), (1, 9), (9, 1), (2, 2)])
def test_matches_the_full_centred_fft(shape):
    image = np.random.default_rng(2).integers(0, 256, shape, dtype=np.uint8)
    magnitude = np.log1p(np.abs(np.fft.fftshift(np.fft.fft2(image.astype(np.float64)))))
    expected = magnitude / magnitude.max() * 255
    result = DftSpectrum({}).compute(image)
    np.testing.assert_allclose(result, expected, atol=0.5001)


@pytest.mark.parametrize("shape", [(1080, 1920, 3), (3000, 4000, 3)])
def test_photo_sizes_are_within_the_budget_and_the_estimate(shape):
    image = np.random.default_rng(0).integers(0, 256, shape, dtype=np.uint8)
    tracemalloc.start()
    try:
        result = DftSpectrum({}).compute(image)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert result.shape == shape[:2]
    # OpenCV's own allocations are not all traced, so this only checks the upper bound
    assert peak <= shape[0] * shape[1] * BYTES_PER_PIXEL * 1.05
