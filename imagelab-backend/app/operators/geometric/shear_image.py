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


class ShearImage(BaseOperator):
    """Applies centered horizontal and/or vertical affine shear transformation."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("ShearImage received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"ShearImage expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        shear_x = max(-1.0, min(1.0, _safe_float(self.params.get("shear_x", 0.2), 0.2)))
        shear_y = max(-1.0, min(1.0, _safe_float(self.params.get("shear_y", 0.0), 0.0)))
        border_key = str(self.params.get("border_mode", "CONSTANT")).upper()
        border_mode = _BORDER_MODES.get(border_key, cv2.BORDER_CONSTANT)

        h, w = image.shape[:2]
        cx = (w - 1) / 2.0
        cy = (h - 1) / 2.0
        # Compose horizontal then vertical 1D shears so det(M) == 1.0 for all (shear_x, shear_y),
        # keeping the transform invertible even at extreme same-sign endpoints (1, 1) and (-1, -1).
        matrix = np.array(
            [
                [1.0, shear_x, -shear_x * cy],
                [shear_y, 1.0 + shear_x * shear_y, -shear_x * shear_y * cy - shear_y * cx],
            ],
            dtype=np.float32,
        )

        warped = cv2.warpAffine(image, matrix, (w, h), flags=cv2.INTER_LINEAR, borderMode=border_mode)
        if image.ndim == 3 and image.shape[2] == 1 and warped.ndim == 2:
            return warped[:, :, np.newaxis]
        return warped
