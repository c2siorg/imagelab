import cv2
import numpy as np

from app.operators.base import BaseOperator


class PyramidDown(BaseOperator):
    def compute(self, image: np.ndarray) -> np.ndarray:
        result = cv2.pyrDown(image)
        if image.ndim == 3 and image.shape[2] == 1 and result.ndim == 2:
            result = result[:, :, np.newaxis]
        return result
