import base64
import struct

import cv2
import numpy as np

from app.exceptions import MemoryLimitExceededException

MAX_IMAGE_MEMORY_BYTES = 50 * 1024 * 1024  # 50 MB default threshold
# Temporary arrays need several bytes for each image byte, so they have their own, larger limit
MAX_WORKING_MEMORY_BYTES = 512 * 1024 * 1024


def _exif_orientation(exif: bytes) -> int:
    """Return the orientation tag (1-8) from an EXIF block, or 1 if it has none."""
    if exif[:6] == b"Exif\x00\x00":
        exif = exif[6:]
    order = {b"II": "<", b"MM": ">"}.get(exif[:2])
    if order is None:
        return 1
    try:
        (offset,) = struct.unpack_from(order + "I", exif, 4)
        (count,) = struct.unpack_from(order + "H", exif, offset)
        for i in range(count):
            tag, _, _, value = struct.unpack_from(order + "HHIH", exif, offset + 2 + 12 * i)
            if tag == 0x0112:
                return value if 1 <= value <= 8 else 1
    except struct.error:
        pass
    return 1


def _apply_exif_orientation(image: np.ndarray, orientation: int) -> np.ndarray:
    """Turn a stored image the way a viewer shows it for the given EXIF orientation."""
    if orientation >= 5:
        image = cv2.transpose(image)
    flip_code = {2: 1, 3: -1, 4: 0, 6: 1, 7: -1, 8: 0}.get(orientation)
    return image if flip_code is None else cv2.flip(image, flip_code)


def decode_base64_image(b64: str) -> np.ndarray:
    data = base64.b64decode(b64)
    arr = np.frombuffer(data, dtype=np.uint8)
    # IMREAD_UNCHANGED ignores the EXIF orientation tag. JPEG has no alpha channel,
    # so for JPEG these flags keep the same pixels and also apply the rotation.
    is_jpeg = data[:2] == b"\xff\xd8"
    flags = cv2.IMREAD_ANYCOLOR | cv2.IMREAD_ANYDEPTH if is_jpeg else cv2.IMREAD_UNCHANGED
    if data[:8] == b"\x89PNG\r\n\x1a\n" and hasattr(cv2, "imdecodeWithMetadata"):
        # Browsers also apply the EXIF orientation of a PNG, so read it and rotate here.
        image, types, metadata = cv2.imdecodeWithMetadata(arr, flags=flags)
        for kind, block in zip(list(types), metadata, strict=True):
            if image is not None and kind == cv2.IMAGE_METADATA_EXIF:
                image = _apply_exif_orientation(image, _exif_orientation(block.tobytes()))
    else:
        image = cv2.imdecode(arr, flags)
    if image is None:
        raise ValueError("Could not decode image data")
    if image.dtype == np.uint16:
        # Operators work on 8-bit images, so scale 16-bit values (0-65535) down to 0-255.
        image = cv2.convertScaleAbs(image, alpha=1 / 257)
    elif image.dtype != np.uint8:
        image = _scale_to_8bit(image)
    return image


def _scale_to_8bit(image: np.ndarray, is_alpha: bool = False) -> np.ndarray:
    """Scale a float or signed integer image (such as a 32-bit TIFF) to 0-255.

    Floats already in 0-1, the usual range for float images, are multiplied by 255.
    Other values have no fixed range, so they are stretched from the image's own min and max.
    Alpha is scaled apart from the color channels, and from 0 so that a flat alpha stays opaque.
    """
    if image.ndim == 3 and image.shape[2] == 4:
        return np.dstack([_scale_to_8bit(image[:, :, :3]), _scale_to_8bit(image[:, :, 3], is_alpha=True)])
    finite = np.isfinite(image)
    if not finite.all():
        # NaN and infinity have no pixel value, so they take the lowest finite value
        valid = image[finite]
        image = np.where(finite, image, valid.min() if valid.size else 0)
    if is_alpha:
        image = np.maximum(image, 0)
    low, high = 0.0 if is_alpha else float(image.min()), float(image.max())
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


def check_working_memory(nbytes: int, max_bytes: int | None = None) -> None:
    """Reject an operation whose temporary arrays need ``nbytes`` bytes, before they are allocated."""
    limit = MAX_WORKING_MEMORY_BYTES if max_bytes is None else max_bytes
    if nbytes > limit:
        raise MemoryLimitExceededException(
            f"Working memory ({nbytes} bytes) exceeds memory limit threshold of {limit} bytes."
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
