import tracemalloc

import numpy as np
import pytest

from app.exceptions import MemoryLimitExceededException
from app.operators.frequency.frequency_filter import BYTES_PER_CHANNEL_PER_PIXEL, FIXED_BYTES_PER_PIXEL, FrequencyFilter
from app.operators.registry import get_operator


def _noisy_image(shape=(64, 64, 3)) -> np.ndarray:
    return np.random.default_rng(0).integers(0, 256, shape, dtype=np.uint8)


def test_block_is_registered():
    assert get_operator("frequency_filter") is FrequencyFilter


@pytest.mark.parametrize("shape", [(40, 50), (40, 50, 1), (40, 50, 3), (40, 50, 4)])
@pytest.mark.parametrize("filter_type", ["LOW_PASS", "HIGH_PASS"])
@pytest.mark.parametrize("mask_shape", ["IDEAL", "GAUSSIAN", "BUTTERWORTH"])
def test_output_keeps_shape_and_dtype(shape, filter_type, mask_shape):
    params = {"filter_type": filter_type, "shape": mask_shape, "cutoff": 10}
    result = FrequencyFilter(params).compute(_noisy_image(shape))
    assert result.shape == shape
    assert result.dtype == np.uint8


@pytest.mark.parametrize("mask_shape", ["IDEAL", "GAUSSIAN", "BUTTERWORTH"])
def test_low_pass_smooths_the_image(mask_shape):
    image = _noisy_image()
    result = FrequencyFilter({"filter_type": "LOW_PASS", "shape": mask_shape, "cutoff": 5}).compute(image)
    assert result.astype(float).std() < image.astype(float).std() / 2


def test_low_pass_keeps_a_flat_image():
    image = np.full((32, 32, 3), 120, dtype=np.uint8)
    result = FrequencyFilter({"filter_type": "LOW_PASS", "cutoff": 3}).compute(image)
    np.testing.assert_array_equal(result, image)


def test_low_pass_with_the_largest_ideal_cutoff_changes_nothing():
    image = _noisy_image((32, 32, 3))
    result = FrequencyFilter({"filter_type": "LOW_PASS", "shape": "IDEAL", "cutoff": 500}).compute(image)
    np.testing.assert_array_equal(result, image)


def test_high_pass_of_a_flat_image_is_black():
    image = np.full((32, 32), 200, dtype=np.uint8)
    result = FrequencyFilter({"filter_type": "HIGH_PASS", "cutoff": 10}).compute(image)
    assert not result.any()


def test_high_pass_highlights_an_edge():
    image = np.zeros((64, 64), dtype=np.uint8)
    image[:, 32:] = 255
    result = FrequencyFilter({"filter_type": "HIGH_PASS", "shape": "GAUSSIAN", "cutoff": 5}).compute(image)
    edge = np.abs(result[:, 31:33].astype(int) - 128).mean()
    flat = np.abs(result[:, 12:14].astype(int) - 128).mean()
    assert edge > flat


def test_alpha_is_kept():
    image = _noisy_image((20, 20, 4))
    result = FrequencyFilter({"filter_type": "HIGH_PASS"}).compute(image)
    np.testing.assert_array_equal(result[:, :, 3], image[:, :, 3])


@pytest.mark.parametrize(
    ("cutoff", "clamped"), [(0, 1), (-5, 1), (9999, 500), ("abc", 30), ("inf", 30), ("1e999", 30), (10**400, 500)]
)
def test_cutoff_is_clamped(cutoff, clamped):
    image = _noisy_image((32, 32))
    result = FrequencyFilter({"cutoff": cutoff}).compute(image)
    np.testing.assert_array_equal(result, FrequencyFilter({"cutoff": clamped}).compute(image))


@pytest.mark.parametrize("params", [{"filter_type": "BAND_PASS"}, {"shape": "CHEBYSHEV"}])
def test_unknown_options_raise_a_clear_error(params):
    with pytest.raises(ValueError, match="must be one of"):
        FrequencyFilter(params).compute(_noisy_image((8, 8)))


@pytest.mark.parametrize("shape", [(17, 19), (17, 19, 3)])
@pytest.mark.parametrize("mask_shape", ["IDEAL", "GAUSSIAN", "BUTTERWORTH"])
def test_high_pass_of_a_flat_odd_sized_image_is_black(shape, mask_shape):
    # The inverse FFT leaves only rounding noise on a flat image, which must not be stretched to full contrast
    image = np.full(shape, 137, dtype=np.uint8)
    result = FrequencyFilter({"filter_type": "HIGH_PASS", "shape": mask_shape, "cutoff": 5}).compute(image)
    assert not result.any()


def test_refuses_when_the_working_memory_is_over_the_budget(monkeypatch):
    monkeypatch.setattr("app.utils.image.MAX_WORKING_MEMORY_BYTES", 1024)
    with pytest.raises(MemoryLimitExceededException):
        FrequencyFilter({}).compute(_noisy_image((40, 50, 3)))


@pytest.mark.parametrize(("order", "clamped"), [(0, 1), (-3, 1), (99, 10), ("abc", 2), ("inf", 2), ("1e999", 2)])
def test_order_is_clamped(order, clamped):
    image = _noisy_image((32, 32))
    result = FrequencyFilter({"shape": "BUTTERWORTH", "cutoff": 6, "order": order}).compute(image)
    expected = FrequencyFilter({"shape": "BUTTERWORTH", "cutoff": 6, "order": clamped}).compute(image)
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize("shape", [(16, 20), (17, 19), (16, 19), (17, 20), (1, 9), (9, 1), (2, 2)])
@pytest.mark.parametrize("mask_shape", ["IDEAL", "GAUSSIAN", "BUTTERWORTH"])
def test_low_pass_matches_the_full_centred_fft(shape, mask_shape):
    image = _noisy_image(shape)
    y, x = np.ogrid[: shape[0], : shape[1]]
    distance_sq = (y - shape[0] // 2) ** 2 + (x - shape[1] // 2) ** 2
    if mask_shape == "IDEAL":
        mask = distance_sq <= 4**2
    elif mask_shape == "BUTTERWORTH":
        with np.errstate(over="ignore"):
            mask = 1.0 / (1.0 + (distance_sq / (4**2)) ** 2)
    else:
        mask = np.exp(-distance_sq / (2 * 4**2))
    spectrum = np.fft.fftshift(np.fft.fft2(image.astype(np.float64)))
    expected = np.clip(np.real(np.fft.ifft2(np.fft.ifftshift(spectrum * mask))), 0, 255)
    result = FrequencyFilter({"shape": mask_shape, "cutoff": 4}).compute(image)
    np.testing.assert_allclose(result, expected, atol=0.5001)


@pytest.mark.parametrize("shape", [(600, 800, 3), (1080, 1920, 3), (3000, 4000, 3)])
@pytest.mark.parametrize("filter_type", ["LOW_PASS", "HIGH_PASS"])
def test_photo_sizes_are_within_the_budget_and_the_estimate(shape, filter_type):
    image = _noisy_image(shape)
    tracemalloc.start()
    try:
        result = FrequencyFilter({"filter_type": filter_type}).compute(image)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert result.shape == shape
    estimate = shape[0] * shape[1] * (FIXED_BYTES_PER_PIXEL + 3 * BYTES_PER_CHANNEL_PER_PIXEL)
    assert peak <= estimate * 1.05
