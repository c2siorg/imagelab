import numpy as np

from app.operators.restoration.dehaze import Dehaze
from app.operators.restoration.shadow_highlight import ShadowHighlight
from app.operators.restoration.white_balance import WhiteBalance
from app.services.python_exporter import export_pipeline_to_python


def test_restoration_operators_preserve_shapes_and_alpha():
    rng = np.random.default_rng(19)
    bgr = rng.integers(20, 230, size=(24, 24, 3), dtype=np.uint8)
    alpha = np.full((24, 24), 150, dtype=np.uint8)
    bgra = np.dstack([bgr, alpha])
    gray = bgr[:, :, 0]
    gray3d = gray[:, :, np.newaxis]

    for cls, params in (
        (WhiteBalance, {"strength": 0.8}),
        (Dehaze, {"strength": 0.7}),
        (ShadowHighlight, {"shadows": 40, "highlights": 30}),
    ):
        assert cls(params).compute(gray).shape == (24, 24)
        assert cls(params).compute(gray3d).shape == (24, 24, 1)
        assert cls(params).compute(bgr).shape == (24, 24, 3)
        out_bgra = cls(params).compute(bgra)
        assert out_bgra.shape == (24, 24, 4)
        assert np.array_equal(out_bgra[:, :, 3], alpha)


def test_restoration_exporter_includes_numpy():
    code, unsupported = export_pipeline_to_python(
        steps=[
            {"type": "restoration_whitebalance", "params": {"strength": 1.0}},
            {"type": "restoration_dehaze", "params": {"strength": 0.75}},
            {"type": "restoration_shadowhighlight", "params": {"shadows": 40, "highlights": 30}},
        ],
        pipeline_name="Restoration Test",
    )
    assert unsupported == []
    assert "import numpy as np" in code
