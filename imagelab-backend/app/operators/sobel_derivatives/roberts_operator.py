import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.operators.sobel_derivatives.sobel_derivative import _to_grayscale

_KERNEL_X = np.array([[1, 0], [0, -1]], dtype=np.float64)
_KERNEL_X.flags.writeable = False

_KERNEL_Y = np.array([[0, 1], [-1, 0]], dtype=np.float64)
_KERNEL_Y.flags.writeable = False


class RobertsOperator(BaseOperator):
    """Applies the Roberts Cross operator to detect edges using two 2x2 diagonal gradient kernels.

    Note:
        Colour images are expected in BGR channel order (OpenCV convention).
        Grayscale images must be 2-D arrays of dtype uint8.
    """

    def compute(self, image: np.ndarray) -> np.ndarray:
        """Compute the Roberts Cross gradient magnitude.

        Args:
            image: uint8 ndarray of shape (H, W), (H, W, 1), (H, W, 3), or (H, W, 4)
                   in BGR channel order.

        Returns:
            uint8 ndarray of shape (H, W) containing gradient magnitudes
            clipped to [0, 255].

        Raises:
            ValueError: If ``image.dtype`` is not ``np.uint8``.
        """
        gray = _to_grayscale(image, "RobertsOperator")

        grad_x = cv2.filter2D(gray, cv2.CV_64F, _KERNEL_X)
        grad_y = cv2.filter2D(gray, cv2.CV_64F, _KERNEL_Y)

        magnitude = np.hypot(grad_x, grad_y)
        return np.minimum(magnitude, 255).astype(np.uint8)
