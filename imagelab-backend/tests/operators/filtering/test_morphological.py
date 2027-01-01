import numpy as np
import pytest

from app.operators.filtering.morphological import Morphological


def test_morphological_default_kernel_matches_explicit_5() -> None:
    image = np.zeros((30, 30), dtype=np.uint8)
    image[8:22, 8:22] = 255

    out_default = Morphological({"type": "OPEN"}).compute(image)
    out_explicit = Morphological({"type": "OPEN", "kernelSize": 5}).compute(image)

    assert np.array_equal(out_default, out_explicit)


@pytest.mark.parametrize("kernel_size", [0, -1, 2, 8, "abc", 3.5, True, False, None, 4.0])
def test_morphological_rejects_invalid_kernel_sizes(kernel_size: object) -> None:
    with pytest.raises(ValueError, match="kernelSize"):
        Morphological({"type": "OPEN", "kernelSize": kernel_size})


def test_morphological_accepts_positive_odd_kernel_sizes() -> None:
    image = np.zeros((25, 25), dtype=np.uint8)
    image[5:20, 5:20] = 255

    out_3 = Morphological({"type": "CLOSE", "kernelSize": 3}).compute(image)
    out_7 = Morphological({"type": "CLOSE", "kernelSize": 7}).compute(image)

    assert out_3.shape == image.shape
    assert out_7.shape == image.shape
    # A larger kernel closes more aggressively — produces a more dilated result
    assert int(out_7.sum()) >= int(out_3.sum())


def test_morphological_kernel_size_changes_result() -> None:
    image = np.zeros((40, 40), dtype=np.uint8)
    image[2:7, 2:7] = 255
    image[10:30, 10:30] = 255

    out_small = Morphological({"type": "OPEN", "kernelSize": 3}).compute(image)
    out_large = Morphological({"type": "OPEN", "kernelSize": 15}).compute(image)

    assert not np.array_equal(out_small, out_large)
    assert int(out_small.sum()) > int(out_large.sum())


def test_morphological_top_hat_preserves_rgba_alpha() -> None:
    image = np.zeros((20, 20, 4), dtype=np.uint8)
    image[:, :, 3] = 128
    image[6:14, 6:14] = [255, 255, 255, 200]

    out = Morphological({"type": "TOPHAT", "kernelSize": 5}).compute(image)

    assert out.shape == (20, 20, 4)
    assert np.array_equal(out[:, :, 3], image[:, :, 3])


@pytest.mark.parametrize("morph_type", ["OPEN", "CLOSE", "GRADIENT", "TOPHAT", "BLACKHAT"])
def test_morphological_preserves_varying_rgba_alpha(morph_type: str) -> None:
    rng = np.random.default_rng(123)
    image = rng.integers(0, 256, (20, 20, 4), dtype=np.uint8)

    out = Morphological({"type": morph_type, "kernelSize": 3}).compute(image)

    assert out.shape == image.shape
    np.testing.assert_array_equal(out[:, :, 3], image[:, :, 3])


def test_morphological_single_channel_3d_preserves_shape() -> None:
    image = np.full((20, 20, 1), 128, dtype=np.uint8)
    out = Morphological({"type": "TOPHAT", "kernelSize": 5}).compute(image)
    assert out.shape == (20, 20, 1)


def test_morphological_accepts_kernel_size_1() -> None:
    image = np.zeros((20, 20), dtype=np.uint8)
    out = Morphological({"type": "OPEN", "kernelSize": 1}).compute(image)
    assert out.shape == image.shape


def test_morphological_kernel_larger_than_image_does_not_crash() -> None:
    image = np.zeros((20, 20), dtype=np.uint8)
    image[5:15, 5:15] = 255

    out = Morphological({"type": "OPEN", "kernelSize": 21}).compute(image)

    assert out.shape == image.shape


@pytest.mark.parametrize(
    "params",
    [
        {"type": "TOPHAT", "kernelSize": 0, "iteration": 0},
        {"type": "OPEN", "kernelSize": -3, "iteration": -2},
        {"type": "CLOSE", "kernelSize": 4, "iteration": 1},
    ],
)
def test_morphological_exporter_clamps_kernel_and_iteration(params: dict) -> None:
    import cv2

    from app.services.python_exporter.templates import OPERATOR_TEMPLATES

    image = np.zeros((20, 20, 3), dtype=np.uint8)
    image[5:15, 5:15] = 255
    lines, needs_np = OPERATOR_TEMPLATES["filtering_morphological"](params, "img")
    scope = {"cv2": cv2, "img": image.copy()}
    if needs_np:
        scope["np"] = np
    exec("\n".join(lines), scope)
    assert scope["img"].shape == image.shape


@pytest.mark.parametrize("morph_type", ["OPEN", "CLOSE", "GRADIENT", "TOPHAT", "BLACKHAT"])
def test_morphological_iteration_matches_export(morph_type: str) -> None:
    import cv2

    from app.services.python_exporter.templates import OPERATOR_TEMPLATES

    image = np.zeros((64, 64, 3), dtype=np.uint8)
    cv2.rectangle(image, (12, 12), (52, 52), (200, 150, 80), -1)
    cv2.circle(image, (32, 32), 10, (255, 255, 255), -1)
    params = {"type": morph_type, "kernelSize": 5, "iteration": 3}

    actual = Morphological(params).compute(image.copy())
    lines, needs_np = OPERATOR_TEMPLATES["filtering_morphological"](params, "img")
    scope = {"cv2": cv2, "img": image.copy()}
    if needs_np:
        scope["np"] = np
    exec("\n".join(lines), scope)

    np.testing.assert_array_equal(actual, scope["img"])


def test_morphological_iteration_changes_gradient_output() -> None:
    image = np.zeros((64, 64, 3), dtype=np.uint8)
    image[12:52, 12:52] = 200

    out_1 = Morphological({"type": "GRADIENT", "kernelSize": 5, "iteration": 1}).compute(image)
    out_3 = Morphological({"type": "GRADIENT", "kernelSize": 5, "iteration": 3}).compute(image)

    assert not np.array_equal(out_1, out_3)


def test_morphological_rejects_excessive_iteration() -> None:
    with pytest.raises(ValueError, match="iteration"):
        Morphological({"type": "OPEN", "kernelSize": 5, "iteration": 101})


@pytest.mark.parametrize("bad_iteration", [True, False, "abc", 2.5, None])
def test_morphological_rejects_invalid_iteration_types(bad_iteration: object) -> None:
    with pytest.raises(ValueError, match="iteration"):
        Morphological({"type": "OPEN", "kernelSize": 5, "iteration": bad_iteration})
