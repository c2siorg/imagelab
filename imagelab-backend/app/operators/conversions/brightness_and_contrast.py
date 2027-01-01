import numpy as np

from app.operators.base import BaseOperator
from app.utils.params import safe_float, safe_int


class BrightnessAndContrast(BaseOperator):
    """
    Adjusts the brightness and contrast of an image.

    Params:
        brightnessValue (int): Additive brightness offset [-100, 100]. Clamped if out of range.
        contrastValue (float): Multiplicative contrast scale [0.0, 3.0]. 1.0 = no change.
    """

    def compute(self, image: np.ndarray) -> np.ndarray:
        """
        Apply brightness and contrast adjustment.

        For BGRA images, only the BGR channels are adjusted; the alpha
        channel is kept unchanged.

        Args:
            image: Input uint8 NumPy ndarray (grayscale or multi-channel).

        Returns:
            Adjusted image as a uint8 NumPy ndarray of the same shape.
        """
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("BrightnessAndContrast.compute: received an invalid or empty image")
        brightness = safe_int(self.params.get("brightnessValue", 0), default=0, min_val=-100, max_val=100)
        contrast = safe_float(self.params.get("contrastValue", 1.0), default=1.0, min_val=0.0, max_val=3.0)

        if image.ndim == 3 and image.shape[2] == 4:
            bgr = self._adjust(image[:, :, :3], brightness, contrast)
            return np.dstack([bgr, image[:, :, 3]])

        return self._adjust(image, brightness, contrast)

    @staticmethod
    def _adjust(image: np.ndarray, brightness: int, contrast: float) -> np.ndarray:
        adjusted = contrast * (image.astype(np.float32) - 128.0) + 128.0 + brightness
        return np.clip(adjusted, 0, 255).astype(np.uint8)
