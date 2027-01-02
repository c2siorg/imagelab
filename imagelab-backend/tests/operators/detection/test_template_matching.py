import cv2
import numpy as np
import pytest

from app.operators.detection.template_matching import TemplateMatching

GREEN = (0, 255, 0)


def _scene() -> np.ndarray:
    """A 60x80 photo-like image with random texture, so every part of it looks different."""
    rng = np.random.default_rng(0)
    return rng.integers(0, 256, (60, 80, 3), dtype=np.uint8)


def _template(scene: np.ndarray) -> np.ndarray:
    """The 15x20 piece of the scene that starts at row 20, column 40."""
    return scene[20:35, 40:60].copy()


def test_draws_a_box_around_where_the_template_is():
    scene = _scene()

    result = TemplateMatching({"second_image": _template(scene), "thickness": 1}).compute(scene)

    # The box's corners are at (x=40, y=20) and (x=60, y=35)
    assert tuple(result[20, 40]) == GREEN
    assert tuple(result[35, 60]) == GREEN
    assert tuple(result[20, 50]) == GREEN
    # Pixels inside and outside the box are unchanged
    np.testing.assert_array_equal(result[25:30, 45:55], scene[25:30, 45:55])
    np.testing.assert_array_equal(result[:10], scene[:10])


def test_returns_the_image_unchanged_when_the_best_match_is_below_the_threshold():
    scene = _scene()
    other = np.random.default_rng(1).integers(0, 256, (15, 20, 3), dtype=np.uint8)

    result = TemplateMatching({"second_image": other, "threshold": 0.8}).compute(scene)

    np.testing.assert_array_equal(result, scene)


def test_a_lower_threshold_accepts_a_weaker_match():
    scene = _scene()
    noisy = cv2.add(_template(scene), np.random.default_rng(2).integers(0, 60, (15, 20, 3), dtype=np.uint8))

    strict = TemplateMatching({"second_image": noisy, "threshold": 0.99}).compute(scene)
    relaxed = TemplateMatching({"second_image": noisy, "threshold": 0.5}).compute(scene)

    np.testing.assert_array_equal(strict, scene)
    assert tuple(relaxed[20, 40]) == GREEN


def test_uses_the_chosen_colour_and_thickness():
    scene = _scene()

    result = TemplateMatching({"second_image": _template(scene), "rgbcolors_input": "#ff0000", "thickness": 3}).compute(
        scene
    )

    assert tuple(result[20, 40]) == (0, 0, 255)  # red in OpenCV's BGR order
    assert tuple(result[21, 40]) == (0, 0, 255)  # a thicker line covers the next pixel too


def test_gray_image_becomes_colour_so_the_box_can_be_green():
    scene = _scene()
    gray = cv2.cvtColor(scene, cv2.COLOR_BGR2GRAY)

    for image in [gray, gray[:, :, np.newaxis]]:
        result = TemplateMatching({"second_image": _template(scene)}).compute(image)

        assert result.shape == (60, 80, 3)
        assert tuple(result[20, 40]) == GREEN


def test_transparent_image_keeps_its_alpha_and_the_box_is_opaque():
    scene = cv2.cvtColor(_scene(), cv2.COLOR_BGR2BGRA)
    scene[:, :, 3] = 100

    result = TemplateMatching({"second_image": _template(scene)}).compute(scene)

    assert result.shape == (60, 80, 4)
    assert tuple(result[20, 40]) == (*GREEN, 255)
    assert result[0, 0, 3] == 100


def test_a_colour_template_is_found_in_a_gray_image_and_the_other_way_round():
    scene = _scene()
    gray_scene = cv2.cvtColor(scene, cv2.COLOR_BGR2GRAY)

    colour_in_gray = TemplateMatching({"second_image": _template(scene)}).compute(gray_scene)
    gray_in_colour = TemplateMatching({"second_image": _template(gray_scene)}).compute(scene)

    assert tuple(colour_in_gray[20, 40]) == GREEN
    assert tuple(gray_in_colour[20, 40]) == GREEN


def test_does_not_change_the_input_image():
    scene = _scene()
    before = scene.copy()

    TemplateMatching({"second_image": _template(scene)}).compute(scene)

    np.testing.assert_array_equal(scene, before)


def test_needs_a_second_image():
    with pytest.raises(ValueError, match="needs a second image"):
        TemplateMatching({}).compute(_scene())


def test_template_bigger_than_the_image_is_an_error():
    with pytest.raises(ValueError, match="must not be bigger"):
        TemplateMatching({"second_image": np.zeros((100, 10, 3), np.uint8)}).compute(_scene())


def test_one_colour_template_is_an_error():
    with pytest.raises(ValueError, match="single flat colour"):
        TemplateMatching({"second_image": np.full((10, 10, 3), 7, np.uint8)}).compute(_scene())


@pytest.mark.parametrize(("params", "message"), [({"threshold": 1.5}, "threshold"), ({"thickness": 0}, "thickness")])
def test_settings_out_of_range_are_errors(params, message):
    scene = _scene()
    with pytest.raises(ValueError, match=message):
        TemplateMatching({"second_image": _template(scene), **params}).compute(scene)
