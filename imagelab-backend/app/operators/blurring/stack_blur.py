import math

import cv2
import numpy as np

from app.operators.base import BaseOperator


def _safe_int(val: object, default: int) -> int:
    try:
        parsed = float(str(val).strip())
        return int(parsed) if math.isfinite(parsed) else default
    except (TypeError, ValueError, OverflowError):
        return default


def normalize_stack_blur_params(params: dict) -> tuple[int, int]:
    """Normalize odd StackBlur kernel width and height (3..51)."""
    kw = max(3, min(51, _safe_int(params.get("width", 5), 5)))
    kh = max(3, min(51, _safe_int(params.get("height", 5), 5)))
    if kw % 2 == 0:
        kw += 1
    if kh % 2 == 0:
        kh += 1
    return kw, kh


class StackBlur(BaseOperator):
    """Applies fast O(1)-per-pixel StackBlur approximation of Gaussian blur."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("StackBlur received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(f"StackBlur expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}.")

        kw, kh = normalize_stack_blur_params(self.params)

        if image.ndim == 3 and image.shape[2] == 4:
            bgr = cv2.stackBlur(image[:, :, :3], (kw, kh))
            return np.dstack((bgr, image[:, :, 3]))

        if image.ndim == 3 and image.shape[2] == 1:
            blurred = cv2.stackBlur(image[:, :, 0], (kw, kh))
            return blurred[:, :, np.newaxis] if blurred.ndim == 2 else blurred

        return cv2.stackBlur(image, (kw, kh))
