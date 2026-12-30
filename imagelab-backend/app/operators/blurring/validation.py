"""
Input validators for blurring operator parameters.

Each function raises ValueError with a user-friendly message if the provided
value violates the constraint required by the underlying OpenCV call. Callers
are expected to cast raw parameter values to int before calling these helpers.

Validators:
  validate_positive_kernel_dim      - used by Blur (widthSize, heightSize)
  validate_positive_odd_kernel_size - used by GaussianBlur (widthSize, heightSize)
  validate_median_kernel_size       - used by MedianBlur (kernelSize)
  validate_anchor_point             - used by Blur (pointX, pointY)
  validate_max_value                - used by Blur, GaussianBlur (widthSize, heightSize)
"""

# cv2.medianBlur counts pixels in 16-bit histogram buckets for 8-bit images.
# Above 255 (255 * 255 = 65025) a bucket overflows, and the call either fails
# with an OpenCV assertion or returns wrong pixel values.
MEDIAN_MAX_KERNEL_SIZE = 255

# Blur, Gaussian Blur and Box Filter have no OpenCV limit, but Gaussian Blur gets
# slower and all three use more memory as the kernel grows. 99 matches the
# Erosion and Dilation kernel limit.
BLUR_MAX_KERNEL_SIZE = 99


def _require_int(value: object, name: str) -> None:
    """Raise TypeError if value is not a plain int.

    Python does not enforce type annotations at runtime, so float inputs like
    3.0 or 2.5 would otherwise slip through the odd/positive checks. This
    guard must be called before any arithmetic validation.
    """
    if not isinstance(value, int):
        raise TypeError(f"'{name}' must be an integer, got {type(value).__name__}: {value!r}")


def _validate_odd_kernel(value: int, name: str, min_value: int, examples: str) -> None:
    """Shared logic for odd-kernel validators.

    Raises ValueError when value is below min_value or even. The lower-neighbour
    suggestion for even values is only included when it is itself >= min_value,
    preventing suggestions of invalid values (e.g. when value=2 and min_value=3,
    only 3 is suggested, never 1).
    """
    if value < min_value:
        raise ValueError(
            f"'{name}' must be a positive odd integer >= {min_value}, got {value}. Use a value like {examples}."
        )
    if value % 2 == 0:
        lower = value - 1
        upper = value + 1
        suggestion = f"{lower} or {upper}" if lower >= min_value else str(upper)
        raise ValueError(
            f"'{name}' must be a positive odd integer >= {min_value}, got {value} (even). Did you mean {suggestion}?"
        )


def validate_positive_kernel_dim(value: int, name: str) -> None:
    """Raise ValueError if value is not a positive integer.

    Used by Blur for widthSize and heightSize.
    """
    _require_int(value, name)
    if value <= 0:
        raise ValueError(f"'{name}' must be a positive integer, got {value}. Use a value of 1 or greater.")


def validate_positive_odd_kernel_size(value: int, name: str) -> None:
    """Raise ValueError if value is not a positive odd integer.

    Used by GaussianBlur for widthSize and heightSize. OpenCV requires the
    kernel size to be a positive odd integer.
    """
    _require_int(value, name)
    _validate_odd_kernel(value, name, min_value=1, examples="1, 3, 5, 7")


def validate_median_kernel_size(value: int, name: str) -> None:
    """Raise ValueError if value is not a valid MedianBlur kernel size.

    OpenCV technically accepts ksize=1 (identity operation), but this validator
    rejects it to prevent accidentally passing a no-op blur. Valid values are
    odd integers from 3 to MEDIAN_MAX_KERNEL_SIZE (e.g. 3, 5, 7).

    Used by MedianBlur for kernelSize.
    """
    _require_int(value, name)
    if value > MEDIAN_MAX_KERNEL_SIZE:
        raise ValueError(f"'{name}' must be a positive odd integer <= {MEDIAN_MAX_KERNEL_SIZE}, got {value}.")
    _validate_odd_kernel(value, name, min_value=3, examples="3, 5, 7")


def validate_anchor_point(value: int, kernel_dim: int, name: str) -> None:
    """Raise ValueError if value is not a valid anchor position for the kernel.

    OpenCV requires the anchor to be -1 (kernel centre) or inside the kernel,
    i.e. 0 <= value < kernel_dim. Otherwise cv2.blur fails with a raw
    assertion error.

    Used by Blur for pointX (against widthSize) and pointY (against heightSize).
    """
    _require_int(value, name)
    if value == -1 or 0 <= value < kernel_dim:
        return
    raise ValueError(
        f"'{name}' must be -1 (centre) or between 0 and {kernel_dim - 1} "
        f"for a kernel size of {kernel_dim}, got {value}."
    )


def validate_max_value(value: int, max_value: int, name: str) -> None:
    """Raise ValueError if value is above max_value.

    Some parameters have no OpenCV limit but get slower or use more memory as
    they grow. A very large Gaussian Blur kernel or Bilateral filterSize takes
    seconds to minutes, a very large Blur or Box Filter kernel uses gigabytes of
    memory, and a very large Erosion or Dilation kernelSize or iteration count
    makes OpenCV build a huge kernel that uses gigabytes of memory or fails to
    allocate.

    Used by Blur and GaussianBlur for widthSize and heightSize, by BoxFilter for
    width and height, by BilateralFilter for filterSize and by Erosion and
    Dilation for kernelSize and iteration.

    Args:
        value: The value to validate.
        max_value: The largest allowed value.
        name: The parameter name (for error messages).

    Raises:
        TypeError: If value is not an int.
        ValueError: If value is greater than max_value.
    """
    _require_int(value, name)
    if value > max_value:
        raise ValueError(f"'{name}' must be at most {max_value}, got {value}.")
