import numpy as np

from app.operators.base import BaseOperator
from app.utils.image import check_working_memory

MIN_CUTOFF = 1
MAX_CUTOFF = 500
FILTER_TYPES = ("LOW_PASS", "HIGH_PASS")
SHAPES = ("IDEAL", "GAUSSIAN")
# Below this range the high-pass result is only floating-point noise (e.g. from a flat image)
HIGH_PASS_TOLERANCE = 1e-6
# Peak size of the temporary arrays, in bytes per pixel: the distance grid and the mask, the
# complex FFT buffers for one channel (fft2, shifted, masked, unshifted, ifft2), and the float64
# result for each channel with its copy while stretching
FIXED_BYTES_PER_PIXEL = 8 + 8 + 5 * 16
BYTES_PER_CHANNEL_PER_PIXEL = 2 * 8


class FrequencyFilter(BaseOperator):
    """Keeps the low or the high frequencies of an image using the 2D DFT.

    Each colour channel is transformed with the DFT, multiplied by a mask
    centred on the zero frequency and transformed back. A low-pass mask blurs
    the image; a high-pass mask keeps edges and fine detail. The "IDEAL" shape
    is a hard circle (it shows ringing around edges) and the "GAUSSIAN" shape
    falls off smoothly. Alpha is left unchanged.
    """

    def compute(self, image: np.ndarray) -> np.ndarray:
        filter_type = str(self.params.get("filter_type", "LOW_PASS")).upper()
        shape = str(self.params.get("shape", "GAUSSIAN")).upper()
        if filter_type not in FILTER_TYPES:
            raise ValueError(f"'filter_type' must be one of {', '.join(FILTER_TYPES)}, got {filter_type!r}.")
        if shape not in SHAPES:
            raise ValueError(f"'shape' must be one of {', '.join(SHAPES)}, got {shape!r}.")
        try:
            cutoff = int(float(self.params.get("cutoff", 30)))
        except (TypeError, ValueError):
            cutoff = 30
        cutoff = max(MIN_CUTOFF, min(MAX_CUTOFF, cutoff))

        alpha = None
        if image.ndim == 3 and image.shape[2] == 4:
            alpha = image[:, :, 3:4]
            image = image[:, :, :3]

        rows, cols = image.shape[:2]
        n_channels = 1 if image.ndim == 2 else image.shape[2]
        check_working_memory(rows * cols * (FIXED_BYTES_PER_PIXEL + n_channels * BYTES_PER_CHANNEL_PER_PIXEL))
        y, x = np.ogrid[:rows, :cols]
        distance_sq = (y - rows // 2) ** 2 + (x - cols // 2) ** 2
        if shape == "IDEAL":
            mask = (distance_sq <= cutoff**2).astype(np.float64)
        else:
            mask = np.exp(-distance_sq / (2.0 * cutoff**2))
        if filter_type == "HIGH_PASS":
            mask = 1.0 - mask

        channels = image[:, :, np.newaxis] if image.ndim == 2 else image
        filtered = np.empty(channels.shape, dtype=np.float64)
        for c in range(channels.shape[2]):
            spectrum = np.fft.fftshift(np.fft.fft2(channels[:, :, c].astype(np.float64)))
            filtered[:, :, c] = np.real(np.fft.ifft2(np.fft.ifftshift(spectrum * mask)))

        if filter_type == "HIGH_PASS":
            # High-pass output is centred on 0 with negative values, so stretch it to 0-255
            low, high = filtered.min(), filtered.max()
            filtered = (
                (filtered - low) / (high - low) * 255 if high - low > HIGH_PASS_TOLERANCE else np.zeros_like(filtered)
            )
        result = np.clip(np.round(filtered), 0, 255).astype(np.uint8)

        if image.ndim == 2:
            result = result[:, :, 0]
        if alpha is not None:
            result = np.concatenate([result, alpha], axis=2)
        return result
