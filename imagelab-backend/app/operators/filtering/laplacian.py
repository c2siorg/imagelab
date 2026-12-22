import cv2
import numpy as np

from app.operators.base import BaseOperator

_VALID_KSIZE: frozenset[int] = frozenset({1, 3, 5, 7})


def _validate_ksize(value: object) -> int:
    if isinstance(value, bool):
        raise ValueError(f"ksize must be one of {sorted(_VALID_KSIZE)}, got bool ({value!r})")
    if isinstance(value, float):
        if not value.is_integer():
            raise ValueError(f"ksize must be one of {sorted(_VALID_KSIZE)}, got non-integer float ({value!r})")
        ksize = int(value)
    else:
        try:
            ksize = int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError) as exc:
            raise ValueError(f"ksize must be one of {sorted(_VALID_KSIZE)}, got {value!r}") from exc
    if ksize not in _VALID_KSIZE:
        raise ValueError(f"ksize must be one of {sorted(_VALID_KSIZE)}, got {ksize}")
    return ksize


class Laplacian(BaseOperator):
    """
    Laplacian edge detection operator.

    Applies the Laplacian second-derivative operator to detect edges.
    Complements Sobel/Canny by using a single kernel for both horizontal
    and vertical edges simultaneously.

    Params:
        ksize (int): Aperture size for the Laplacian kernel. Must be odd.
                     1 = 3x3 kernel (default), 3, 5, 7 also valid.
    """

    def __init__(self, params: dict):
        super().__init__(params)
        self._ksize = _validate_ksize(params.get("ksize", 1))

    def compute(self, image: np.ndarray) -> np.ndarray:
        if image.ndim == 3 and image.shape[2] == 4:
            image = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)

        if image.ndim == 3 and image.shape[2] == 1:
            gray = image[:, :, 0]
        elif image.ndim == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        lap = cv2.Laplacian(gray, cv2.CV_64F, ksize=self._ksize)
        result = np.uint8(np.absolute(lap))
        return result
