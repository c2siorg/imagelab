import cv2
import numpy as np

from app.operators.base import BaseOperator


class HistogramEqualization(BaseOperator):
    """
    Enhances image contrast using histogram equalization.
    Works for both grayscale and color images.
    No parameters required.
    """

    def compute(self, image: np.ndarray) -> np.ndarray:

        if image is None:
            return image

        # Grayscale image (2D or single-channel 3D)
        if len(image.shape) == 2 or (len(image.shape) == 3 and image.shape[2] == 1):
            gray = image[:, :, 0] if len(image.shape) == 3 else image
            result = cv2.equalizeHist(gray)
            if len(image.shape) == 3:
                result = result[:, :, np.newaxis]
            return result

        # Color image (BGR)
        if len(image.shape) == 3 and image.shape[2] == 3:
            return self._equalize_bgr(image)

        # Color image with transparency (BGRA): equalize the color channels, keep alpha unchanged
        if len(image.shape) == 3 and image.shape[2] == 4:
            return np.dstack([self._equalize_bgr(image[:, :, :3]), image[:, :, 3]])

        return image

    @staticmethod
    def _equalize_bgr(image: np.ndarray) -> np.ndarray:
        # Convert to YCrCb to preserve color fidelity
        ycrcb = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb)

        # Equalize only the luminance channel
        ycrcb[:, :, 0] = cv2.equalizeHist(ycrcb[:, :, 0])

        # Convert back to BGR
        return cv2.cvtColor(ycrcb, cv2.COLOR_YCrCb2BGR)
