import math

import cv2
import numpy as np

from app.operators.base import BaseOperator

_THRESH_TYPES = {
    "BINARY": cv2.THRESH_BINARY,
    "BINARY_INV": cv2.THRESH_BINARY_INV,
    "TOZERO": cv2.THRESH_TOZERO,
}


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


def normalize_percentile_params(params: dict) -> tuple[float, str, int]:
    """Normalize percentile (1..99), threshold_type, and max_value (1..255) for runtime and export."""
    percentile = max(1.0, min(99.0, _safe_float(params.get("percentile", 50.0), 50.0)))
    thresh_key = str(params.get("threshold_type", "BINARY")).upper()
    if thresh_key not in _THRESH_TYPES:
        thresh_key = "BINARY"
    max_val = max(1, min(255, _safe_int(params.get("max_value", 255), 255)))
    return percentile, thresh_key, max_val


class PercentileThreshold(BaseOperator):
    """Thresholds an image dynamically at the p-th intensity percentile."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("PercentileThreshold received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"PercentileThreshold expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        percentile, thresh_key, max_val = normalize_percentile_params(self.params)
        thresh_type = _THRESH_TYPES[thresh_key]

        if image.ndim == 2:
            gray = image
        elif image.shape[2] == 1:
            gray = image[:, :, 0]
        elif image.shape[2] == 4:
            gray = cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
        else:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        thresh_val = float(np.percentile(gray, percentile))
        _, out = cv2.threshold(gray, thresh_val, max_val, thresh_type)

        if image.ndim == 3 and image.shape[2] == 1:
            return out[:, :, np.newaxis]
        if image.ndim == 3 and image.shape[2] == 4:
            return np.dstack((cv2.cvtColor(out, cv2.COLOR_GRAY2BGR), image[:, :, 3]))
        return out
