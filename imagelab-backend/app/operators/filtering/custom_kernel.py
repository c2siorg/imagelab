import json
import math
import re

import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.params import safe_bool

_SUPPORTED_SIZES: frozenset[int] = frozenset({3, 5})

_DEFAULT_SHARPEN_3X3: list[list[float]] = [
    [0.0, -1.0, 0.0],
    [-1.0, 5.0, -1.0],
    [0.0, -1.0, 0.0],
]

_PRESET_KERNELS: dict[int, dict[str, list[list[float]]]] = {
    3: {
        "SHARPEN": _DEFAULT_SHARPEN_3X3,
        "EDGE": [
            [-1.0, -1.0, -1.0],
            [-1.0, 8.0, -1.0],
            [-1.0, -1.0, -1.0],
        ],
        "EMBOSS": [
            [-2.0, -1.0, 0.0],
            [-1.0, 1.0, 1.0],
            [0.0, 1.0, 2.0],
        ],
        "BOX": [[1.0 / 9.0] * 3 for _ in range(3)],
    },
    5: {
        "SHARPEN": [
            [0.0, 0.0, -1.0, 0.0, 0.0],
            [0.0, -1.0, -2.0, -1.0, 0.0],
            [-1.0, -2.0, 13.0, -2.0, -1.0],
            [0.0, -1.0, -2.0, -1.0, 0.0],
            [0.0, 0.0, -1.0, 0.0, 0.0],
        ],
        "EDGE": [
            [-1.0, -1.0, -1.0, -1.0, -1.0],
            [-1.0, -1.0, -1.0, -1.0, -1.0],
            [-1.0, -1.0, 24.0, -1.0, -1.0],
            [-1.0, -1.0, -1.0, -1.0, -1.0],
            [-1.0, -1.0, -1.0, -1.0, -1.0],
        ],
        "EMBOSS": [
            [-2.0, -1.0, -1.0, -1.0, 0.0],
            [-1.0, -2.0, -1.0, 0.0, 1.0],
            [-1.0, -1.0, 1.0, 1.0, 1.0],
            [-1.0, 0.0, 1.0, 2.0, 1.0],
            [0.0, 1.0, 1.0, 1.0, 2.0],
        ],
        "BOX": [[1.0 / 25.0] * 5 for _ in range(5)],
    },
}


def _parse_size(raw_size: object) -> int:
    if raw_size is None:
        return 3
    if isinstance(raw_size, bool):
        raise ValueError("Kernel size must be 3 or 5, got boolean.")
    if isinstance(raw_size, int) and raw_size in _SUPPORTED_SIZES:
        return raw_size
    normalized = str(raw_size).strip().lower()
    if normalized in {"3", "3x3"}:
        return 3
    if normalized in {"5", "5x5"}:
        return 5
    raise ValueError(f"Kernel size must be 3 (3x3) or 5 (5x5), got {raw_size!r}.")


def _to_finite_float(value: object) -> float:
    if isinstance(value, bool):
        raise ValueError(f"Kernel entries must be finite numbers, got boolean {value!r}.")
    try:
        parsed = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"Kernel entry is not a valid number: {value!r}.") from exc
    if not math.isfinite(parsed):
        raise ValueError(f"Kernel entries must be finite numbers, got {value!r}.")
    return parsed


def _validate_matrix(rows: list[list[float]]) -> list[list[float]]:
    n_rows = len(rows)
    if n_rows not in _SUPPORTED_SIZES:
        raise ValueError(f"Custom kernel must be 3x3 or 5x5, got {n_rows} rows.")
    for row in rows:
        if len(row) != n_rows:
            raise ValueError(f"Custom kernel must be a square {n_rows}x{n_rows} matrix, got row length {len(row)}.")
    return rows


def _parse_custom_kernel(raw_kernel: object) -> list[list[float]]:
    if raw_kernel is None:
        return _DEFAULT_SHARPEN_3X3

    if isinstance(raw_kernel, np.ndarray):
        raw_kernel = raw_kernel.tolist()

    if isinstance(raw_kernel, (list, tuple)):
        rows: list[list[float]] = []
        for row in raw_kernel:
            if not isinstance(row, (list, tuple)):
                raise ValueError("Custom kernel must be a 2-D matrix of numbers.")
            rows.append([_to_finite_float(cell) for cell in row])
        return _validate_matrix(rows)

    if isinstance(raw_kernel, str):
        text = raw_kernel.strip()
        if not text:
            raise ValueError("Custom kernel string must not be empty.")
        if text.startswith("["):
            try:
                decoded = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ValueError("Custom kernel JSON matrix is invalid.") from exc
            return _parse_custom_kernel(decoded)

        separator = ";" if ";" in text else "\n"
        raw_rows = [r.strip() for r in text.split(separator)]
        if raw_rows and raw_rows[-1] == "":
            raw_rows.pop()
        if not raw_rows or any(r == "" for r in raw_rows):
            raise ValueError("Custom kernel contains empty rows.")

        parsed_rows = [
            [_to_finite_float(token) for token in re.split(r"[\s,]+", row) if token != ""] for row in raw_rows
        ]
        return _validate_matrix(parsed_rows)

    raise ValueError(f"Unsupported custom kernel type: {type(raw_kernel).__name__}.")


def resolve_custom_kernel(params: dict) -> tuple[np.ndarray, str, int, bool]:
    """Validate and resolve the 2-D convolution kernel, preset, size, and normalize flag."""
    preset = str(params.get("preset", "CUSTOM")).strip().upper() or "CUSTOM"
    size = _parse_size(params.get("size"))
    normalize = safe_bool(params.get("normalize", False), False)

    if preset == "CUSTOM":
        matrix = _parse_custom_kernel(params.get("kernel"))
        size = len(matrix)
    elif preset in _PRESET_KERNELS[size]:
        matrix = _PRESET_KERNELS[size][preset]
    else:
        raise ValueError(f"Unsupported kernel preset {preset!r}. Expected one of CUSTOM, SHARPEN, EDGE, EMBOSS, BOX.")

    kernel_f64 = np.array(matrix, dtype=np.float64)
    if normalize:
        kernel_sum = float(np.sum(kernel_f64))
        if abs(kernel_sum) > 1e-12:
            kernel_f64 = kernel_f64 / kernel_sum

    return kernel_f64.astype(np.float32), preset, size, normalize


class CustomKernel(BaseOperator):
    """Applies a custom 3x3 or 5x5 2-D convolution kernel or preset via cv2.filter2D."""

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            raise ValueError("CustomKernel received an invalid or empty image.")
        if not (image.ndim == 2 or (image.ndim == 3 and image.shape[2] in (1, 3, 4))):
            raise ValueError(
                f"CustomKernel expects a 2-D or 3-D image with 1, 3, or 4 channels, got shape {image.shape}."
            )

        kernel, _, _, _ = resolve_custom_kernel(self.params)

        def _apply(src: np.ndarray) -> np.ndarray:
            filtered = cv2.filter2D(src, cv2.CV_32F, kernel)
            return np.clip(filtered, 0, 255).astype(np.uint8)

        if image.ndim == 3 and image.shape[2] == 4:
            bgr = _apply(image[:, :, :3])
            return np.dstack((bgr, image[:, :, 3]))

        if image.ndim == 3 and image.shape[2] == 1:
            return _apply(image[:, :, 0])[:, :, np.newaxis]

        return _apply(image)
