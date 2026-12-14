import math

import cv2
import numpy as np

from app.exceptions import MemoryLimitExceededException
from app.operators.base import BaseOperator
from app.utils.image import MAX_IMAGE_MEMORY_BYTES


def _safe_int(val: object, default: int) -> int:
    try:
        parsed = float(str(val).strip())
        return int(parsed) if math.isfinite(parsed) else default
    except (TypeError, ValueError):
        return default


def _safe_float(val: object, default: float) -> float:
    try:
        out = float(str(val).strip())
        return out if math.isfinite(out) else default
    except (TypeError, ValueError):
        return default


def _safe_bool(val: object, default: bool = True) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.strip().lower() in ("true", "1", "yes", "on")
    if isinstance(val, (int, float)):
        return bool(val)
    return default


def normalize_dog_params(params: dict) -> tuple[float, float, int, bool, str]:
    """Normalize Difference of Gaussians parameters identically for runtime and Python export."""
    sigma_low = max(0.3, min(15.0, _safe_float(params.get("sigma_low", 1.0), 1.0)))
    sigma_high = max(0.5, min(25.0, _safe_float(params.get("sigma_high", 2.5), 2.5)))
    if sigma_high < sigma_low + 0.1:
        sigma_high = min(25.0, sigma_low + 0.1)

    ksize = max(0, min(31, _safe_int(params.get("ksize", 0), 0)))
    if ksize > 0 and ksize % 2 == 0:
        ksize = min(31, ksize + 1)

    normalize = _safe_bool(params.get("normalize", True), True)
    output_mode = str(params.get("output_mode", "GRAYSCALE")).upper()
    if output_mode not in ("GRAYSCALE", "PRESERVE_CHANNELS"):
        output_mode = "GRAYSCALE"

    return sigma_low, sigma_high, ksize, normalize, output_mode


class DifferenceOfGaussians(BaseOperator):
    """Band-pass and edge enhancement filter using Difference of Gaussians (DoG)."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("DifferenceOfGaussians received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"DifferenceOfGaussians expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        sigma_low, sigma_high, ksize, normalize, output_mode = normalize_dog_params(self.params)

        has_alpha = image.ndim == 3 and image.shape[2] == 4
        ch1_3d = image.ndim == 3 and image.shape[2] == 1

        if output_mode == "GRAYSCALE":
            if image.ndim == 2:
                work = image
            elif ch1_3d:
                work = image[:, :, 0]
            elif has_alpha:
                work = cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
            else:
                work = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            if image.ndim == 2:
                work = image
            elif ch1_3d:
                work = image[:, :, 0]
            elif has_alpha:
                work = image[:, :, :3]
            else:
                work = image

        h, w = work.shape[:2]
        ch = 1 if work.ndim == 2 else work.shape[2]
        working_bytes = h * w * ch * 8
        if working_bytes > MAX_IMAGE_MEMORY_BYTES:
            raise MemoryLimitExceededException(
                f"DifferenceOfGaussians working memory ({working_bytes} bytes) exceeds limit "
                f"({MAX_IMAGE_MEMORY_BYTES} bytes)."
            )

        k_tuple = (ksize, ksize)
        g_low = cv2.GaussianBlur(work, k_tuple, sigmaX=sigma_low, sigmaY=sigma_low).astype(np.float32)
        g_high = cv2.GaussianBlur(work, k_tuple, sigmaX=sigma_high, sigmaY=sigma_high).astype(np.float32)
        diff = np.maximum(g_low - g_high, 0.0)

        if normalize:
            max_val = float(diff.max())
            out = (
                np.clip((diff / max_val) * 255.0, 0, 255).astype(np.uint8)
                if max_val > 0
                else np.zeros_like(work, dtype=np.uint8)
            )
        else:
            out = np.clip(diff, 0, 255).astype(np.uint8)

        if ch1_3d:
            return out[:, :, np.newaxis]
        if has_alpha:
            bgr_out = cv2.cvtColor(out, cv2.COLOR_GRAY2BGR) if out.ndim == 2 else out
            return np.dstack((bgr_out, image[:, :, 3]))
        return out
