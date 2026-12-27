"""Shared safe parameter-parsing helpers for operators and code exporters."""

import math

_TRUE_STRINGS: frozenset[str] = frozenset({"true", "1", "yes", "on"})
_FALSE_STRINGS: frozenset[str] = frozenset({"false", "0", "no", "off"})


def _clamp(value: int | float, min_val: int | float | None, max_val: int | float | None):
    if min_val is not None:
        value = max(min_val, value)
    if max_val is not None:
        value = min(max_val, value)
    return value


def safe_float(
    value: object,
    default: float = 0.0,
    min_val: float | None = None,
    max_val: float | None = None,
) -> float:
    """Parse ``value`` as a finite float, falling back to ``default``.

    Booleans, non-numeric inputs, and non-finite floats (``nan``, ``inf``,
    ``-inf``) fall back to ``default``. If ``min_val`` or ``max_val`` is given,
    the resulting value is clamped to those bounds.
    """
    if isinstance(value, bool):
        result = default
    else:
        try:
            parsed = float(value)  # type: ignore[arg-type]
            result = parsed if math.isfinite(parsed) else default
        except (TypeError, ValueError, OverflowError):
            result = default
    return float(_clamp(result, min_val, max_val))


def safe_int(
    value: object,
    default: int = 0,
    min_val: int | None = None,
    max_val: int | None = None,
) -> int:
    """Parse ``value`` as an integer, falling back to ``default``.

    Booleans, non-numeric inputs, and non-finite floats (``nan``, ``inf``,
    ``-inf``) fall back to ``default``. Float strings such as ``"3.0"`` are
    parsed safely via ``float`` when direct ``int`` conversion fails.
    """
    if isinstance(value, bool):
        result = default
    elif isinstance(value, int):
        result = value
    elif isinstance(value, float):
        result = int(value) if math.isfinite(value) else default
    else:
        raw = str(value).strip() if isinstance(value, str) else value
        try:
            result = int(raw)  # type: ignore[arg-type]
        except (TypeError, ValueError, OverflowError):
            try:
                parsed = float(raw)  # type: ignore[arg-type]
                result = int(parsed) if math.isfinite(parsed) else default
            except (TypeError, ValueError, OverflowError):
                result = default
    return int(_clamp(result, min_val, max_val))


def safe_bool(value: object, default: bool = False) -> bool:
    """Parse ``value`` as a boolean, handling Blockly ``"TRUE"``/``"FALSE"`` strings.

    Unrecognized strings, ``None``, and non-finite floats fall back to ``default``.
    """
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return bool(value)
    if isinstance(value, float):
        return bool(value) if math.isfinite(value) else default
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in _TRUE_STRINGS:
            return True
        if normalized in _FALSE_STRINGS:
            return False
        return default
    return default
