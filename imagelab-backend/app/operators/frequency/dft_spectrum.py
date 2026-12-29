import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.image import check_working_memory

# Peak size of the temporary arrays, in bytes per pixel: the uint8 grayscale copy, its
# float64 copy inside the FFT and half of the complex128 spectrum
BYTES_PER_PIXEL = 1 + 8 + 8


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

        # The spectrum of a real image is symmetric, so only the left half is computed, in place
        rows, cols = gray.shape
        spectrum = np.fft.rfft(gray, axis=1)
        np.fft.fft(spectrum, axis=0, out=spectrum)
        magnitude = np.abs(spectrum)
        del spectrum
        raw_log = self.params.get("log_scale", True)
        log_scale = raw_log.strip().upper() in ("TRUE", "1", "YES") if isinstance(raw_log, str) else bool(raw_log)
        if log_scale:
            np.log1p(magnitude, out=magnitude)

        peak = magnitude.max()
        if peak <= 0:
            return np.zeros(gray.shape, dtype=np.uint8)
        magnitude /= peak
        magnitude *= 255
        half = np.round(magnitude, out=magnitude).astype(np.uint8)

        # Column -k is column k with the rows negated
        full = np.empty((rows, cols), dtype=np.uint8)
        full[:, : half.shape[1]] = half
        mirrored = half[:, 1 : cols - half.shape[1] + 1][:, ::-1]
        full[0, half.shape[1] :] = mirrored[0]
        full[1:, half.shape[1] :] = mirrored[:0:-1]
        return np.fft.fftshift(full)
