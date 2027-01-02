import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.image import harmonize_image_channels


def match_second_image(second: np.ndarray, image: np.ndarray) -> np.ndarray:
    """Resize the second image and convert its channels and dtype to match the first image."""
    if second.shape[:2] != image.shape[:2]:
        second = cv2.resize(second, (image.shape[1], image.shape[0]), interpolation=cv2.INTER_AREA)
    channels = 1 if image.ndim == 2 else image.shape[2]
    second = harmonize_image_channels(second, channels)
    if second.ndim == 2 and image.ndim == 3:
        second = second[:, :, np.newaxis]
    elif second.ndim == 3 and image.ndim == 2:
        second = second[:, :, 0]
    return second.astype(image.dtype, copy=False)


class ArithmeticDifference(BaseOperator):
    """Absolute difference between the image and the request's second image.

    Pixels that are the same in both images become black, so changes stand out.
    The second image is resized and converted to the first image's size and channels.
    An alpha channel is kept from the first image instead of being differenced.
    """

    uses_second_image = True

    def compute(self, image: np.ndarray) -> np.ndarray:
        second = self.params.get("second_image")
        if not isinstance(second, np.ndarray):
            raise ValueError("Difference with second image needs a second image, but none was provided.")
        second = match_second_image(second, image)

        if image.ndim == 3 and image.shape[2] == 4:
            result = image.copy()
            result[:, :, :3] = cv2.absdiff(image[:, :, :3], second[:, :, :3])
            return result

        result = cv2.absdiff(np.ascontiguousarray(image), np.ascontiguousarray(second))
        # cv2.absdiff drops a singleton channel axis (H, W, 1) -> (H, W); keep the input's layout
        if image.ndim == 3 and result.ndim == 2:
            result = result[:, :, np.newaxis]
        return result
