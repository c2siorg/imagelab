import math

import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.color import hex_to_bgr


def _safe_float(val: object, default: float) -> float:
    try:
        out = float(str(val).strip())
        return out if math.isfinite(out) else default
    except (TypeError, ValueError):
        return default


def normalize_duotone_params(
    params: dict,
) -> tuple[tuple[int, int, int], tuple[int, int, int], float, float]:
    """Normalize duotone parameters identically for runtime and Python export."""
    try:
        shadow_bgr = hex_to_bgr(str(params.get("shadow_color", "#1a1a40")))
    except (TypeError, ValueError):
        shadow_bgr = (64, 26, 26)
    try:
        highlight_bgr = hex_to_bgr(str(params.get("highlight_color", "#ff9933")))
    except (TypeError, ValueError):
        highlight_bgr = (51, 153, 255)

    strength = max(0.0, min(1.0, _safe_float(params.get("strength", 1.0), 1.0)))
    contrast = max(0.5, min(2.0, _safe_float(params.get("contrast", 1.0), 1.0)))
    return shadow_bgr, highlight_bgr, strength, contrast


class DuotoneFilter(BaseOperator):
    """Maps image luminance to a smooth two-color gradient between shadow and highlight colors."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("DuotoneFilter received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"DuotoneFilter expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        shadow_bgr, highlight_bgr, strength, contrast = normalize_duotone_params(self.params)

        has_alpha = image.ndim == 3 and image.shape[2] == 4
        if image.ndim == 2:
            bgr = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        elif image.shape[2] == 1:
            bgr = cv2.cvtColor(image[:, :, 0], cv2.COLOR_GRAY2BGR)
        elif has_alpha:
            bgr = image[:, :, :3]
        else:
            bgr = image

        if strength == 0.0:
            return np.dstack((bgr.copy(), image[:, :, 3])) if has_alpha else bgr.copy()

        lum = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
        t = np.clip((lum - 0.5) * contrast + 0.5, 0.0, 1.0)[:, :, np.newaxis]

        shadow_arr = np.array(shadow_bgr, dtype=np.float32).reshape(1, 1, 3)
        highlight_arr = np.array(highlight_bgr, dtype=np.float32).reshape(1, 1, 3)
        duotone = (1.0 - t) * shadow_arr + t * highlight_arr

        out_bgr = np.clip((1.0 - strength) * bgr.astype(np.float32) + strength * duotone, 0, 255).astype(np.uint8)
        if has_alpha:
            return np.dstack((out_bgr, image[:, :, 3]))
        return out_bgr
