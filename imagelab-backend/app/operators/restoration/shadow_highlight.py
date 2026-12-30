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


class ShadowHighlight(BaseOperator):
    """Recovers dark shadows and bright highlights using monotonic luminance tone mapping."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("ShadowHighlight received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(f"ShadowHighlight expects 2-D or 3-D (1, 3, 4 channels), got shape {image.shape}.")

        shadows = max(0.0, min(100.0, _safe_float(self.params.get("shadows", 40.0), 40.0))) / 100.0
        highlights = max(0.0, min(100.0, _safe_float(self.params.get("highlights", 30.0), 30.0))) / 100.0
        if shadows == 0.0 and highlights == 0.0:
            return image.copy()

        if image.ndim == 2:
            bgr = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        elif image.shape[2] == 1:
            bgr = cv2.cvtColor(image[:, :, 0], cv2.COLOR_GRAY2BGR)
        else:
            bgr = image[:, :, :3]

        img_f = bgr.astype(np.float32) / 255.0
        lum = 0.114 * img_f[:, :, 0] + 0.587 * img_f[:, :, 1] + 0.299 * img_f[:, :, 2]
        shadow_mask = np.clip(1.0 - lum * 2.0, 0.0, 1.0)
        highlight_mask = np.clip((lum - 0.5) * 2.0, 0.0, 1.0)

        gain = 1.0 + shadows * shadow_mask - highlights * 0.25 * highlight_mask
        out_bgr = np.clip(img_f * gain[:, :, np.newaxis] * 255.0, 0, 255).astype(np.uint8)

        if image.ndim == 2:
            return cv2.cvtColor(out_bgr, cv2.COLOR_BGR2GRAY)
        if image.shape[2] == 1:
            return cv2.cvtColor(out_bgr, cv2.COLOR_BGR2GRAY)[:, :, np.newaxis]
        if image.shape[2] == 4:
            return np.dstack((out_bgr, image[:, :, 3]))
        return out_bgr
