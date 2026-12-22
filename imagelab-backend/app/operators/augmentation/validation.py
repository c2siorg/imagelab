"""Input parsing and validation helpers for augmentation operators."""

import math


def parse_finite_float(value: object, default: float) -> float:
    """Convert ``value`` to a finite float, falling back to ``default`` on invalid or non-finite input."""
    if isinstance(value, bool):
        return default
    try:
        parsed = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    return parsed if math.isfinite(parsed) else default


def parse_seed(value: object) -> int | None:
    """Parse an optional RNG seed into a non-negative integer or ``None``.

    Blank/whitespace-only strings and ``None`` mean "no fixed seed" (random).
    Booleans, non-integer floats, non-numeric strings, and negative integers
    raise ``ValueError``.
    """
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    if isinstance(value, bool):
        raise ValueError(f"'seed' must be a non-negative integer, got bool ({value!r}).")
    if isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            raise ValueError(f"'seed' must be a non-negative integer, got {value!r}.")
        seed = int(value)
    else:
        try:
            seed = int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError) as exc:
            raise ValueError(f"'seed' must be a non-negative integer, got {value!r}.") from exc
    if seed < 0:
        raise ValueError(f"'seed' must be a non-negative integer, got {seed}.")
    return seed
