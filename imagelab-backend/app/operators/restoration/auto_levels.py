import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.params import safe_float


def _stretch_channel(channel: np.ndarray, clip_percent: float) -> np.ndarray:
    """Linearly stretch a single uint8 channel using symmetric percentile clipping."""
    if clip_percent <= 0.0:
        lo = float(channel.min())
        hi = float(channel.max())
    else:
        lo, hi = np.percentile(channel, [clip_percent, 100.0 - clip_percent])
    if hi <= lo:
        return channel.copy()
    scaled = (channel.astype(np.float32) - float(lo)) * (255.0 / float(hi - lo))
    return np.clip(scaled, 0.0, 255.0).astype(np.uint8)


class AutoLevels(BaseOperator):
    """Automatically stretches image contrast using percentile black/white-point clipping.

    Supports:
      - PER_CHANNEL: stretches each color channel independently (also removes color casts).
      - LUMINANCE: stretches only the Y channel in YCrCb to preserve color balance.

    Preserves 2D, (H, W, 1), BGR, and BGRA (alpha preserved) formats.
    """

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("AutoLevels received an invalid or empty image.")

        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"AutoLevels expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        if image.dtype != np.uint8:
            raise ValueError(f"AutoLevels expects a uint8 image, got dtype={image.dtype}.")

        clip_percent = safe_float(self.params.get("clipPercent", 1.0), default=1.0, min_val=0.0, max_val=10.0)
        mode = str(self.params.get("mode", "PER_CHANNEL")).upper()
        if mode not in ("PER_CHANNEL", "LUMINANCE"):
            mode = "PER_CHANNEL"

        if image.ndim == 2:
            return _stretch_channel(image, clip_percent)

        if image.shape[2] == 1:
            return _stretch_channel(image[:, :, 0], clip_percent)[:, :, np.newaxis]

        has_alpha = image.shape[2] == 4
        bgr = image[:, :, :3]

        if mode == "LUMINANCE":
            ycrcb = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb)
            ycrcb[:, :, 0] = _stretch_channel(ycrcb[:, :, 0], clip_percent)
            out_bgr = cv2.cvtColor(ycrcb, cv2.COLOR_YCrCb2BGR)
        else:
            channels = [_stretch_channel(bgr[:, :, c], clip_percent) for c in range(3)]
            out_bgr = cv2.merge(channels)

        if has_alpha:
            return np.dstack((out_bgr, image[:, :, 3]))
        return out_bgr
