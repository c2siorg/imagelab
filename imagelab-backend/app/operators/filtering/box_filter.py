import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.operators.filtering.validation import (
    BLUR_MAX_KERNEL_SIZE,
    validate_anchor_point,
    validate_max_value,
    validate_output_depth,
    validate_positive_kernel_dim,
)


class BoxFilter(BaseOperator):
    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("BoxFilter.compute: received an invalid or empty image")

        width = int(self.params.get("width", 3))
        height = int(self.params.get("height", 3))
        depth = int(self.params.get("depth", -1))  # -1 = preserve source image depth (OpenCV convention)
        point_x = int(self.params.get("point_x", -1))
        point_y = int(self.params.get("point_y", -1))

        validate_positive_kernel_dim(width, "width")
        validate_positive_kernel_dim(height, "height")
        validate_max_value(width, BLUR_MAX_KERNEL_SIZE, "width")
        validate_max_value(height, BLUR_MAX_KERNEL_SIZE, "height")
        validate_anchor_point(point_x, width, "point_x")
        validate_anchor_point(point_y, height, "point_y")
        validate_output_depth(depth, "depth")

        if image.ndim == 3 and image.shape[2] == 4:
            # Filter the BGR channels only; alpha is not image colour and must
            # keep its original values.
            res_bgr = cv2.boxFilter(
                image[:, :, :3],
                depth,
                (width, height),  # OpenCV ksize convention: (width, height)
                anchor=(point_x, point_y),
                normalize=True,
                borderType=cv2.BORDER_DEFAULT,
            )
            return np.dstack([res_bgr, image[:, :, 3]])

        result = cv2.boxFilter(
            image,
            depth,
            (width, height),  # OpenCV ksize convention: (width, height)
            anchor=(point_x, point_y),
            normalize=True,
            borderType=cv2.BORDER_DEFAULT,
        )
        if image.ndim == 3 and image.shape[2] == 1 and result.ndim == 2:
            result = result[:, :, np.newaxis]
        return result
