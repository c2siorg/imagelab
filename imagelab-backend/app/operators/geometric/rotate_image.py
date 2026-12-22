import math

import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.image import check_output_memory


class RotateImage(BaseOperator):
    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("RotateImage: received an invalid or empty image")

        raw_angle = self.params.get("angle", 90)
        raw_scale = self.params.get("scale", 1)
        if isinstance(raw_angle, bool) or isinstance(raw_scale, bool):
            raise ValueError(
                f"RotateImage: angle and scale must be numeric values, got angle={raw_angle!r}, scale={raw_scale!r}"
            )
        try:
            angle = float(raw_angle)
            scale = float(raw_scale)
        except (TypeError, ValueError) as e:
            raise ValueError(f"RotateImage: angle and scale must be numeric values: {e}") from e

        if not math.isfinite(angle) or not math.isfinite(scale):
            raise ValueError(
                f"RotateImage: angle and scale must be finite numeric values, got angle={angle}, scale={scale}"
            )

        if scale <= 0:
            raise ValueError(
                f"RotateImage: scale must be a positive number, got {scale}. "
                "Use a value greater than 0 (e.g. 1.0 for original size, 0.5 to shrink, 2.0 to enlarge)."
            )

        rows, cols = image.shape[:2]
        center = ((cols - 1) / 2.0, (rows - 1) / 2.0)
        M = cv2.getRotationMatrix2D(center, angle, scale)
        cos = abs(M[0, 0])
        sin = abs(M[0, 1])
        new_w = max(1, int(round((rows * sin) + (cols * cos))))
        new_h = max(1, int(round((rows * cos) + (cols * sin))))
        check_output_memory(image, new_w, new_h)
        M[0, 2] += ((new_w - 1) / 2.0) - center[0]
        M[1, 2] += ((new_h - 1) / 2.0) - center[1]
        rotated = cv2.warpAffine(image, M, (new_w, new_h))
        if image.ndim == 3 and image.shape[2] == 1 and rotated.ndim == 2:
            rotated = rotated[:, :, np.newaxis]
        return rotated
