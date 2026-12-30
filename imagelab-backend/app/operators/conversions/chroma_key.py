import math

import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.color import hex_to_bgr


def _safe_int(val: object, default: int) -> int:
    try:
        parsed = float(str(val).strip())
        return int(parsed) if math.isfinite(parsed) else default
    except (TypeError, ValueError):
        return default


def normalize_chroma_key_params(
    params: dict,
) -> tuple[int, int, int, int, str, tuple[int, int, int]]:
    """Normalize chroma key parameters identically for runtime and Python export."""
    hue_tol = max(1, min(60, _safe_int(params.get("hue_tolerance", 18), 18)))
    min_sat = max(0, min(255, _safe_int(params.get("min_saturation", 40), 40)))
    min_val = max(0, min(255, _safe_int(params.get("min_value", 40), 40)))
    feather = max(0, min(21, _safe_int(params.get("feather", 0), 0)))
    if feather > 0 and feather % 2 == 0:
        feather += 1

    output_mode = str(params.get("output_mode", "BGRA_TRANSPARENT")).upper()
    if output_mode not in ("BGRA_TRANSPARENT", "MASK", "DESPILL_BLACK"):
        output_mode = "BGRA_TRANSPARENT"

    try:
        key_bgr = hex_to_bgr(str(params.get("key_color", "#00ff00")))
    except (TypeError, ValueError):
        key_bgr = (0, 255, 0)

    return hue_tol, min_sat, min_val, feather, output_mode, key_bgr


class ChromaKey(BaseOperator):
    """Applies HSV-based chroma key (green/blue screen) background removal or masking."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("ChromaKey received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(f"ChromaKey expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}.")

        if image.ndim == 2 or (image.ndim == 3 and image.shape[2] == 1):
            return image.copy()

        hue_tol, min_sat, min_val, feather, output_mode, key_bgr = normalize_chroma_key_params(self.params)

        key_hsv = cv2.cvtColor(np.array([[key_bgr]], dtype=np.uint8), cv2.COLOR_BGR2HSV)[0, 0]
        target_h = int(key_hsv[0])
        if int(key_hsv[1]) == 0:
            raise ValueError(
                "ChromaKey requires a chromatic (saturated) key color; "
                "achromatic colors (black, white, gray) have no defined hue."
            )

        has_alpha = image.shape[2] == 4
        bgr = image[:, :, :3].copy()
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)

        h_diff = np.abs(hsv[:, :, 0].astype(np.int16) - target_h)
        hue_dist = np.minimum(h_diff, 180 - h_diff)
        keyed = (hue_dist <= hue_tol) & (hsv[:, :, 1] >= min_sat) & (hsv[:, :, 2] >= min_val)

        fg_alpha = np.where(keyed, np.uint8(0), np.uint8(255))
        if feather >= 3:
            fg_alpha = cv2.GaussianBlur(fg_alpha, (feather, feather), 0)

        if output_mode == "MASK":
            return fg_alpha

        if output_mode == "DESPILL_BLACK":
            alpha_f = (fg_alpha.astype(np.float32) / 255.0)[:, :, np.newaxis]
            out_bgr = np.clip(bgr.astype(np.float32) * alpha_f, 0, 255).astype(np.uint8)
            return np.dstack((out_bgr, image[:, :, 3])) if has_alpha else out_bgr

        # BGRA_TRANSPARENT: zero/premultiply keyed BGR pixels as well so JPEG outputs
        # (which drop alpha) still visibly remove the keyed background.
        alpha_f = (fg_alpha.astype(np.float32) / 255.0)[:, :, np.newaxis]
        out_bgr = np.clip(bgr.astype(np.float32) * alpha_f, 0, 255).astype(np.uint8)
        if has_alpha:
            combined_alpha = np.minimum(image[:, :, 3], fg_alpha)
            return np.dstack((out_bgr, combined_alpha))
        return np.dstack((out_bgr, fg_alpha))
