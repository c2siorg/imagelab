import cv2
import numpy as np

from app.operators.base import BaseOperator

_DIRECTION_KERNELS: dict[str, np.ndarray] = {
    "NW": np.array([[-2, -1, 0], [-1, 1, 1], [0, 1, 2]], dtype=np.float32),
    "N": np.array([[-1, -2, -1], [0, 1, 0], [1, 2, 1]], dtype=np.float32),
    "NE": np.array([[0, -1, -2], [1, 1, -1], [2, 1, 0]], dtype=np.float32),
    "E": np.array([[1, 0, -1], [2, 1, -2], [1, 0, -1]], dtype=np.float32),
    "SE": np.array([[2, 1, 0], [1, 1, -1], [0, -1, -2]], dtype=np.float32),
    "S": np.array([[1, 2, 1], [0, 1, 0], [-1, -2, -1]], dtype=np.float32),
    "SW": np.array([[0, 1, 2], [-1, 1, 1], [-2, -1, 0]], dtype=np.float32),
    "W": np.array([[-1, 0, 1], [-2, 1, 2], [-1, 0, 1]], dtype=np.float32),
}


def _safe_float(val: object, default: float) -> float:
    try:
        out = float(val)  # type: ignore[arg-type]
        return out if np.isfinite(out) else default
    except (TypeError, ValueError):
        return default


def _safe_int(val: object, default: int) -> int:
    try:
        return int(float(str(val).strip()))
    except (TypeError, ValueError):
        return default


def _safe_bool(val: object, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.strip().lower() in ("true", "1", "yes", "on")
    if isinstance(val, (int, float)):
        return bool(val)
    return default


class EmbossFilter(BaseOperator):
    """Applies a directional 3x3 emboss relief filter with configurable strength and bias."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("EmbossFilter received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"EmbossFilter expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        direction = str(self.params.get("direction", "SE")).upper()
        base_kernel = _DIRECTION_KERNELS.get(direction, _DIRECTION_KERNELS["SE"])

        strength = max(0.1, min(5.0, _safe_float(self.params.get("strength", 1.0), 1.0)))
        bias = max(0, min(255, _safe_int(self.params.get("bias", 128), 128)))
        grayscale = _safe_bool(self.params.get("grayscale", False), False)

        # Scale directional difference around the center identity element
        kernel = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 0]], dtype=np.float32) + strength * (
            base_kernel - np.array([[0, 0, 0], [0, 1, 0], [0, 0, 0]], dtype=np.float32)
        )

        def _apply(src: np.ndarray) -> np.ndarray:
            filtered = cv2.filter2D(src, cv2.CV_32F, kernel) + float(bias)
            return np.clip(filtered, 0, 255).astype(np.uint8)

        if image.ndim == 2:
            return _apply(image)
        if image.ndim == 3 and image.shape[2] == 1:
            return _apply(image[:, :, 0])[:, :, np.newaxis]

        if grayscale:
            gray = (
                cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
                if image.shape[2] == 4
                else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            )
            embossed_gray = _apply(gray)
            if image.shape[2] == 4:
                bgr = cv2.cvtColor(embossed_gray, cv2.COLOR_GRAY2BGR)
                return np.dstack((bgr, image[:, :, 3]))
            return embossed_gray

        if image.shape[2] == 4:
            bgr = _apply(image[:, :, :3])
            return np.dstack((bgr, image[:, :, 3]))

        return _apply(image)
