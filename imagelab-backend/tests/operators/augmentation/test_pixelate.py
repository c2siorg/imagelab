import numpy as np

from app.operators.augmentation.pixelate import Pixelate
from app.services.python_exporter import export_pipeline_to_python


def test_pixelate_preserves_shapes_and_alpha():
    rng = np.random.default_rng(5)
    bgr = rng.integers(0, 256, size=(24, 24, 3), dtype=np.uint8)
    alpha = np.full((24, 24), 190, dtype=np.uint8)
    bgra = np.dstack([bgr, alpha])
    gray = bgr[:, :, 0]
    gray3d = gray[:, :, np.newaxis]

    assert Pixelate({"block_size": 4}).compute(gray).shape == (24, 24)
    assert Pixelate({"block_size": 4}).compute(gray3d).shape == (24, 24, 1)
    assert Pixelate({"block_size": 4}).compute(bgr).shape == (24, 24, 3)

    out_bgra = Pixelate({"block_size": 4}).compute(bgra)
    assert out_bgra.shape == (24, 24, 4)
    assert np.array_equal(out_bgra[:, :, 3], alpha)


def test_pixelate_exporter_parity():
    code, unsupported = export_pipeline_to_python(
        steps=[{"type": "augmentation_pixelate", "params": {"block_size": 8}}],
        pipeline_name="Pixelate Test",
    )
    assert unsupported == []
    assert "cv2.INTER_NEAREST" in code
