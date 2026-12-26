import cv2
import numpy as np

from app.operators.base import BaseOperator


def _safe_int(val: object, default: int) -> int:
    try:
        return int(float(str(val).strip()))
    except (TypeError, ValueError, OverflowError):
        return default


def normalize_pixelate_block_size(val: object, default: int = 12) -> int:
    return max(2, min(64, _safe_int(val, default)))


class Pixelate(BaseOperator):
    """Applies a mosaic pixelation effect by downscaling and nearest-neighbor upscaling."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("Pixelate received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(f"Pixelate expects 2-D or 3-D (1, 3, 4 channels), got shape {image.shape}.")

        block_size = normalize_pixelate_block_size(self.params.get("block_size", 12), 12)
        h, w = image.shape[:2]
        small_w = max(1, w // block_size)
        small_h = max(1, h // block_size)

        if image.ndim == 2:
            small = cv2.resize(image, (small_w, small_h), interpolation=cv2.INTER_AREA)
            return cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)

        if image.shape[2] == 1:
            small = cv2.resize(image[:, :, 0], (small_w, small_h), interpolation=cv2.INTER_AREA)
            return cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)[:, :, np.newaxis]

        small_bgr = cv2.resize(image[:, :, :3], (small_w, small_h), interpolation=cv2.INTER_AREA)
        out_bgr = cv2.resize(small_bgr, (w, h), interpolation=cv2.INTER_NEAREST)
        if image.shape[2] == 4:
            return np.dstack((out_bgr, image[:, :, 3]))
        return out_bgr
