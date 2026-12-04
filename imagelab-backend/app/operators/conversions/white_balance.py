import numpy as np

from app.operators.base import BaseOperator


def _safe_float(val: object, default: float) -> float:
    try:
        out = float(val)  # type: ignore[arg-type]
        return out if np.isfinite(out) else default
    except (TypeError, ValueError):
        return default


class WhiteBalance(BaseOperator):
    """Applies automatic (Gray-World / White-Patch) or manual temperature/tint white balance."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("WhiteBalance received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"WhiteBalance expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        if image.ndim == 2 or (image.ndim == 3 and image.shape[2] == 1):
            return image.copy()

        mode = str(self.params.get("mode", "GRAY_WORLD")).upper()
        if mode not in ("GRAY_WORLD", "WHITE_PATCH", "MANUAL"):
            mode = "GRAY_WORLD"

        temperature = max(-100.0, min(100.0, _safe_float(self.params.get("temperature", 0.0), 0.0)))
        tint = max(-100.0, min(100.0, _safe_float(self.params.get("tint", 0.0), 0.0)))

        has_alpha = image.shape[2] == 4
        bgr = image[:, :, :3].astype(np.float32)

        if mode == "GRAY_WORLD":
            means = bgr.mean(axis=(0, 1))
            avg_gray = float(means.mean())
            scales = np.where(means > 1e-5, avg_gray / np.maximum(means, 1e-5), 1.0)
            balanced = bgr * scales
        elif mode == "WHITE_PATCH":
            peaks = np.percentile(bgr, 99.0, axis=(0, 1))
            scales = np.where(peaks > 1e-5, 255.0 / np.maximum(peaks, 1e-5), 1.0)
            balanced = bgr * scales
        else:
            # MANUAL: temperature shifts Red(+) vs Blue(-); tint shifts Magenta(-G) vs Green(+G)
            temp_scale = temperature / 100.0 * 0.5
            tint_scale = tint / 100.0 * 0.5
            scales = np.array(
                [1.0 - temp_scale, 1.0 + tint_scale, 1.0 + temp_scale],
                dtype=np.float32,
            )
            scales = np.clip(scales, 0.2, 2.0)
            balanced = bgr * scales

        out_bgr = np.clip(balanced, 0, 255).astype(np.uint8)
        if has_alpha:
            return np.dstack((out_bgr, image[:, :, 3]))
        return out_bgr
