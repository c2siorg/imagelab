import cv2
import numpy as np

from app.operators.base import BaseOperator

_PRESETS: dict[str, list[list[float]]] = {
    "SHARPEN": [[0.0, -1.0, 0.0], [-1.0, 5.0, -1.0], [0.0, -1.0, 0.0]],
    "EDGE": [[-1.0, -1.0, -1.0], [-1.0, 8.0, -1.0], [-1.0, -1.0, -1.0]],
    "EMBOSS": [[-2.0, -1.0, 0.0], [-1.0, 1.0, 1.0], [0.0, 1.0, 2.0]],
    "BOX": [[1.0 / 9.0] * 3 for _ in range(3)],
}


def parse_kernel_string(raw: object) -> np.ndarray:
    """Parse a semicolon-separated 3x3 or 5x5 kernel string into float32 ndarray."""
    text = str(raw or "").strip()
    if text.endswith(";"):
        text = text[:-1].strip()
    if not text:
        raise ValueError("CustomKernel requires a non-empty kernel matrix.")

    rows_str = [r.strip() for r in text.split(";")]
    if any(not r for r in rows_str):
        raise ValueError("Kernel contains an empty row.")
    if len(rows_str) not in (3, 5):
        raise ValueError(f"Kernel must have 3 or 5 rows, got {len(rows_str)}.")

    matrix: list[list[float]] = []
    for row_s in rows_str:
        if row_s.endswith(","):
            row_s = row_s[:-1].strip()
        cols = [c.strip() for c in row_s.split(",")]
        if any(not c for c in cols):
            raise ValueError("Kernel contains an empty cell.")
        if len(cols) != len(rows_str):
            raise ValueError(f"Kernel must be square ({len(rows_str)}x{len(rows_str)}), got row with {len(cols)} cols.")
        row_vals: list[float] = []
        for c in cols:
            try:
                val = float(c)
            except ValueError as exc:
                raise ValueError(f"Invalid kernel weight: {c!r}") from exc
            row_vals.append(val)
        matrix.append(row_vals)

    arr = np.array(matrix, dtype=np.float32)
    if not np.all(np.isfinite(arr)):
        raise ValueError("Kernel weights must be finite numbers in float32 range.")
    return arr


class CustomKernel(BaseOperator):
    """Applies a custom or preset 3x3 / 5x5 2D convolution kernel via cv2.filter2D."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("CustomKernel received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(f"CustomKernel expects 2-D or 3-D (1, 3, 4 channels), got shape {image.shape}.")

        preset = str(self.params.get("preset", "CUSTOM")).upper()
        if preset in _PRESETS:
            kernel = np.array(_PRESETS[preset], dtype=np.float32)
        else:
            kernel = parse_kernel_string(self.params.get("kernel", "0,-1,0; -1,5,-1; 0,-1,0"))

        normalize_raw = self.params.get("normalize", False)
        normalize = str(normalize_raw).lower() == "true" if isinstance(normalize_raw, str) else bool(normalize_raw)
        if normalize:
            k_sum = float(np.sum(kernel))
            if abs(k_sum) > 1e-6 * float(np.sum(np.abs(kernel))):
                kernel = kernel / k_sum

        if image.ndim == 2:
            return cv2.filter2D(image, -1, kernel)
        if image.shape[2] == 1:
            return cv2.filter2D(image[:, :, 0], -1, kernel)[:, :, np.newaxis]
        if image.shape[2] == 4:
            bgr = cv2.filter2D(image[:, :, :3], -1, kernel)
            return np.dstack((bgr, image[:, :, 3]))
        return cv2.filter2D(image, -1, kernel)
