import numpy as np

from app.operators.base import BaseOperator


def _safe_float(val: object, default: float) -> float:
    try:
        return float(str(val).strip())
    except (TypeError, ValueError):
        return default


class WhiteBalance(BaseOperator):
    """Applies Gray-World automatic white balance with configurable strength."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("WhiteBalance received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(f"WhiteBalance expects 2-D or 3-D (1, 3, 4 channels), got shape {image.shape}.")

        strength = max(0.0, min(1.0, _safe_float(self.params.get("strength", 1.0), 1.0)))
        if strength == 0.0 or image.ndim == 2 or image.shape[2] == 1:
            return image.copy()

        bgr = image[:, :, :3].astype(np.float32)
        means = bgr.mean(axis=(0, 1))
        gray_mean = float(means.mean())
        scales = np.where(means > 1e-5, gray_mean / means, 1.0)
        balanced = np.clip(bgr * scales, 0, 255)
        out_bgr = np.clip((1.0 - strength) * bgr + strength * balanced, 0, 255).astype(np.uint8)

        if image.shape[2] == 4:
            return np.dstack((out_bgr, image[:, :, 3]))
        return out_bgr
