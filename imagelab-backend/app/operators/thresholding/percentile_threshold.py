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
        return out if np.isfinite(out) else default
    except (TypeError, ValueError):
        return default


def _safe_int(val: object, default: int) -> int:
    try:
        return int(float(str(val).strip()))
    except (TypeError, ValueError):
        return default


class PercentileThreshold(BaseOperator):
    """Thresholds an image dynamically at the p-th intensity percentile."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("PercentileThreshold received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"PercentileThreshold expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        percentile = max(1.0, min(99.0, _safe_float(self.params.get("percentile", 50.0), 50.0)))
        thresh_key = str(self.params.get("threshold_type", "BINARY")).upper()
        thresh_type = _THRESH_TYPES.get(thresh_key, cv2.THRESH_BINARY)
        max_val = max(1, min(255, _safe_int(self.params.get("max_value", 255), 255)))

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
