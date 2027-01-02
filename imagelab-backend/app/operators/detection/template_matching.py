import cv2
import numpy as np

from app.operators.base import BaseOperator
from app.utils.color import hex_to_draw_color


def to_gray_float(image: np.ndarray) -> np.ndarray:
    """Return a one-channel float32 copy of the image, the form cv2.matchTemplate compares."""
    image = image.astype(np.float32)
    if image.ndim == 3 and image.shape[2] == 1:
        return image[:, :, 0]
    if image.ndim == 3 and image.shape[2] == 3:
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if image.ndim == 3 and image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
    return image


class TemplateMatching(BaseOperator):
    """Find where the second image (the template) appears in the image, and draw a box there.

    The template slides over the image; at every position OpenCV scores how alike they are
    (TM_CCOEFF_NORMED: 1.0 is a perfect match). The best position is boxed if its score reaches
    the threshold; otherwise the image comes back unchanged. Gray images become BGR for the box.
    """

    uses_second_image = True

    def compute(self, image: np.ndarray) -> np.ndarray:
        # Part 1: read the settings
        template = self.params.get("second_image")
        if not isinstance(template, np.ndarray):
            raise ValueError("Template matching needs a second image (the template), but none was provided.")

        threshold = float(self.params.get("threshold", 0.8))
        thickness = int(self.params.get("thickness", 2))
        if not 0.0 <= threshold <= 1.0:
            raise ValueError(f"threshold must be between 0 and 1, got {threshold}")
        if not 1 <= thickness <= 10:
            raise ValueError(f"thickness must be between 1 and 10, got {thickness}")

        # Part 2: make both gray and check the template fits
        image_gray = to_gray_float(image)
        template_gray = to_gray_float(template)
        template_height, template_width = template_gray.shape
        image_height, image_width = image_gray.shape
        if template_height > image_height or template_width > image_width:
            raise ValueError(
                f"The template ({template_width}x{template_height}) must not be bigger than "
                f"the image ({image_width}x{image_height})."
            )

        # A one-colour template has no pattern, and OpenCV then scores every position as a perfect 1.0
        if template_gray.min() == template_gray.max():
            raise ValueError("The template is a single flat colour, so there is no pattern to look for.")

        # Part 3: match
        scores = cv2.matchTemplate(image_gray, template_gray, cv2.TM_CCOEFF_NORMED)
        _, best_score, _, best_location = cv2.minMaxLoc(scores)
        if best_score < threshold:
            return image.copy()

        # Part 4: draw the box on a copy (a gray image becomes colour first)
        if image.ndim == 2:
            canvas = cv2.merge([image, image, image])
        elif image.shape[2] == 1:
            canvas = cv2.merge([image[:, :, 0]] * 3)
        else:
            canvas = image.copy()

        color = hex_to_draw_color(self.params.get("rgbcolors_input", "#00ff00"), canvas)
        x, y = best_location
        cv2.rectangle(canvas, (x, y), (x + template_width, y + template_height), color, thickness)
        return canvas
