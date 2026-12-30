import math

import cv2
import numpy as np

from app.operators.base import BaseOperator


def _safe_float(val: object, default: float) -> float:
    try:
        out = float(str(val).strip())
        return out if math.isfinite(out) else default
    except (TypeError, ValueError):
        return default


class Dehaze(BaseOperator):
    """Applies fast Dark-Channel Prior dehazing to recover clarity in hazy images."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("Dehaze received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(f"Dehaze expects 2-D or 3-D (1, 3, 4 channels), got shape {image.shape}.")

        strength = max(0.0, min(1.0, _safe_float(self.params.get("strength", 0.75), 0.75)))
        if strength == 0.0:
            return image.copy()

        if image.ndim == 2:
            bgr = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        elif image.shape[2] == 1:
            bgr = cv2.cvtColor(image[:, :, 0], cv2.COLOR_GRAY2BGR)
        else:
            bgr = image[:, :, :3]

        img_f = bgr.astype(np.float32) / 255.0
        atm = np.percentile(img_f.reshape(-1, 3), 99.0, axis=0)
        atm = np.maximum(atm, 0.1)
        dark = np.min(img_f / atm, axis=2)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 15))
        dark = cv2.erode(dark, kernel)
        transmission = np.clip(1.0 - strength * 0.95 * dark, 0.15, 1.0)[:, :, np.newaxis]
        dehazed = np.clip((img_f - atm) / transmission + atm, 0.0, 1.0)
        out_bgr = (dehazed * 255.0).astype(np.uint8)

        if image.ndim == 2:
            return cv2.cvtColor(out_bgr, cv2.COLOR_BGR2GRAY)
        if image.shape[2] == 1:
            return cv2.cvtColor(out_bgr, cv2.COLOR_BGR2GRAY)[:, :, np.newaxis]
        if image.shape[2] == 4:
            return np.dstack((out_bgr, image[:, :, 3]))
        return out_bgr
