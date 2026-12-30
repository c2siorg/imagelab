import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.params import safe_int

_BORDER_MODES = {
    "REPLICATE": cv2.BORDER_REPLICATE,
    "REFLECT": cv2.BORDER_REFLECT_101,
    "CONSTANT": cv2.BORDER_CONSTANT,
}


class ChromaticAberration(BaseOperator):
    """Simulates optical lateral chromatic aberration (RGB channel dispersion).

    Shifts the Red channel by (+shiftX, +shiftY) and Blue channel by (-shiftX, -shiftY)
    while keeping Green centered. Preserves 2D, (H, W, 1), BGR, and BGRA (alpha preserved).
    """

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("ChromaticAberration received an invalid or empty image.")

        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"ChromaticAberration expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        if image.dtype != np.uint8:
            raise ValueError(f"ChromaticAberration expects a uint8 image, got dtype={image.dtype}.")

        shift_x = safe_int(self.params.get("shiftX", 5), default=5, min_val=-30, max_val=30)
        shift_y = safe_int(self.params.get("shiftY", 0), default=0, min_val=-30, max_val=30)
        border_key = str(self.params.get("borderMode", "REPLICATE")).upper()
        border_mode = _BORDER_MODES.get(border_key, cv2.BORDER_REPLICATE)

        if image.ndim == 2 or image.shape[2] == 1 or (shift_x == 0 and shift_y == 0):
            return image.copy()

        h, w = image.shape[:2]
        m_blue = np.float32([[1, 0, -shift_x], [0, 1, -shift_y]])
        m_red = np.float32([[1, 0, shift_x], [0, 1, shift_y]])

        b_shifted = cv2.warpAffine(image[:, :, 0], m_blue, (w, h), borderMode=border_mode)
        g_center = image[:, :, 1].copy()
        r_shifted = cv2.warpAffine(image[:, :, 2], m_red, (w, h), borderMode=border_mode)

        out_bgr = cv2.merge([b_shifted, g_center, r_shifted])
        if image.shape[2] == 4:
            return np.dstack((out_bgr, image[:, :, 3]))
        return out_bgr
