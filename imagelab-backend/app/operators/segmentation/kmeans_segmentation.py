import cv2
import numpy as np

from app.operators.base import BaseOperator


class KMeansSegmentation(BaseOperator):
    def compute(self, image: np.ndarray) -> np.ndarray:
        if len(image.shape) == 3 and image.shape[2] == 4:
            image = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)

        if len(image.shape) == 2 or (len(image.shape) == 3 and image.shape[2] == 1):
            gray = image if len(image.shape) == 2 else image[:, :, 0]
            image = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

        k = int(self.params.get("k", 3))
        k = max(2, min(10, k))

        max_iter = max(1, min(500, int(self.params.get("max_iter", 100))))
        epsilon = max(0.01, min(10.0, float(self.params.get("epsilon", 0.2))))
        attempts = max(1, min(10, int(self.params.get("attempts", 3))))
        seed = max(0, min(99999, int(self.params.get("seed", 0))))

        pixel_values = image.reshape((-1, 3))
        if pixel_values.shape[0] < k:
            raise ValueError(f"Requested {k} clusters, but the image has only {pixel_values.shape[0]} pixels.")
        pixel_values = np.float32(pixel_values)

        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, max_iter, epsilon)
        # Seed OpenCV's random starting centres so the same settings give the same result
        # cv2.setRNGSeed sets OpenCV's global RNG for this thread, so other operators using it are
        # affected too. This is fine because the seed is set again on every K-Means run.
        cv2.setRNGSeed(seed)
        _, labels, centers = cv2.kmeans(pixel_values, k, None, criteria, attempts, cv2.KMEANS_RANDOM_CENTERS)

        centers = np.uint8(centers)
        segmented = centers[labels.flatten()]
        result = segmented.reshape(image.shape)

        return result
