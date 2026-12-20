import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.operators.blurring.validation import validate_median_kernel_size


class MedianBlur(BaseOperator):
    def compute(self, image: np.ndarray) -> np.ndarray:
        kernel_size = int(self.params.get("kernelSize", 5))

        validate_median_kernel_size(kernel_size, "kernelSize")

        if image.ndim == 3 and image.shape[2] == 4:
            # Blur the BGR channels only; alpha is not image colour and must
            # keep its original values.
            res_bgr = cv2.medianBlur(image[:, :, :3], kernel_size)
            return np.dstack([res_bgr, image[:, :, 3]])

        result = cv2.medianBlur(image, kernel_size)
        if image.ndim == 3 and image.shape[2] == 1 and result.ndim == 2:
            result = result[:, :, np.newaxis]
        return result
