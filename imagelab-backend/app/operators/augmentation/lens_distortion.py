import cv2
import numpy as np

from app.operators.base import BaseOperator

_BORDER_MODES = {
    "CONSTANT": cv2.BORDER_CONSTANT,
    "REPLICATE": cv2.BORDER_REPLICATE,
    "REFLECT_101": cv2.BORDER_REFLECT_101,
}


def _safe_float(val: object, default: float) -> float:
    try:
        out = float(val)  # type: ignore[arg-type]
        return out if np.isfinite(out) else default
    except (TypeError, ValueError):
        return default


class LensDistortion(BaseOperator):
    """Applies radial barrel or pincushion lens distortion using Brown-Conrady remapping."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("LensDistortion received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"LensDistortion expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        k1 = max(-1.0, min(1.0, _safe_float(self.params.get("k1", 0.3), 0.3)))
        k2 = max(-1.0, min(1.0, _safe_float(self.params.get("k2", 0.0), 0.0)))
        zoom = max(0.5, min(2.0, _safe_float(self.params.get("zoom", 1.0), 1.0)))
        border_key = str(self.params.get("border_mode", "CONSTANT")).upper()
        border_mode = _BORDER_MODES.get(border_key, cv2.BORDER_CONSTANT)

        h, w = image.shape[:2]
        cx = (w - 1) / 2.0
        cy = (h - 1) / 2.0
        norm_x = max(cx, 1.0)
        norm_y = max(cy, 1.0)

        xs = (np.arange(w, dtype=np.float32) - cx) / norm_x
        ys = (np.arange(h, dtype=np.float32) - cy) / norm_y
        grid_x, grid_y = np.meshgrid(xs, ys)

        r2 = grid_x * grid_x + grid_y * grid_y
        factor = (1.0 + k1 * r2 + k2 * r2 * r2) / zoom
        map_x = (grid_x * factor) * norm_x + cx
        map_y = (grid_y * factor) * norm_y + cy

        remapped = cv2.remap(image, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=border_mode)
        if image.ndim == 3 and image.shape[2] == 1 and remapped.ndim == 2:
            return remapped[:, :, np.newaxis]
        return remapped
