import math

import numpy as np

from app.operators.base import BaseOperator


def _safe_int(val: object, default: int) -> int:
    try:
        parsed = float(str(val).strip())
        return int(parsed) if math.isfinite(parsed) else default
    except (TypeError, ValueError, OverflowError):
        return default


def normalize_posterize_params(params: dict) -> tuple[str, int, int]:
    """Normalize mode, bits (1..7), and threshold (0..255) consistently for runtime and export."""
    mode = str(params.get("mode", "POSTERIZE")).upper()
    if mode not in ("POSTERIZE", "SOLARIZE", "BOTH"):
        mode = "POSTERIZE"
    bits = max(1, min(7, _safe_int(params.get("bits", 4), 4)))
    threshold = max(0, min(255, _safe_int(params.get("threshold", 128), 128)))
    return mode, bits, threshold


class PosterizeSolarize(BaseOperator):
    """Applies bit-depth posterization and/or intensity-thresholded solarization."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("PosterizeSolarize received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"PosterizeSolarize expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        mode, bits, threshold = normalize_posterize_params(self.params)
        shift = 8 - bits
        mask = np.uint8((0xFF << shift) & 0xFF)

        def _transform(arr: np.ndarray) -> np.ndarray:
            out = arr.copy()
            if mode in ("POSTERIZE", "BOTH"):
                out = (out & mask).astype(np.uint8)
            if mode in ("SOLARIZE", "BOTH"):
                out = np.where(out >= threshold, 255 - out, out).astype(np.uint8)
            return out

        if image.ndim == 3 and image.shape[2] == 4:
            rgb = _transform(image[:, :, :3])
            return np.dstack((rgb, image[:, :, 3]))

        return _transform(image)
