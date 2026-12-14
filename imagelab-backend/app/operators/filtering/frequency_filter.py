import numpy as np

from app.operators.base import BaseOperator

MAX_FFT_PIXELS = 16_000_000


def _safe_float(val: object, default: float) -> float:
    try:
        return float(str(val).strip())
    except (TypeError, ValueError):
        return default


def _safe_int(val: object, default: int) -> int:
    try:
        return int(float(str(val).strip()))
    except (TypeError, ValueError):
        return default


def _build_frequency_mask(
    rows: int,
    cols: int,
    filter_type: str,
    pass_mode: str,
    d0: float,
    order: int,
) -> np.ndarray:
    cy, cx = rows // 2, cols // 2
    y = np.arange(rows, dtype=np.float32)[:, np.newaxis] - cy
    x = np.arange(cols, dtype=np.float32)[np.newaxis, :] - cx
    dist = np.sqrt(x * x + y * y)

    if filter_type == "IDEAL":
        mask = (dist <= d0).astype(np.float32)
    elif filter_type == "BUTTERWORTH":
        safe_d = np.where(dist == 0, 1e-6, dist)
        mask = 1.0 / (1.0 + (safe_d / d0) ** (2 * order))
        mask = np.where(dist == 0, 1.0, mask).astype(np.float32)
    else:  # GAUSSIAN
        mask = np.exp(-(dist * dist) / (2.0 * d0 * d0)).astype(np.float32)

    if pass_mode == "HIGH_PASS":
        mask = 1.0 - mask
    return mask


def _filter_channel(channel: np.ndarray, mask: np.ndarray) -> np.ndarray:
    f = np.fft.fft2(channel.astype(np.float32))
    fshift = np.fft.fftshift(f)
    filtered = fshift * mask
    ishift = np.fft.ifftshift(filtered)
    recon = np.real(np.fft.ifft2(ishift))
    return np.clip(recon, 0, 255).astype(np.uint8)


class FrequencyFilter(BaseOperator):
    """Applies Ideal, Butterworth, or Gaussian Low-Pass / High-Pass filtering in the 2D FFT domain."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("FrequencyFilter received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(f"FrequencyFilter expects 2-D or 3-D (1, 3, 4 channels), got shape {image.shape}.")

        filter_type = str(self.params.get("filter_type", "GAUSSIAN")).upper()
        if filter_type not in ("IDEAL", "BUTTERWORTH", "GAUSSIAN"):
            filter_type = "GAUSSIAN"

        pass_mode = str(self.params.get("pass_mode", "LOW_PASS")).upper()
        if pass_mode not in ("LOW_PASS", "HIGH_PASS"):
            pass_mode = "LOW_PASS"

        d0 = max(1.0, min(500.0, _safe_float(self.params.get("d0", 30.0), 30.0)))
        order = max(1, min(10, _safe_int(self.params.get("order", 2), 2)))

        rows, cols = image.shape[:2]
        if rows * cols > MAX_FFT_PIXELS:
            raise ValueError("Image exceeds maximum supported pixel count for FFT filtering.")
        mask = _build_frequency_mask(rows, cols, filter_type, pass_mode, d0, order)

        if image.ndim == 2:
            return _filter_channel(image, mask)
        if image.shape[2] == 1:
            return _filter_channel(image[:, :, 0], mask)[:, :, np.newaxis]

        out_bgr = np.stack([_filter_channel(image[:, :, c], mask) for c in range(3)], axis=2)
        if image.shape[2] == 4:
            return np.dstack((out_bgr, image[:, :, 3]))
        return out_bgr
