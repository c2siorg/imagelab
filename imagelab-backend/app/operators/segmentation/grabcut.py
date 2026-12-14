import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.color import hex_to_bgr

GRABCUT_SEED = 0


def _safe_int(val: object, default: int) -> int:
    try:
        return int(float(str(val).strip()))
    except (TypeError, ValueError):
        return default


class GrabCutSegmentation(BaseOperator):
    """Extracts foreground objects using iterative GrabCut graph-cut segmentation."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("GrabCutSegmentation received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"GrabCutSegmentation expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        h, w = image.shape[:2]
        if h < 8 or w < 8:
            raise ValueError(f"GrabCutSegmentation requires an image at least 8x8 pixels, got {w}x{h}.")

        margin_pct = max(5, min(45, _safe_int(self.params.get("margin_percent", 10), 10)))
        iterations = max(1, min(10, _safe_int(self.params.get("iterations", 3), 3)))
        output_mode = str(self.params.get("output_mode", "FOREGROUND")).upper()
        if output_mode not in ("FOREGROUND", "MASK", "OVERLAY"):
            output_mode = "FOREGROUND"

        try:
            bgr_color = hex_to_bgr(str(self.params.get("overlay_color", "#00ff00")))
        except (TypeError, ValueError):
            bgr_color = (0, 255, 0)

        if image.ndim == 2:
            bgr = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        elif image.ndim == 3 and image.shape[2] == 1:
            bgr = cv2.cvtColor(image[:, :, 0], cv2.COLOR_GRAY2BGR)
        elif image.ndim == 3 and image.shape[2] == 4:
            bgr = image[:, :, :3].copy()
        else:
            bgr = image

        mx = max(1, int(round(w * margin_pct / 100.0)))
        my = max(1, int(round(h * margin_pct / 100.0)))
        rw = max(2, w - 2 * mx)
        rh = max(2, h - 2 * my)
        if mx + rw >= w:
            rw = w - mx - 1
        if my + rh >= h:
            rh = h - my - 1
        rect = (mx, my, max(1, rw), max(1, rh))

        mask = np.zeros((h, w), np.uint8)
        bgd_model = np.zeros((1, 65), np.float64)
        fgd_model = np.zeros((1, 65), np.float64)
        # grabCut starts its colour models from OpenCV's random number generator, so seed it
        # to give the same result for the same image and settings on every run
        cv2.setRNGSeed(GRABCUT_SEED)
        cv2.grabCut(bgr, mask, rect, bgd_model, fgd_model, iterations, cv2.GC_INIT_WITH_RECT)

        fg_mask = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), np.uint8(255), np.uint8(0))

        if output_mode == "MASK":
            if image.ndim == 2:
                return fg_mask
            if image.ndim == 3 and image.shape[2] == 1:
                return fg_mask[:, :, np.newaxis]
            if image.ndim == 3 and image.shape[2] == 4:
                return np.dstack((cv2.cvtColor(fg_mask, cv2.COLOR_GRAY2BGR), image[:, :, 3]))
            return cv2.cvtColor(fg_mask, cv2.COLOR_GRAY2BGR)

        if output_mode == "OVERLAY":
            tinted = bgr.copy()
            fg_bool = fg_mask > 0
            tint_arr = np.array(bgr_color, dtype=np.float32)
            tinted[fg_bool] = np.clip(tinted[fg_bool].astype(np.float32) * 0.6 + tint_arr * 0.4, 0, 255).astype(
                np.uint8
            )
            if image.ndim == 3 and image.shape[2] == 4:
                return np.dstack((tinted, image[:, :, 3]))
            return tinted

        # FOREGROUND
        fg_bool = fg_mask > 0
        if image.ndim == 2:
            out = np.zeros_like(image)
            out[fg_bool] = image[fg_bool]
            return out
        if image.ndim == 3 and image.shape[2] == 1:
            out = np.zeros_like(image)
            out[fg_bool, 0] = image[fg_bool, 0]
            return out
        if image.ndim == 3 and image.shape[2] == 4:
            out_bgr = np.zeros_like(bgr)
            out_bgr[fg_bool] = bgr[fg_bool]
            return np.dstack((out_bgr, image[:, :, 3]))
        out = np.zeros_like(image)
        out[fg_bool] = image[fg_bool]
        return out
