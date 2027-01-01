import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.color import hex_to_bgr
from app.utils.params import safe_float, safe_int


class SiftDetection(BaseOperator):
    """Detect and visualize scale-invariant keypoints using SIFT.

    Scale-Invariant Feature Transform (SIFT) constructs a Difference-of-Gaussians
    scale space, localizes extrema with sub-pixel accuracy, assigns dominant
    orientations, and draws keypoint markers on the output image.
    """

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("SiftDetection received an invalid or empty image.")

        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"SiftDetection expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        if image.dtype != np.uint8:
            raise ValueError(f"SiftDetection expects a uint8 image, got dtype={image.dtype}.")

        nfeatures = safe_int(self.params.get("nfeatures", 500), default=500, min_val=0, max_val=5000)
        n_octave_layers = safe_int(self.params.get("nOctaveLayers", 3), default=3, min_val=1, max_val=8)
        contrast_threshold = safe_float(
            self.params.get("contrastThreshold", 0.04),
            default=0.04,
            min_val=0.01,
            max_val=0.2,
        )
        edge_threshold = safe_float(self.params.get("edgeThreshold", 10.0), default=10.0, min_val=1.0, max_val=50.0)
        sigma = safe_float(self.params.get("sigma", 1.6), default=1.6, min_val=0.5, max_val=5.0)

        raw_rich = self.params.get("drawRichKeypoints", True)
        draw_rich = raw_rich.lower() in ("true", "1", "yes") if isinstance(raw_rich, str) else bool(raw_rich)

        raw_color = self.params.get("color") or self.params.get("rgbcolors_input") or "#00ff00"
        bgr_color = hex_to_bgr(raw_color)

        has_alpha = image.ndim == 3 and image.shape[2] == 4
        if image.ndim == 2:
            gray = image
            canvas = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        elif image.ndim == 3 and image.shape[2] == 1:
            gray = image[:, :, 0]
            canvas = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
        elif has_alpha:
            gray = cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
            canvas = np.ascontiguousarray(image[:, :, :3])
        else:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            canvas = image.copy()

        sift = cv2.SIFT_create(
            nfeatures=nfeatures,
            nOctaveLayers=n_octave_layers,
            contrastThreshold=contrast_threshold,
            edgeThreshold=edge_threshold,
            sigma=sigma,
        )
        keypoints = sift.detect(gray, None)

        if keypoints:
            flags = cv2.DRAW_MATCHES_FLAGS_DRAW_RICH_KEYPOINTS if draw_rich else cv2.DRAW_MATCHES_FLAGS_DEFAULT
            drawn = cv2.drawKeypoints(canvas, keypoints, None, color=bgr_color, flags=flags)
        else:
            drawn = canvas

        if has_alpha:
            return np.dstack((drawn, image[:, :, 3]))
        return drawn
