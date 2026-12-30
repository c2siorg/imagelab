import math

import cv2
import numpy as np

from app.operators.base import BaseOperator


def _safe_float(val: object, default: float) -> float:
    try:
        out = float(str(val).strip())
        return out if math.isfinite(out) else default
    except (TypeError, ValueError):
        return default


def normalize_polar_warp_params(params: dict) -> tuple[str, str, float, float, float]:
    """Normalize polar warp parameters identically for runtime and Python export."""
    mode = str(params.get("mode", "LINEAR_POLAR")).upper()
    if mode not in ("LINEAR_POLAR", "LOG_POLAR"):
        mode = "LINEAR_POLAR"

    direction = str(params.get("direction", "FORWARD")).upper()
    if direction not in ("FORWARD", "INVERSE"):
        direction = "FORWARD"

    center_x_pct = max(0.0, min(100.0, _safe_float(params.get("center_x_pct", 50.0), 50.0)))
    center_y_pct = max(0.0, min(100.0, _safe_float(params.get("center_y_pct", 50.0), 50.0)))
    max_radius_pct = max(5.0, min(100.0, _safe_float(params.get("max_radius_pct", 50.0), 50.0)))
    return mode, direction, center_x_pct, center_y_pct, max_radius_pct


class PolarWarp(BaseOperator):
    """Maps an image between Cartesian and polar or log-polar coordinate spaces."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("PolarWarp received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(f"PolarWarp expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}.")

        mode, direction, center_x_pct, center_y_pct, max_radius_pct = normalize_polar_warp_params(self.params)
        h, w = image.shape[:2]
        cx = w * center_x_pct / 100.0
        cy = h * center_y_pct / 100.0
        max_radius = max(1.0, min(w, h) * max_radius_pct / 100.0)

        if direction == "FORWARD":
            theta = (np.arange(h, dtype=np.float32) * (2.0 * np.pi / h))[:, np.newaxis]
            if mode == "LOG_POLAR":
                rho = (np.exp(np.arange(w, dtype=np.float32) * (math.log(max_radius + 1.0) / w)) - 1.0)[np.newaxis, :]
            else:
                rho = (np.arange(w, dtype=np.float32) * (max_radius / w))[np.newaxis, :]
            map_x = (cx + rho * np.cos(theta)).astype(np.float32)
            map_y = (cy + rho * np.sin(theta)).astype(np.float32)
            src = image
        else:
            xs = np.arange(w, dtype=np.float32)[np.newaxis, :] - cx
            ys = np.arange(h, dtype=np.float32)[:, np.newaxis] - cy
            r = np.hypot(xs, ys)
            theta = np.mod(np.arctan2(ys, xs), 2.0 * np.pi)
            map_y = np.mod(theta * (h / (2.0 * np.pi)), float(h)).astype(np.float32)
            if mode == "LOG_POLAR":
                map_x = (np.log(r + 1.0) * (w / math.log(max_radius + 1.0))).astype(np.float32)
            else:
                map_x = (r * (w / max_radius)).astype(np.float32)
            # Pad one wrapped row so angles in (h - 1, h) interpolate against row 0 instead of black.
            src = np.concatenate([image, image[:1]], axis=0)

        was_ch1_3d = image.ndim == 3 and image.shape[2] == 1
        out = cv2.remap(src, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        if was_ch1_3d and out.ndim == 2:
            return out[:, :, np.newaxis]
        return out
