import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.image import check_working_memory

# Peak size of the temporary arrays, in bytes per pixel: the float64 grayscale copy, the complex
# FFT and its shifted copy, then the magnitude and its log
BYTES_PER_PIXEL = 8 + 16 + 16 + 8 + 8


class DftSpectrum(BaseOperator):
    """Shows the magnitude spectrum of the image's 2D Fourier transform.

    The image is converted to grayscale, transformed with the DFT and shifted so
    the zero frequency is in the centre. Low frequencies (smooth areas) end up
    near the centre and high frequencies (edges, fine detail) towards the edges.
    The magnitude is log-scaled by default so the weaker frequencies are visible,
    then stretched to 0-255.
    """

    def compute(self, image: np.ndarray) -> np.ndarray:
        check_working_memory(image.shape[0] * image.shape[1] * BYTES_PER_PIXEL)
        if image.ndim == 3 and image.shape[2] == 4:
            gray = cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
        elif image.ndim == 3 and image.shape[2] == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        elif image.ndim == 3:
            gray = image[:, :, 0]
        else:
            gray = image

        spectrum = np.fft.fftshift(np.fft.fft2(gray.astype(np.float64)))
        magnitude = np.abs(spectrum)
        raw_log = self.params.get("log_scale", True)
        log_scale = raw_log.strip().upper() in ("TRUE", "1", "YES") if isinstance(raw_log, str) else bool(raw_log)
        if log_scale:
            magnitude = np.log1p(magnitude)

        peak = magnitude.max()
        if peak <= 0:
            return np.zeros(gray.shape, dtype=np.uint8)
        return np.round(magnitude / peak * 255).astype(np.uint8)
