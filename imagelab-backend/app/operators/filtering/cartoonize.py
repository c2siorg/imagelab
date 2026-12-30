import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.params import safe_int


def _to_odd(value: int, minimum: int, maximum: int) -> int:
    clamped = max(minimum, min(maximum, value))
    if clamped % 2 == 0:
        clamped = clamped + 1 if clamped < maximum else clamped - 1
    return clamped


class CartoonizeFilter(BaseOperator):
    """Applies a cartoon / cel-shading effect by combining bilateral smoothing with ink edges.

    Preserves 2D, (H, W, 1), BGR, and BGRA (alpha preserved) formats.
    """

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("CartoonizeFilter received an invalid or empty image.")

        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"CartoonizeFilter expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        if image.dtype != np.uint8:
            raise ValueError(f"CartoonizeFilter expects a uint8 image, got dtype={image.dtype}.")

        bilateral_passes = safe_int(self.params.get("bilateralPasses", 2), default=2, min_val=1, max_val=5)
        edge_block_size = _to_odd(safe_int(self.params.get("edgeBlockSize", 9), default=9), 3, 15)
        edge_c = safe_int(self.params.get("edgeC", 5), default=5, min_val=1, max_val=15)
        median_ksize = _to_odd(safe_int(self.params.get("medianKsize", 5), default=5), 3, 9)

        has_alpha = image.ndim == 3 and image.shape[2] == 4
        if image.ndim == 2:
            gray = image
            proc = np.ascontiguousarray(image)
        elif image.ndim == 3 and image.shape[2] == 1:
            gray = image[:, :, 0]
            proc = np.ascontiguousarray(gray)
        elif has_alpha:
            proc = np.ascontiguousarray(image[:, :, :3])
            gray = cv2.cvtColor(proc, cv2.COLOR_BGR2GRAY)
        else:
            proc = np.ascontiguousarray(image)
            gray = cv2.cvtColor(proc, cv2.COLOR_BGR2GRAY)

        smoothed = proc
        for _ in range(bilateral_passes):
            smoothed = cv2.bilateralFilter(smoothed, d=9, sigmaColor=75, sigmaSpace=75)

        gray_blur = cv2.medianBlur(gray, median_ksize)
        edges = cv2.adaptiveThreshold(
            gray_blur,
            255,
            cv2.ADAPTIVE_THRESH_MEAN_C,
            cv2.THRESH_BINARY,
            edge_block_size,
            edge_c,
        )
        cartoon = cv2.bitwise_and(smoothed, smoothed, mask=edges)

        if image.ndim == 3 and image.shape[2] == 1:
            return cartoon[:, :, np.newaxis]
        if has_alpha:
            return np.dstack((cartoon, image[:, :, 3]))
        return cartoon
