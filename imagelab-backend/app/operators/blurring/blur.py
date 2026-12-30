import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.operators.blurring.validation import (
    BLUR_MAX_KERNEL_SIZE,
    validate_anchor_point,
    validate_max_value,
    validate_positive_kernel_dim,
)


class Blur(BaseOperator):
    def compute(self, image: np.ndarray) -> np.ndarray:
        width_size = int(self.params.get("widthSize", 3))
        height_size = int(self.params.get("heightSize", 3))
        point_x = int(self.params.get("pointX", -1))
        point_y = int(self.params.get("pointY", -1))

        validate_positive_kernel_dim(width_size, "widthSize")
        validate_positive_kernel_dim(height_size, "heightSize")
        validate_max_value(width_size, BLUR_MAX_KERNEL_SIZE, "widthSize")
        validate_max_value(height_size, BLUR_MAX_KERNEL_SIZE, "heightSize")
        validate_anchor_point(point_x, width_size, "pointX")
        validate_anchor_point(point_y, height_size, "pointY")

        if image.ndim == 3 and image.shape[2] == 4:
            # Blur the BGR channels only; alpha is not image colour and must
            # keep its original values.
            res_bgr = cv2.blur(
                image[:, :, :3],
                (width_size, height_size),  # OpenCV ksize convention: (width, height)
                anchor=(point_x, point_y),
                borderType=cv2.BORDER_DEFAULT,
            )
            return np.dstack([res_bgr, image[:, :, 3]])

        result = cv2.blur(
            image,
            (width_size, height_size),  # OpenCV ksize convention: (width, height)
            anchor=(point_x, point_y),
            borderType=cv2.BORDER_DEFAULT,
        )
        if image.ndim == 3 and image.shape[2] == 1 and result.ndim == 2:
            result = result[:, :, np.newaxis]
        return result
