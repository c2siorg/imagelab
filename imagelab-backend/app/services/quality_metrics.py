import cv2
import numpy as np

MAX_METRICS_PIXELS = 16_000_000


def _to_comparable_array(image: np.ndarray, include_alpha: bool) -> np.ndarray:
    """Normalize 2D, (H, W, 1), BGR, or BGRA images to 3- or 4-channel uint8 arrays."""
    if image.ndim == 2:
        bgr = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    elif image.ndim == 3 and image.shape[2] == 1:
        bgr = cv2.cvtColor(image[:, :, 0], cv2.COLOR_GRAY2BGR)
    elif image.ndim == 3 and image.shape[2] == 3:
        bgr = image
    elif image.ndim == 3 and image.shape[2] == 4:
        if include_alpha:
            return image
        return image[:, :, :3]
    else:
        raise ValueError(f"Unsupported image shape for metrics: {image.shape}")

    if include_alpha:
        alpha = np.full((bgr.shape[0], bgr.shape[1], 1), 255, dtype=np.uint8)
        return np.concatenate([bgr, alpha], axis=2)
    return bgr


def compute_quality_metrics(reference: np.ndarray, target: np.ndarray) -> dict[str, float | None]:
    """Compute MSE, MAE, PSNR (dB), and Gaussian-windowed SSIM between two images."""
    if reference.shape[:2] != target.shape[:2]:
        raise ValueError(
            f"Image dimensions must match for quality metrics: "
            f"reference={reference.shape[:2]} vs target={target.shape[:2]}"
        )

    if reference.shape[0] * reference.shape[1] > MAX_METRICS_PIXELS:
        raise ValueError("Image exceeds maximum supported pixel count for quality metrics.")

    include_alpha = (reference.ndim == 3 and reference.shape[2] == 4) or (target.ndim == 3 and target.shape[2] == 4)
    n_channels = 4 if include_alpha else 3

    ref_arr = _to_comparable_array(reference, include_alpha)
    tgt_arr = _to_comparable_array(target, include_alpha)

    c1 = (0.01 * 255.0) ** 2
    c2 = (0.03 * 255.0) ** 2

    mse_sum = 0.0
    mae_sum = 0.0
    ssim_sum = 0.0

    # Process one channel at a time in float32 to keep working-set memory bounded
    for ch in range(n_channels):
        r_ch = ref_arr[:, :, ch].astype(np.float32)
        t_ch = tgt_arr[:, :, ch].astype(np.float32)

        diff = r_ch - t_ch
        mse_sum += float(np.mean(diff * diff))
        mae_sum += float(np.mean(np.abs(diff)))

        mu1 = cv2.GaussianBlur(r_ch, (11, 11), 1.5)
        mu2 = cv2.GaussianBlur(t_ch, (11, 11), 1.5)
        mu1_sq = mu1 * mu1
        mu2_sq = mu2 * mu2
        mu1_mu2 = mu1 * mu2

        sigma1_sq = cv2.GaussianBlur(r_ch * r_ch, (11, 11), 1.5) - mu1_sq
        sigma2_sq = cv2.GaussianBlur(t_ch * t_ch, (11, 11), 1.5) - mu2_sq
        sigma12 = cv2.GaussianBlur(r_ch * t_ch, (11, 11), 1.5) - mu1_mu2

        numerator = (2.0 * mu1_mu2 + c1) * (2.0 * sigma12 + c2)
        denominator = (mu1_sq + mu2_sq + c1) * (sigma1_sq + sigma2_sq + c2)
        ssim_sum += float(np.mean(numerator / denominator))

    mse = mse_sum / n_channels
    mae = mae_sum / n_channels
    ssim = ssim_sum / n_channels

    if mse == 0.0:
        psnr: float | None = None
    else:
        psnr = float(10.0 * np.log10((255.0 * 255.0) / mse))

    return {
        "mse": round(mse, 4),
        "mae": round(mae, 4),
        "psnr": round(psnr, 4) if psnr is not None else None,
        "ssim": round(ssim, 4),
    }
