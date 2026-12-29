import math

import cv2
import numpy as np

from app.operators.augmentation.validation import parse_finite_float
from app.operators.base import BaseOperator


def normalize_color_jitter_params(params: dict) -> tuple[float, float, float, int]:
    """Parse and clamp (hue_shift, saturation_scale, value_scale, seed).

    Keeps seed parsing lenient (non-positive or invalid values become 0 / random)
    to match the block UI's ``0 = random`` contract and avoid crashing on imported params.
    """

    def _int_val(val, default: int) -> int:
        if isinstance(val, bool):
            return default
        try:
            f = float(val)
            return int(f) if math.isfinite(f) else default
        except (TypeError, ValueError):
            return default

    hue_shift = max(0.0, min(90.0, parse_finite_float(params.get("hue_shift", 15.0), 15.0)))
    saturation_scale = max(0.0, min(1.0, parse_finite_float(params.get("saturation_scale", 0.3), 0.3)))
    value_scale = max(0.0, min(1.0, parse_finite_float(params.get("value_scale", 0.3), 0.3)))
    seed = _int_val(params.get("seed", 0), 0)
    return hue_shift, saturation_scale, value_scale, seed


class ColorJitter(BaseOperator):
    """Randomly jitter hue, saturation, and brightness/value in HSV space."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        hue_shift, saturation_scale, value_scale, seed = normalize_color_jitter_params(self.params)
        rng = np.random.default_rng(seed if seed > 0 else None)

        dh = float(rng.uniform(-hue_shift, hue_shift))
        ds = float(rng.uniform(max(0.0, 1.0 - saturation_scale), 1.0 + saturation_scale))
        dv = float(rng.uniform(max(0.0, 1.0 - value_scale), 1.0 + value_scale))

        if image.ndim == 2 or (image.ndim == 3 and image.shape[2] == 1):
            is_3d_gray = image.ndim == 3
            gray = image[:, :, 0] if is_3d_gray else image
            out = np.clip(np.rint(gray.astype(np.float32) * dv), 0, 255).astype(np.uint8)
            return out[:, :, np.newaxis] if is_3d_gray else out

        has_alpha = image.ndim == 3 and image.shape[2] == 4
        bgr = image[:, :, :3] if has_alpha else image

        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[:, :, 0] = (hsv[:, :, 0] + dh) % 180.0
        hsv[:, :, 1] = np.clip(hsv[:, :, 1] * ds, 0.0, 255.0)
        hsv[:, :, 2] = np.clip(hsv[:, :, 2] * dv, 0.0, 255.0)

        out_bgr = cv2.cvtColor(np.rint(hsv).astype(np.uint8), cv2.COLOR_HSV2BGR)
        if has_alpha:
            return np.dstack((out_bgr, image[:, :, 3]))
        return out_bgr
