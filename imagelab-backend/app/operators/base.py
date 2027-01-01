from abc import ABC, abstractmethod
from typing import ClassVar

import numpy as np


class BaseOperator(ABC):
    # An operator that also needs the request's second image receives it in params["second_image"]
    uses_second_image: ClassVar[bool] = False

    def __init__(self, params: dict):
        self.params = params

    @abstractmethod
    def compute(self, image: np.ndarray) -> np.ndarray: ...
