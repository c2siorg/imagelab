import base64

import cv2
import numpy as np

from app.exceptions import MemoryLimitExceededException

MAX_IMAGE_MEMORY_BYTES = 50 * 1024 * 1024  # 50 MB default threshold


def decode_base64_image(b64: str) -> np.ndarray:
    data = base64.b64decode(b64)
    arr = np.frombuffer(data, dtype=np.uint8)
    # IMREAD_UNCHANGED ignores the EXIF orientation tag. JPEG has no alpha channel,
    # so for JPEG these flags keep the same pixels and also apply the rotation.
    is_jpeg = data[:2] == b"\xff\xd8"
    flags = cv2.IMREAD_ANYCOLOR | cv2.IMREAD_ANYDEPTH if is_jpeg else cv2.IMREAD_UNCHANGED
    image = cv2.imdecode(arr, flags)
    if image is None:
        raise ValueError("Could not decode image data")
    if image.dtype == np.uint16:
        # Operators work on 8-bit images, so scale 16-bit values (0-65535) down to 0-255.
        image = cv2.convertScaleAbs(image, alpha=1 / 257)
    elif image.dtype != np.uint8:
        image = _scale_to_8bit(image)
    return image


def _scale_to_8bit(image: np.ndarray) -> np.ndarray:
    """Scale a float or signed integer image (such as a 32-bit TIFF) to 0-255.

    Floats already in 0-1, the usual range for float images, are multiplied by 255.
    Other values have no fixed range, so they are stretched from the image's own min and max.
    """
    finite = np.isfinite(image)
    if not finite.all():
        # NaN and infinity have no pixel value, so they take the lowest finite value
        valid = image[finite]
        image = np.where(finite, image, valid.min() if valid.size else 0)
    low, high = float(image.min()), float(image.max())
    if image.dtype.kind == "f" and low >= 0 and high <= 1:
        low, high = 0.0, 1.0
    scale = 255 / (high - low) if high > low else 0
    return cv2.convertScaleAbs(image, alpha=scale, beta=-low * scale)


SUPPORTED_FORMATS = {"png", "jpg", "jpeg", "webp", "bmp", "tiff", "tif"}
FORMAT_ALIASES = {"jpg": "jpeg", "tif": "tiff"}


def encode_image_base64(image: np.ndarray, fmt: str = "png") -> str:
    fmt = fmt.lower()
    if fmt not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported image format: {fmt!r}. Supported: {sorted(SUPPORTED_FORMATS)}")
    ext = FORMAT_ALIASES.get(fmt, fmt)
    success, buf = cv2.imencode(f".{ext}", image)
    if not success:
        raise ValueError(f"Could not encode image as {ext}")
    return base64.b64encode(buf).decode("utf-8")


def check_output_memory(image: np.ndarray, width: int, height: int, max_bytes: int = MAX_IMAGE_MEMORY_BYTES) -> None:
    """Reject an output of ``width`` x ``height`` (same channels and dtype as ``image``) before it is allocated."""
    channels = image.shape[2] if image.ndim == 3 else 1
    nbytes = int(width) * int(height) * channels * image.itemsize
    if nbytes > max_bytes:
        raise MemoryLimitExceededException(
            f"Image memory footprint ({nbytes} bytes) exceeds memory limit threshold of {max_bytes} bytes."
        )


def harmonize_image_channels(src: np.ndarray, target_channels: int) -> np.ndarray:
    """Align image channels with target_channels (1, 3, or 4)."""
    src_channels = 1 if src.ndim == 2 else src.shape[2]
    if src_channels == target_channels:
        return src

    if src_channels == 1:
        if target_channels == 3:
            return cv2.cvtColor(src, cv2.COLOR_GRAY2BGR)
        if target_channels == 4:
            return cv2.cvtColor(src, cv2.COLOR_GRAY2BGRA)
    elif src_channels == 3:
        if target_channels == 1:
            return cv2.cvtColor(src, cv2.COLOR_BGR2GRAY)
        if target_channels == 4:
            return cv2.cvtColor(src, cv2.COLOR_BGR2BGRA)
    elif src_channels == 4:
        if target_channels == 1:
            return cv2.cvtColor(src, cv2.COLOR_BGRA2GRAY)
        if target_channels == 3:
            return cv2.cvtColor(src, cv2.COLOR_BGRA2BGR)
    return src
