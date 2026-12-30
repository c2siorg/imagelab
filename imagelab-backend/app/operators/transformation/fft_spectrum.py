import math

import cv2
import numpy as np

from app.exceptions import MemoryLimitExceededException
from app.operators.base import BaseOperator
from app.utils.image import MAX_WORKING_MEMORY_BYTES


def _safe_int(val: object, default: int) -> int:
    try:
        parsed = float(str(val).strip())
        return int(parsed) if math.isfinite(parsed) else default
    except (TypeError, ValueError, OverflowError):
        return default


def _safe_bool(val: object, default: bool = True) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.strip().lower() in ("true", "1", "yes", "on")
    if isinstance(val, (int, float)):
        return bool(val)
    return default


def normalize_fft_params(params: dict) -> tuple[str, int, bool]:
    """Normalize FFT mode, cutoff_radius (5..250), and log_scale consistently for runtime and export."""
    mode = str(params.get("mode", "SPECTRUM")).upper()
    if mode not in ("SPECTRUM", "LOW_PASS", "HIGH_PASS"):
        mode = "SPECTRUM"
    cutoff = max(5, min(250, _safe_int(params.get("cutoff_radius", 30), 30)))
    log_scale = _safe_bool(params.get("log_scale", True), True)
    return mode, cutoff, log_scale


class FftSpectrum(BaseOperator):
    """Computes a centered 2-D FFT magnitude spectrum or applies ideal low/high-pass frequency filtering."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("FftSpectrum received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"FftSpectrum expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        mode, cutoff, log_scale = normalize_fft_params(self.params)

        h, w = image.shape[:2]
        # Bound FFT working-set memory (float32 input + complex128 FFT + shift/magnitude buffers)
        bytes_per_pixel = 24 if mode == "SPECTRUM" else 32
        estimated_working_bytes = int(h) * int(w) * bytes_per_pixel
        if estimated_working_bytes > MAX_WORKING_MEMORY_BYTES:
            raise MemoryLimitExceededException(
                f"FFT working memory ({estimated_working_bytes} bytes) exceeds limit of {MAX_WORKING_MEMORY_BYTES} bytes."
            )

        if mode == "SPECTRUM":
            if image.ndim == 2:
                gray = image
            elif image.shape[2] == 1:
                gray = image[:, :, 0]
            elif image.shape[2] == 4:
                gray = cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
            else:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

            fshift = np.fft.fftshift(np.fft.fft2(gray.astype(np.float32)))
            mag = np.abs(fshift)
            if log_scale:
                mag = np.log1p(mag)
            max_val = float(mag.max())
            spec = np.clip((mag / max_val) * 255.0, 0, 255).astype(np.uint8) if max_val > 0 else np.zeros_like(gray)

            if image.ndim == 2:
                return spec
            if image.shape[2] == 1:
                return spec[:, :, np.newaxis]
            if image.shape[2] == 4:
                return np.dstack((cv2.cvtColor(spec, cv2.COLOR_GRAY2BGR), image[:, :, 3]))
            return cv2.cvtColor(spec, cv2.COLOR_GRAY2BGR)

        cy, cx = h // 2, w // 2
        yy, xx = np.ogrid[:h, :w]
        dist_sq = (yy - cy) ** 2 + (xx - cx) ** 2
        r_sq = cutoff * cutoff
        mask = dist_sq <= r_sq if mode == "LOW_PASS" else dist_sq > r_sq

        def _filter_2d(channel: np.ndarray) -> np.ndarray:
            fshift = np.fft.fftshift(np.fft.fft2(channel.astype(np.float32)))
            filtered = fshift * mask
            spatial = np.real(np.fft.ifft2(np.fft.ifftshift(filtered)))
            return np.clip(np.rint(spatial), 0, 255).astype(np.uint8)

        if image.ndim == 2:
            return _filter_2d(image)
        if image.shape[2] == 1:
            return _filter_2d(image[:, :, 0])[:, :, np.newaxis]
        if image.shape[2] == 4:
            bgr = np.stack([_filter_2d(image[:, :, c]) for c in range(3)], axis=2)
            return np.dstack((bgr, image[:, :, 3]))
        return np.stack([_filter_2d(image[:, :, c]) for c in range(3)], axis=2)
