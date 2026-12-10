import cv2
import numpy as np

from app.exceptions import MemoryLimitExceededException
from app.operators.base import BaseOperator
from app.utils.image import MAX_IMAGE_MEMORY_BYTES

_KIRSCH_KERNELS: dict[str, np.ndarray] = {
    "N": np.array([[5, 5, 5], [-3, 0, -3], [-3, -3, -3]], dtype=np.float32),
    "NW": np.array([[5, 5, -3], [5, 0, -3], [-3, -3, -3]], dtype=np.float32),
    "W": np.array([[5, -3, -3], [5, 0, -3], [5, -3, -3]], dtype=np.float32),
    "SW": np.array([[-3, -3, -3], [5, 0, -3], [5, 5, -3]], dtype=np.float32),
    "S": np.array([[-3, -3, -3], [-3, 0, -3], [5, 5, 5]], dtype=np.float32),
    "SE": np.array([[-3, -3, -3], [-3, 0, 5], [-3, 5, 5]], dtype=np.float32),
    "E": np.array([[-3, -3, 5], [-3, 0, 5], [-3, -3, 5]], dtype=np.float32),
    "NE": np.array([[-3, 5, 5], [-3, 0, 5], [-3, -3, -3]], dtype=np.float32),
}


def _safe_bool(val: object, default: bool = True) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.strip().lower() in ("true", "1", "yes", "on")
    if isinstance(val, (int, float)):
        return bool(val)
    return default


class KirschOperator(BaseOperator):
    """Detects edges using the 8-direction Kirsch compass mask operator."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("KirschOperator received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"KirschOperator expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        direction = str(self.params.get("direction", "ALL_MAX")).upper()
        if direction != "ALL_MAX" and direction not in _KIRSCH_KERNELS:
            direction = "ALL_MAX"
        normalize = _safe_bool(self.params.get("normalize", True), True)

        if image.ndim == 2:
            gray = image
        elif image.shape[2] == 1:
            gray = image[:, :, 0]
        elif image.shape[2] == 4:
            gray = cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
        else:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        h, w = gray.shape[:2]
        working_bytes = h * w * (8 if direction == "ALL_MAX" else 4)
        if working_bytes > MAX_IMAGE_MEMORY_BYTES:
            raise MemoryLimitExceededException(
                f"KirschOperator working memory ({working_bytes} bytes) exceeds limit ({MAX_IMAGE_MEMORY_BYTES} bytes)."
            )

        if direction == "ALL_MAX":
            kernels_iter = iter(_KIRSCH_KERNELS.values())
            mag = cv2.filter2D(gray, cv2.CV_32F, next(kernels_iter))
            for kernel in kernels_iter:
                np.maximum(mag, cv2.filter2D(gray, cv2.CV_32F, kernel), out=mag)
        else:
            mag = cv2.filter2D(gray, cv2.CV_32F, _KIRSCH_KERNELS[direction])
            np.maximum(mag, 0.0, out=mag)

        if normalize:
            max_val = float(mag.max())
            out = (
                np.clip((mag / max_val) * 255.0, 0, 255).astype(np.uint8)
                if max_val > 0
                else np.zeros_like(gray, dtype=np.uint8)
            )
        else:
            out = np.clip(mag, 0, 255).astype(np.uint8)

        if image.ndim == 3 and image.shape[2] == 1:
            return out[:, :, np.newaxis]
        if image.ndim == 3 and image.shape[2] == 4:
            return np.dstack((cv2.cvtColor(out, cv2.COLOR_GRAY2BGR), image[:, :, 3]))
        return out
