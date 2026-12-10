import math

import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.color import hex_to_bgr


def _safe_int(val: object, default: int) -> int:
    try:
        parsed = float(str(val).strip())
        return int(parsed) if math.isfinite(parsed) else default
    except (TypeError, ValueError):
        return default


def _safe_float(val: object, default: float) -> float:
    try:
        out = float(str(val).strip())
        return out if math.isfinite(out) else default
    except (TypeError, ValueError):
        return default


def _safe_bool(val: object, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.strip().lower() in ("true", "1", "yes", "on")
    if isinstance(val, (int, float)):
        return bool(val)
    return default


def normalize_grid_overlay_params(
    params: dict,
) -> tuple[int, int, bool, int, float, tuple[int, int, int]]:
    """Normalize grid overlay parameters identically for runtime and Python export."""
    rows = max(1, min(50, _safe_int(params.get("rows", 3), 3)))
    cols = max(1, min(50, _safe_int(params.get("cols", 3), 3)))
    show_crosshair = _safe_bool(params.get("show_crosshair", False), False)
    thickness = max(1, min(20, _safe_int(params.get("thickness", 1), 1)))
    opacity = max(0.1, min(1.0, _safe_float(params.get("opacity", 0.7), 0.7)))

    try:
        bgr_color = hex_to_bgr(str(params.get("color", "#00ff00")))
    except (TypeError, ValueError):
        bgr_color = (0, 255, 0)

    return rows, cols, show_crosshair, thickness, opacity, bgr_color


class GridOverlay(BaseOperator):
    """Draws an alignment grid (e.g., rule of thirds) and optional center crosshair overlay."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("GridOverlay received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"GridOverlay expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        rows, cols, show_crosshair, thickness, opacity, bgr_color = normalize_grid_overlay_params(self.params)

        has_alpha = image.ndim == 3 and image.shape[2] == 4
        if image.ndim == 2:
            base = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        elif image.shape[2] == 1:
            base = cv2.cvtColor(image[:, :, 0], cv2.COLOR_GRAY2BGR)
        elif has_alpha:
            base = image[:, :, :3].copy()
        else:
            base = image.copy()

        h, w = base.shape[:2]
        overlay = base.copy()

        for r in range(1, rows):
            y = int(round(r * h / rows))
            cv2.line(overlay, (0, y), (w - 1, y), bgr_color, thickness)
        for c in range(1, cols):
            x = int(round(c * w / cols))
            cv2.line(overlay, (x, 0), (x, h - 1), bgr_color, thickness)

        if show_crosshair:
            cx, cy = w // 2, h // 2
            arm = max(8, min(w, h) // 10)
            cv2.line(overlay, (max(0, cx - arm), cy), (min(w - 1, cx + arm), cy), bgr_color, thickness)
            cv2.line(overlay, (cx, max(0, cy - arm)), (cx, min(h - 1, cy + arm)), bgr_color, thickness)

        blended = cv2.addWeighted(overlay, opacity, base, 1.0 - opacity, 0.0)
        if has_alpha:
            return np.dstack((blended, image[:, :, 3]))
        return blended
