import numpy as np

from app.operators.base import BaseOperator
from app.utils.image import check_working_memory
from app.utils.params import safe_int

MIN_CUTOFF = 1
MAX_CUTOFF = 500
DEFAULT_CUTOFF = 30
MIN_ORDER = 1
MAX_ORDER = 10
DEFAULT_ORDER = 2
FILTER_TYPES = ("LOW_PASS", "HIGH_PASS")
SHAPES = ("IDEAL", "GAUSSIAN", "BUTTERWORTH")
# Below this range the high-pass result is only floating-point noise (e.g. from a flat image)
HIGH_PASS_TOLERANCE = 1e-6
# Peak size of the temporary arrays, in bytes per pixel: half of the float32 mask, half of the
# complex128 spectrum of one channel and its float64 inverse, and the float32 result per channel
FIXED_BYTES_PER_PIXEL = 2 + 8 + 8
BYTES_PER_CHANNEL_PER_PIXEL = 4


def parse_cutoff(value: object) -> int:
    """Clamp the cutoff to its range; the default replaces values that are not a finite number."""
    return safe_int(value, DEFAULT_CUTOFF, MIN_CUTOFF, MAX_CUTOFF)


def parse_order(value: object) -> int:
    """Clamp the Butterworth filter order to its range; the default replaces non-finite values."""
    return safe_int(value, DEFAULT_ORDER, MIN_ORDER, MAX_ORDER)


class FrequencyFilter(BaseOperator):
    """Keeps the low or the high frequencies of an image using the 2D DFT.

    Each colour channel is transformed with the DFT, multiplied by a mask
    centred on the zero frequency and transformed back. A low-pass mask blurs
    the image; a high-pass mask keeps edges and fine detail. The "IDEAL" shape
    is a hard circle (it shows ringing around edges), "GAUSSIAN" falls off
    smoothly, and "BUTTERWORTH" transitions smoothly with steepness controlled
    by "order". Alpha is left unchanged.
    """

    def compute(self, image: np.ndarray) -> np.ndarray:
        filter_type = str(self.params.get("filter_type", "LOW_PASS")).upper()
        shape = str(self.params.get("shape", "GAUSSIAN")).upper()
        if filter_type not in FILTER_TYPES:
            raise ValueError(f"'filter_type' must be one of {', '.join(FILTER_TYPES)}, got {filter_type!r}.")
        if shape not in SHAPES:
            raise ValueError(f"'shape' must be one of {', '.join(SHAPES)}, got {shape!r}.")
        cutoff = parse_cutoff(self.params.get("cutoff", DEFAULT_CUTOFF))
        order = parse_order(self.params.get("order", DEFAULT_ORDER))

        alpha = None
        if image.ndim == 3 and image.shape[2] == 4:
            alpha = image[:, :, 3:4]
            image = image[:, :, :3]

        rows, cols = image.shape[:2]
        n_channels = 1 if image.ndim == 2 else image.shape[2]
        check_working_memory(rows * cols * (FIXED_BYTES_PER_PIXEL + n_channels * BYTES_PER_CHANNEL_PER_PIXEL))
        # The spectrum of a real image is symmetric, so only columns 0 to cols // 2 are needed
        y = np.fft.ifftshift(np.arange(rows) - rows // 2)[:, np.newaxis]
        x = np.arange(cols // 2 + 1)
        distance_sq = y**2 + x**2
        if shape == "IDEAL":
            mask = distance_sq <= cutoff**2
        elif shape == "BUTTERWORTH":
            with np.errstate(over="ignore"):
                mask = 1.0 / (1.0 + (distance_sq / (cutoff**2)) ** order)
        else:
            mask = np.exp(-distance_sq / (2.0 * cutoff**2))
        if filter_type == "HIGH_PASS":
            mask = 1.0 - mask
        mask = mask.astype(np.float32)
        del distance_sq

        channels = image[:, :, np.newaxis] if image.ndim == 2 else image
        filtered = np.empty(channels.shape, dtype=np.float32)
        for c in range(channels.shape[2]):
            # The 2D FFT one axis at a time, so that the column passes can work in place
            spectrum = np.fft.rfft(channels[:, :, c], axis=1)
            np.fft.fft(spectrum, axis=0, out=spectrum)
            spectrum *= mask
            np.fft.ifft(spectrum, axis=0, out=spectrum)
            filtered[:, :, c] = np.fft.irfft(spectrum, n=cols, axis=1)
            del spectrum

        if filter_type == "HIGH_PASS":
            # High-pass output is centred on 0 with negative values, so stretch it to 0-255
            low, high = filtered.min(), filtered.max()
            if high - low > HIGH_PASS_TOLERANCE:
                filtered -= low
                filtered *= 255 / (high - low)
            else:
                filtered[:] = 0
        np.round(filtered, out=filtered)
        result = np.clip(filtered, 0, 255, out=filtered).astype(np.uint8)

        if image.ndim == 2:
            result = result[:, :, 0]
        if alpha is not None:
            result = np.concatenate([result, alpha], axis=2)
        return result
