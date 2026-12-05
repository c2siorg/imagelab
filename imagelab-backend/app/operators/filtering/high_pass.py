import math

import cv2
import numpy as np

from app.operators.base import BaseOperator


def _safe_float(val: object, default: float) -> float:
    try:
        out = float(val)  # type: ignore[arg-type]
        return out if math.isfinite(out) else default
    except (TypeError, ValueError):
        return default


def _safe_int(val: object, default: int) -> int:
    try:
        parsed = float(str(val).strip())
        return int(parsed) if math.isfinite(parsed) else default
    except (TypeError, ValueError, OverflowError):
        return default


def normalize_highpass_params(params: dict) -> tuple[str, int, float, int]:
    """Normalize mode, odd kernel_size (3..31), strength (0.1..4.0), and bias (0..255)."""
    mode = str(params.get("mode", "HIGH_PASS")).upper()
    if mode not in ("HIGH_PASS", "DETAIL_BOOST"):
        mode = "HIGH_PASS"
    ksize = max(3, min(31, _safe_int(params.get("kernel_size", 9), 9)))
    if ksize % 2 == 0:
        ksize += 1
    strength = max(0.1, min(4.0, _safe_float(params.get("strength", 1.0), 1.0)))
    bias = max(0, min(255, _safe_int(params.get("bias", 128), 128)))
    return mode, ksize, strength, bias


class HighPassFilter(BaseOperator):
    """Extracts high-frequency details or boosts local contrast via Gaussian subtraction."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("HighPassFilter received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"HighPassFilter expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        mode, ksize, strength, bias = normalize_highpass_params(self.params)

        def _apply(src: np.ndarray) -> np.ndarray:
            low_pass = cv2.GaussianBlur(src, (ksize, ksize), 0).astype(np.float32)
            src_f = src.astype(np.float32)
            high = src_f - low_pass
            out = src_f + high * strength if mode == "DETAIL_BOOST" else high * strength + float(bias)
            return np.clip(out, 0, 255).astype(np.uint8)

        if image.ndim == 3 and image.shape[2] == 4:
            rgb = _apply(image[:, :, :3])
            return np.dstack((rgb, image[:, :, 3]))

        if image.ndim == 3 and image.shape[2] == 1:
            return _apply(image[:, :, 0])[:, :, np.newaxis]

        return _apply(image)
