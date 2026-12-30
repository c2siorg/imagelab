"""
Input validators for filtering operator parameters.

Each function raises ValueError with a user-friendly message if the provided
value violates the constraint required by the underlying OpenCV call. Callers
are expected to cast raw parameter values to appropriate types before calling
these helpers.

Validators:
  validate_positive_kernel_dim      - used by BilateralFilter (filterSize), BoxFilter (width, height)
  validate_positive_number          - used for positive numeric parameters
  validate_anchor_point             - used by BoxFilter, Erosion, Dilation (point_x, point_y)
  validate_output_depth             - used by BoxFilter (depth)
  validate_max_value                - used by BilateralFilter (filterSize), Erosion, Dilation (kernelSize, iteration)

validate_positive_kernel_dim and validate_anchor_point are shared with the
blurring validators and re-exported from there.
"""

import math

from app.operators.blurring.validation import (  # noqa: F401  (re-exported)
    _require_int,
    validate_anchor_point,
    validate_positive_kernel_dim,
)


def validate_positive_number(value: float, name: str) -> None:
    """Raise ValueError if value is not a finite positive number.

    Used for floating-point parameters like sigmaColor and sigmaSpace in
    BilateralFilter.

    Args:
        value: The value to validate.
        name: The parameter name (for error messages).

    Raises:
        TypeError: If value is not an int or float (or is a bool).
        ValueError: If value is non-finite or not positive (> 0).
    """
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise TypeError(f"'{name}' must be a number, got {type(value).__name__}: {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"'{name}' must be a finite positive number, got {value}.")
    if value <= 0:
        raise ValueError(f"'{name}' must be a positive number, got {value}. Use a value greater than 0.")


def validate_output_depth(value: int, name: str) -> None:
    """Raise ValueError if value is not a supported output depth.

    Only -1 (same depth as the input) and 0 (8-bit) keep the 8-bit image the
    rest of the pipeline expects. Other depths either make cv2.boxFilter fail
    with a raw OpenCV error or return a 16-bit, 32-bit or float image that
    exceeds the memory limit or breaks later steps.

    Used by BoxFilter for depth.

    Args:
        value: The value to validate.
        name: The parameter name (for error messages).

    Raises:
        TypeError: If value is not an int.
        ValueError: If value is not -1 or 0.
    """
    _require_int(value, name)
    if value in (-1, 0):
        return
    raise ValueError(f"'{name}' must be -1 (same as the input) or 0 (8-bit), got {value}.")


def validate_max_value(value: int, max_value: int, name: str) -> None:
    """Raise ValueError if value is above max_value.

    Some parameters have no OpenCV limit but get slower or use more memory as
    they grow. A very large Bilateral filterSize takes seconds to minutes, and
    a very large Erosion or Dilation kernelSize or iteration count makes OpenCV
    build a huge kernel that uses gigabytes of memory or fails to allocate.

    Used by BilateralFilter for filterSize and by Erosion and Dilation for
    kernelSize and iteration.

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
