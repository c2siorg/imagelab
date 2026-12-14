import cv2
import numpy as np

from app.operators.base import BaseOperator

MAX_FFT_PIXELS = 16_000_000


def _compute_log_magnitude_spectrum(gray: np.ndarray) -> np.ndarray:
    """Compute centered log-magnitude 2D FFT spectrum normalized to uint8 [0, 255]."""
    f = np.fft.fft2(gray.astype(np.float32))
    fshift = np.fft.fftshift(f)
    magnitude = np.log1p(np.abs(fshift))
    max_val = float(magnitude.max())
    if max_val > 0.0:
        magnitude = (magnitude / max_val) * 255.0
    return np.clip(magnitude, 0, 255).astype(np.uint8)


class FFTSpectrum(BaseOperator):
    """Computes the centered 2D FFT log-magnitude spectrum of an image."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("FFTSpectrum received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(f"FFTSpectrum expects 2-D or 3-D (1, 3, 4 channels), got shape {image.shape}.")
        if image.shape[0] * image.shape[1] > MAX_FFT_PIXELS:
            raise ValueError("Image exceeds maximum supported pixel count for FFT.")

        if image.ndim == 2:
            return _compute_log_magnitude_spectrum(image)
        if image.shape[2] == 1:
            return _compute_log_magnitude_spectrum(image[:, :, 0])[:, :, np.newaxis]

        gray = cv2.cvtColor(image[:, :, :3], cv2.COLOR_BGR2GRAY)
        spec_bgr = cv2.cvtColor(_compute_log_magnitude_spectrum(gray), cv2.COLOR_GRAY2BGR)
        if image.shape[2] == 4:
            return np.dstack((spec_bgr, image[:, :, 3]))
        return spec_bgr
