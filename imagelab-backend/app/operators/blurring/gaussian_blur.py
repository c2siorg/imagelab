import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.operators.blurring.validation import (
    BLUR_MAX_KERNEL_SIZE,
    validate_max_value,
    validate_positive_odd_kernel_size,
)


class GaussianBlur(BaseOperator):
    def compute(self, image: np.ndarray) -> np.ndarray:
        width_size = int(self.params.get("widthSize", 1))
        height_size = int(self.params.get("heightSize", 1))

        # Check the maximum first so an even size above it does not suggest a larger one.
        validate_max_value(width_size, BLUR_MAX_KERNEL_SIZE, "widthSize")
        validate_max_value(height_size, BLUR_MAX_KERNEL_SIZE, "heightSize")
        validate_positive_odd_kernel_size(width_size, "widthSize")
        validate_positive_odd_kernel_size(height_size, "heightSize")

        if image.ndim == 3 and image.shape[2] == 4:
            # Blur the BGR channels only; alpha is not image colour and must
            # keep its original values.
            res_bgr = cv2.GaussianBlur(image[:, :, :3], (width_size, height_size), 0)
            return np.dstack([res_bgr, image[:, :, 3]])

        result = cv2.GaussianBlur(image, (width_size, height_size), 0)
        if image.ndim == 3 and image.shape[2] == 1 and result.ndim == 2:
            result = result[:, :, np.newaxis]
        return result
