"""Tests for Python Pipeline Exporter service and API endpoint."""

import ast
import os
import subprocess
import sys
import tempfile

import cv2
import numpy as np
import pytest

from app.models.graph import GraphEdge, GraphNode, PipelineGraph
from app.models.pipeline import PipelineStep
from app.operators.registry import OPERATOR_REGISTRY, get_operator
from app.services.pipeline_executor import execute_pipeline_array
from app.services.python_exporter import (
    export_graph_to_python,
    export_pipeline_to_python,
    get_unsupported_operators,
)

EXPORT_ENDPOINT = "/api/v1/pipeline/export-python"


def test_all_registered_operators_emit_valid_python_syntax():
    """Verify that every single operator in OPERATOR_REGISTRY generates valid Python AST."""
    for op_name in OPERATOR_REGISTRY:
        step = PipelineStep(type=op_name, params={})
        code, unsupported = export_pipeline_to_python([step], f"Test {op_name}")
        assert unsupported == [], f"Operator {op_name} reported as unsupported"
        try:
            tree = ast.parse(code)
            assert isinstance(tree, ast.Module)
        except SyntaxError as e:
            raise AssertionError(f"Operator {op_name} produced invalid Python code:\n{code}") from e


def test_unsupported_operator_reported_and_commented():
    """Verify unsupported operator is recorded and gracefully commented out."""
    step = PipelineStep(type="non_existent_future_operator", params={"val": 42})
    unsupported_list = get_unsupported_operators([step])
    assert unsupported_list == ["non_existent_future_operator"]

    code, unsupported = export_pipeline_to_python([step], "Unknown Operator Pipeline")
    assert unsupported == ["non_existent_future_operator"]
    assert "Unsupported operator 'non_existent_future_operator'" in code

    # The rest of the script is still syntactically valid
    ast.parse(code)


def test_macro_blend_code_generation():
    """Verify macro_blend generates branch logic, dimension checks, and cv2.addWeighted."""
    step = PipelineStep(
        type="macro_blend",
        params={"alpha": 0.6, "beta": 0.4, "gamma": 1.0},
        branches={
            "left": [PipelineStep(type="blurring_applygaussianblur", params={"widthSize": 5, "heightSize": 5})],
            "right": [PipelineStep(type="imageconvertions_grayimage", params={})],
        },
    )
    code, unsupported = export_pipeline_to_python([step], "Blend Pipeline")
    assert unsupported == []
    assert "cv2.addWeighted" in code
    assert "cv2.resize" in code
    assert "0.6" in code
    assert "0.4" in code
    ast.parse(code)


@pytest.mark.parametrize("gray_branch", ["left", "right"])
@pytest.mark.parametrize("channels", [3, 4])
def test_exported_blend_of_gray_and_colour_branches_matches_app(gray_branch, channels):
    """A grayscale branch is promoted to the colour branch's channels in either order, same as the app."""
    image = _bgra_image()[:, :, :channels].copy()
    gray = [PipelineStep(type="imageconversions_grayimage", params={})]
    branches = {"left": [], "right": []}
    branches[gray_branch] = gray
    steps = [PipelineStep(type="macro_blend", params={"alpha": 0.5}, branches=branches)]

    expected = execute_pipeline_array(image.copy(), steps)
    code, unsupported = export_pipeline_to_python(steps)
    assert unsupported == []
    result = _run_exported_pipeline(code, image.copy())

    assert expected.shape == image.shape
    np.testing.assert_array_equal(result, expected)


def test_macro_if_else_code_generation():
    """Verify macro_if_else generates conditional branching."""
    step = PipelineStep(
        type="macro_if_else",
        params={"metric": "mean_brightness", "comparator": ">", "threshold": 128},
        branches={
            "then": [PipelineStep(type="imageconvertions_invertimage", params={})],
            "else": [PipelineStep(type="blurring_applymedianblur", params={"kernelSize": 5})],
        },
    )
    code, unsupported = export_pipeline_to_python([step], "If Else Pipeline")
    assert unsupported == []
    assert "if float(cv2.mean(_gray)[0]) > 128.0:" in code
    assert "cv2.bitwise_not(image)" in code
    assert "cv2.medianBlur" in code
    ast.parse(code)


def test_numpy_import_deduplication():
    """Only import numpy if operators require numpy features."""
    # Pipeline without numpy requirements. (Blur operators preserve BGRA alpha
    # via numpy, so use pure OpenCV colour-conversion steps here.)
    pure_cv_steps = [
        PipelineStep(type="imageconversions_bgrtohsv", params={}),
        PipelineStep(type="imageconversions_grayimage", params={}),
    ]
    code_pure, _ = export_pipeline_to_python(pure_cv_steps)
    assert "import cv2" in code_pure
    assert "import numpy as np" not in code_pure

    # Pipeline with numpy requirement (sharpen filter)
    sharpen_steps = [
        PipelineStep(type="filtering_sharpen", params={"strength": 2.0}),
    ]
    code_np, _ = export_pipeline_to_python(sharpen_steps)
    assert "import cv2" in code_np
    assert "import numpy as np" in code_np


def test_export_graph_to_python():
    """Verify PipelineGraph can be compiled and exported directly."""
    graph = PipelineGraph(
        nodes=[
            GraphNode(id="n1", type="blurring_applyblur", params={"widthSize": 3, "heightSize": 3}),
            GraphNode(id="n2", type="imageconvertions_grayimage", params={}),
        ],
        edges=[
            GraphEdge(from_node="n1", to_node="n2"),
        ],
    )
    code, unsupported = export_graph_to_python(graph, pipeline_name="Graph Export Pipeline")
    assert unsupported == []
    assert "cv2.blur" in code
    assert "Convert to Grayscale" in code
    ast.parse(code)


def test_end_to_end_script_execution():
    """Execute the exported Python script in a subprocess and verify output image generation."""
    steps = [
        PipelineStep(
            type="macro_blend",
            params={"alpha": 0.5, "beta": 0.5},
            branches={
                "left": [PipelineStep(type="blurring_applygaussianblur", params={"widthSize": 5, "heightSize": 5})],
                "right": [PipelineStep(type="imageconvertions_grayimage", params={})],
            },
        ),
        PipelineStep(
            type="macro_if_else",
            params={"metric": "mean_brightness", "comparator": ">", "threshold": 50},
            branches={
                "then": [PipelineStep(type="imageconvertions_invertimage", params={})],
                "else": [PipelineStep(type="filtering_sharpen", params={"strength": 1.0})],
            },
        ),
    ]

    code, _ = export_pipeline_to_python(steps, "Execution Test Pipeline")

    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = os.path.join(tmpdir, "run_script.py")
        input_path = os.path.join(tmpdir, "test_input.png")
        output_path = os.path.join(tmpdir, "test_output.png")

        # Create synthetic 80x80 BGR image
        test_img = np.full((80, 80, 3), 150, dtype=np.uint8)
        cv2.imwrite(input_path, test_img)

        with open(script_path, "w", encoding="utf-8") as f:
            f.write(code)

        result = subprocess.run(
            [sys.executable, script_path, "--input", input_path, "--output", output_path],
            capture_output=True,
            text=True,
        )

        assert result.returncode == 0, f"Script failed: {result.stderr}"
        assert os.path.exists(output_path), "Output image was not generated"

        saved_img = cv2.imread(output_path)
        assert saved_img is not None
        assert saved_img.shape[:2] == (80, 80)


def test_exported_sepia_matches_the_operator():
    """The exported script must give the same image as the app for Sepia, with and without alpha."""
    bgr = np.zeros((16, 16, 3), dtype=np.uint8)
    bgr[:, :, 0] = np.arange(0, 256, 16, dtype=np.uint8)
    bgr[:, :, 1] = 100
    bgr[:, :, 2] = 30
    bgra = np.dstack([bgr, np.full((16, 16), 128, dtype=np.uint8)])

    for params in ({"intensity": 1.0}, {"intensity": 0.5}):
        code, _ = export_pipeline_to_python([PipelineStep(type="augmentation_sepiafilter", params=params)], "Sepia")
        for test_img in (bgr, bgra):
            with tempfile.TemporaryDirectory() as tmpdir:
                script_path = os.path.join(tmpdir, "run_script.py")
                input_path = os.path.join(tmpdir, "input.png")
                output_path = os.path.join(tmpdir, "output.png")
                cv2.imwrite(input_path, test_img)
                with open(script_path, "w", encoding="utf-8") as f:
                    f.write(code)

                result = subprocess.run(
                    [sys.executable, script_path, "--input", input_path, "--output", output_path],
                    capture_output=True,
                    text=True,
                )
                assert result.returncode == 0, f"Script failed: {result.stderr}"

                expected = OPERATOR_REGISTRY["augmentation_sepiafilter"](params).compute(test_img)
                np.testing.assert_array_equal(cv2.imread(output_path, cv2.IMREAD_UNCHANGED), expected)


def test_exported_vignette_matches_the_operator():
    """The exported script must give the exact same result as VignetteFilter for BGR, BGRA, and grayscale."""
    bgr = np.full((32, 32, 3), 200, dtype=np.uint8)
    bgra = np.dstack([bgr, np.full((32, 32), 150, dtype=np.uint8)])
    gray = np.full((32, 32), 220, dtype=np.uint8)

    for params in ({"radius": 0.8, "intensity": 0.6}, {"radius": 1.2, "intensity": 0.3}, {"intensity": 0.0}):
        code, _ = export_pipeline_to_python([PipelineStep(type="augmentation_vignette", params=params)], "Vignette")
        for test_img in (bgr, bgra, gray):
            with tempfile.TemporaryDirectory() as tmpdir:
                script_path = os.path.join(tmpdir, "run_script.py")
                input_path = os.path.join(tmpdir, "input.png")
                output_path = os.path.join(tmpdir, "output.png")
                cv2.imwrite(input_path, test_img)
                with open(script_path, "w", encoding="utf-8") as f:
                    f.write(code)

                result = subprocess.run(
                    [sys.executable, script_path, "--input", input_path, "--output", output_path],
                    capture_output=True,
                    text=True,
                )
                assert result.returncode == 0, f"Script failed: {result.stderr}"

                expected = OPERATOR_REGISTRY["augmentation_vignette"](params).compute(test_img)
                np.testing.assert_array_equal(cv2.imread(output_path, cv2.IMREAD_UNCHANGED), expected)


def test_api_export_python_pipeline_request(client):
    """Test POST /api/v1/pipeline/export-python with pipeline steps."""
    payload = {
        "pipeline_name": "My Custom Pipeline",
        "input_filename": "source.png",
        "output_filename": "dest.png",
        "pipeline": [
            {"type": "blurring_applygaussianblur", "params": {"widthSize": 5, "heightSize": 5}},
            {"type": "imageconvertions_grayimage", "params": {}},
        ],
    }
    res = client.post(EXPORT_ENDPOINT, json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["filename"] == "my_custom_pipeline.py"
    assert data["unsupported_operators"] == []
    assert "cv2.GaussianBlur" in data["code"]
    ast.parse(data["code"])


def test_api_export_python_graph_request(client):
    """Test POST /api/v1/pipeline/export-python with graph."""
    payload = {
        "pipeline_name": "Graph Workflow",
        "graph": {
            "nodes": [
                {"id": "node-1", "type": "blurring_applyblur", "params": {"widthSize": 3, "heightSize": 3}},
                {"id": "node-2", "type": "imageconvertions_grayimage", "params": {}},
            ],
            "edges": [{"from_node": "node-1", "to_node": "node-2"}],
        },
    }
    res = client.post(EXPORT_ENDPOINT, json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["filename"] == "graph_workflow.py"
    assert "cv2.blur" in data["code"]


def test_api_export_python_missing_payload(client):
    """Test POST /api/v1/pipeline/export-python with neither pipeline nor graph fails validation."""
    payload = {"pipeline_name": "Empty"}
    res = client.post(EXPORT_ENDPOINT, json=payload)
    assert res.status_code == 422


def test_special_characters_and_quotes_in_pipeline_name(client):
    """Verify quotes, parentheses, and existing .py suffix in pipeline name are handled cleanly."""
    payload = {
        "pipeline_name": 'My "Super" Filter (v2.1).py',
        "pipeline": [{"type": "blurring_applyblur", "params": {"widthSize": 3, "heightSize": 3}}],
    }
    res = client.post(EXPORT_ENDPOINT, json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["filename"] == "my_super_filter_v2_1.py"
    # Verify no syntax error is caused by quotes inside argparse description
    ast.parse(data["code"])


def test_comparator_normalization_in_macro_if_else():
    """Verify '=' is normalized to '==' and invalid comparators fall back safely."""
    step_equal = PipelineStep(
        type="macro_if_else",
        params={"metric": "mean_brightness", "comparator": "=", "threshold": 100},
        branches={"then": [], "else": []},
    )
    code_eq, _ = export_pipeline_to_python([step_equal])
    assert "== 100.0:" in code_eq
    ast.parse(code_eq)

    step_fallback = PipelineStep(
        type="macro_if_else",
        params={"metric": "width", "comparator": "INVALID", "threshold": 640},
        branches={"then": [], "else": []},
    )
    code_fb, _ = export_pipeline_to_python([step_fallback])
    assert "> 640.0:" in code_fb
    ast.parse(code_fb)


def test_resilient_hex_color_handling():
    """Verify invalid or None hex color values fall back to default color without crashing."""
    step_none = PipelineStep(
        type="drawingoperations_drawrectangle",
        params={"rgbcolors_input": None},
    )
    code_none, _ = export_pipeline_to_python([step_none])
    ast.parse(code_none)

    step_invalid = PipelineStep(
        type="drawingoperations_drawcircle",
        params={"rgbcolors_input": "not_a_hex"},
    )
    code_invalid, _ = export_pipeline_to_python([step_invalid])
    ast.parse(code_invalid)


def test_exported_drawing_matches_the_app():
    """Exported drawing and contour steps must give the same image as the app, including on images with alpha."""
    color = {"rgbcolors_input": "#2828cc", "thickness": 2}
    cases = [
        ("drawingoperations_drawline", {**color, "starting_point_x1": 2, "starting_point_y1": 3, "ending_point_x": 40}),
        (
            "drawingoperations_drawarrowline",
            {**color, "starting_point_x": 5, "ending_point_x": 40, "ending_point_y": 30},
        ),
        ("drawingoperations_drawcircle", {**color, "radius": 10, "center_point_x": 24, "center_point_y": 20}),
        ("drawingoperations_drawellipse", {**color, "width": 15, "height": 8, "angle": 30, "center_point_x": 24}),
        (
            "drawingoperations_drawrectangle",
            {**color, "starting_point_x": 4, "ending_point_x": 30, "ending_point_y": 25},
        ),
        (
            "drawingoperations_drawrectangle",
            {**color, "thickness": -1, "starting_point_x": 4, "ending_point_x": 30, "ending_point_y": 25},
        ),
        ("drawingoperations_drawtext", {**color, "draw_text": "Lab", "scale": 1, "starting_point_y": 30}),
        ("filtering_contourdetection", {"rgbcolors_input": "#00ff00", "thickness": 2, "mode": "TREE"}),
    ]
    bgr = np.zeros((40, 48, 3), dtype=np.uint8)
    cv2.rectangle(bgr, (10, 10), (30, 30), (200, 150, 100), -1)
    images = [bgr, np.dstack([bgr, np.full((40, 48), 90, dtype=np.uint8)]), cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)]

    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = os.path.join(tmpdir, "run_script.py")
        input_path = os.path.join(tmpdir, "input.png")
        output_path = os.path.join(tmpdir, "output.png")
        for op_type, params in cases:
            code, _ = export_pipeline_to_python([PipelineStep(type=op_type, params=params)], op_type)
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(code)
            for test_img in images:
                cv2.imwrite(input_path, test_img)
                result = subprocess.run(
                    [sys.executable, script_path, "--input", input_path, "--output", output_path],
                    capture_output=True,
                    text=True,
                )
                assert result.returncode == 0, f"{op_type} script failed: {result.stderr}"

                expected = OPERATOR_REGISTRY[op_type](dict(params)).compute(test_img.copy())
                np.testing.assert_array_equal(
                    cv2.imread(output_path, cv2.IMREAD_UNCHANGED), expected, err_msg=f"{op_type} {test_img.shape}"
                )


def test_all_62_operator_templates_individually_exercised():
    """Verify each registered operator template in OPERATOR_TEMPLATES individually generates valid Python AST."""
    from app.services.python_exporter.templates import OPERATOR_TEMPLATES

    assert len(OPERATOR_TEMPLATES) >= 60
    for op_name in OPERATOR_TEMPLATES:
        step = PipelineStep(type=op_name, params={})
        code, unsupported = export_pipeline_to_python([step], f"Test {op_name}")
        assert unsupported == [], f"Operator {op_name} should be supported"
        assert "def run_pipeline" in code
        try:
            tree = ast.parse(code)
            assert isinstance(tree, ast.Module)
        except SyntaxError as e:
            raise AssertionError(f"Operator {op_name} produced invalid Python code:\n{code}") from e


def test_exported_operators_match_the_app():
    """Exported scripts for these operators must give the same image as the app, for BGR, BGRA and gray input."""
    cases = [
        ("imageconversions_clahe", {"clipLimit": 3.0, "tileGridSizeX": 4, "tileGridSizeY": 6}),
        ("filtering_gaborfilter", {"kernelSize": 21, "sigma": 5.0, "theta": 45, "lambda_": 10.0, "gamma": 0.5}),
        ("sobelderivatives_soblederivate", {"type": "HORIZONTAL"}),
        ("sobelderivatives_soblederivate", {"type": "VERTICAL"}),
        ("sobelderivatives_soblederivate", {"type": "BOTH"}),
        ("sobelderivatives_scharrderivate", {"type": "HORIZONTAL"}),
        ("sobelderivatives_scharrderivate", {"type": "VERTICAL"}),
        ("sobelderivatives_prewittoperator", {}),
        ("transformation_laplacian", {"ksize": "3", "ddepth": -1}),
        ("transformation_laplacian", {"ksize": "7", "ddepth": cv2.CV_16S}),
        ("laplacian", {"ksize": 3}),
        ("filtering_houghlines", {"threshold": 20, "minLineLength": 10, "maxLineGap": 5}),
        ("filtering_houghlines", {}),
        ("detection_facedetection", {}),
        ("detection_eyedetection", {}),
        ("transformation_distance", {"type": "DIST_L2"}),
        ("transformation_distance", {"type": "DIST_C", "maskSize": 3}),
        ("geometric_reflectimage", {"type": "X"}),
        ("geometric_reflectimage", {"type": "Y"}),
        ("geometric_reflectimage", {"type": "Both"}),
        ("filtering_cannyedge", {"threshold1": 5000, "threshold2": 10000, "apertureSize": "7"}),
    ]
    bgr = np.random.default_rng(1).integers(0, 256, (40, 48, 3), dtype=np.uint8)
    cv2.circle(bgr, (24, 20), 10, (255, 255, 255), -1)
    images = [bgr, np.dstack([bgr, np.full((40, 48), 90, dtype=np.uint8)]), cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)]

    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = os.path.join(tmpdir, "run_script.py")
        input_path = os.path.join(tmpdir, "input.png")
        output_path = os.path.join(tmpdir, "output.png")
        for op_type, params in cases:
            code, _ = export_pipeline_to_python([PipelineStep(type=op_type, params=params)], op_type)
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(code)
            for test_img in images:
                cv2.imwrite(input_path, test_img)
                result = subprocess.run(
                    [sys.executable, script_path, "--input", input_path, "--output", output_path],
                    capture_output=True,
                    text=True,
                )
                assert result.returncode == 0, f"{op_type} {params} script failed: {result.stderr}"

                expected = OPERATOR_REGISTRY[op_type](dict(params)).compute(test_img.copy())
                output = cv2.imread(output_path, cv2.IMREAD_UNCHANGED)
                assert output.shape == expected.shape, f"{op_type} {params}: {output.shape} != {expected.shape}"
                np.testing.assert_array_equal(output, expected, err_msg=f"{op_type} {params}")


def test_hostile_filenames_prevent_code_injection():
    """Verify filenames with quotes, newlines, and Python statements do not inject code."""
    hostile_input = 'input.jpg"; import os; os.system("echo PWNED"); x="'
    hostile_output = "output.jpg'\nimport sys; sys.exit(42)\n#"
    hostile_pipeline = 'Hostile"""\nimport os\nos.system("rm -rf /")\n"""Pipeline'

    code, _ = export_pipeline_to_python(
        steps=[PipelineStep(type="blurring_applyblur", params={})],
        pipeline_name=hostile_pipeline,
        input_default=hostile_input,
        output_default=hostile_output,
    )

    # 1. Generated code must be valid Python syntax
    tree = ast.parse(code)
    assert isinstance(tree, ast.Module)

    # 2. Injected calls must not exist in AST
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "system":
                raise AssertionError("os.system call was injected into AST!")
            if node.func.attr == "exit":
                raise AssertionError("sys.exit call was injected into AST!")


def test_hostile_step_type_sanitized():
    """Verify malicious step types cannot break out of comments or inject statements."""
    hostile_type = 'blur\nimport os\nos.system("PWNED")\n# '
    step = PipelineStep(type=hostile_type, params={})

    code, unsupported = export_pipeline_to_python([step])
    assert len(unsupported) == 1
    assert "\n" not in unsupported[0]

    tree = ast.parse(code)
    assert isinstance(tree, ast.Module)

    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "system":
            raise AssertionError("os.system call was injected via step_type!")


def test_nan_inf_numeric_parameters_resilience():
    """Verify NaN, Inf, and non-numeric strings in template parameters fall back safely."""
    steps = [
        PipelineStep(
            type="macro_blend",
            params={"alpha": float("nan"), "beta": float("inf"), "gamma": float("-inf")},
            branches={
                "left": [PipelineStep(type="blurring_applyblur", params={"widthSize": "nan", "heightSize": "inf"})],
                "right": [
                    PipelineStep(
                        type="imageconvertions_brightnessandcontrast",
                        params={"alpha": float("nan"), "beta": float("inf")},
                    )
                ],
            },
        ),
        PipelineStep(
            type="macro_if_else",
            params={"threshold": float("nan")},
            branches={"then": [], "else": []},
        ),
        PipelineStep(
            type="filtering_sharpen",
            params={"strength": float("nan")},
        ),
        PipelineStep(
            type="filtering_cannyedge",
            params={"threshold1": float("nan"), "threshold2": float("inf")},
        ),
        PipelineStep(
            type="geometric_rotateimage",
            params={"angle": float("nan"), "scale": float("inf")},
        ),
        PipelineStep(
            type="thresholding_applythreshold",
            params={"thresholdValue": float("nan"), "maxValue": float("inf")},
        ),
        PipelineStep(
            type="detection_facedetection",
            params={"scaleFactor": float("nan"), "minNeighbors": "invalid"},
        ),
    ]

    code, unsupported = export_pipeline_to_python(steps)
    assert unsupported == []
    for line in code.splitlines():
        tokens = line.strip().split()
        assert "nan" not in tokens, f"Bare 'nan' found in line: {line}"
        assert "inf" not in tokens, f"Bare 'inf' found in line: {line}"

    tree = ast.parse(code)
    assert isinstance(tree, ast.Module)


def test_unsupported_operator_emits_runtime_warning():
    """Verify running a script with unsupported operators issues RuntimeWarning."""
    step = PipelineStep(type="futuristic_quantum_filter", params={})
    code, unsupported = export_pipeline_to_python([step], "Warning Pipeline")
    assert unsupported == ["futuristic_quantum_filter"]
    assert "warnings.warn" in code
    assert "RuntimeWarning" in code

    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = os.path.join(tmpdir, "warning_script.py")
        input_path = os.path.join(tmpdir, "in.png")
        output_path = os.path.join(tmpdir, "out.png")

        test_img = np.full((50, 50, 3), 120, dtype=np.uint8)
        cv2.imwrite(input_path, test_img)

        with open(script_path, "w", encoding="utf-8") as f:
            f.write(code)

        result = subprocess.run(
            [sys.executable, script_path, "--input", input_path, "--output", output_path],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "RuntimeWarning" in result.stderr
        assert "futuristic_quantum_filter" in result.stderr
        assert os.path.exists(output_path)


def test_api_hostile_payload_sanitization(client):
    """Verify API endpoint cleanly handles hostile input names and docstrings."""
    payload = {
        "pipeline_name": 'Test\x00\r\n"""Injected"""\x1fPipeline',
        "input_filename": "evil\r\ninput.png",
        "output_filename": "evil\x00output.png",
        "pipeline": [{"type": "blurring_applyblur", "params": {"widthSize": 3, "heightSize": 3}}],
    }
    res = client.post(EXPORT_ENDPOINT, json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert "\r" not in data["filename"]
    assert "\n" not in data["filename"]
    assert "\x00" not in data["filename"]
    tree = ast.parse(data["code"])
    assert isinstance(tree, ast.Module)


def test_exported_gaussian_noise_matches_app():
    """Exported Gaussian noise must honor sigma and preserve alpha (#448)."""
    image_bgr = _bgra_image()[:, :, :3]
    image_bgra = _bgra_image()
    for image in (image_bgr, image_bgra):
        params = {"sigma": 50.0, "mean": 5.0, "seed": 42}
        operator = get_operator("augmentation_gaussiannoise")(params)
        expected = operator.compute(image.copy())
        code, unsupported = export_pipeline_to_python([PipelineStep(type="augmentation_gaussiannoise", params=params)])
        assert unsupported == []
        result = _run_exported_pipeline(code, image.copy())
        assert result.shape == expected.shape
        np.testing.assert_array_equal(result, expected)


def test_exported_gaussian_noise_preserves_alpha():
    image = _bgra_image()
    params = {"sigma": 30.0, "seed": 7}
    code, unsupported = export_pipeline_to_python([PipelineStep(type="augmentation_gaussiannoise", params=params)])
    assert unsupported == []
    result = _run_exported_pipeline(code, image.copy())
    np.testing.assert_array_equal(result[:, :, 3], image[:, :, 3])


def test_exported_salt_pepper_noise_matches_app():
    """Exported salt & pepper noise must honor density and preserve alpha (#448)."""
    image_bgr = _bgra_image()[:, :, :3]
    image_bgra = _bgra_image()
    for image in (image_bgr, image_bgra):
        params = {"density": 0.2, "seed": 42}
        operator = get_operator("augmentation_saltpeppernoise")(params)
        expected = operator.compute(image.copy())
        code, unsupported = export_pipeline_to_python(
            [PipelineStep(type="augmentation_saltpeppernoise", params=params)]
        )
        assert unsupported == []
        result = _run_exported_pipeline(code, image.copy())
        assert result.shape == expected.shape
        np.testing.assert_array_equal(result, expected)


def test_exported_salt_pepper_noise_preserves_alpha():
    image = _bgra_image()
    params = {"density": 0.1, "seed": 7}
    code, unsupported = export_pipeline_to_python([PipelineStep(type="augmentation_saltpeppernoise", params=params)])
    assert unsupported == []
    result = _run_exported_pipeline(code, image.copy())
    np.testing.assert_array_equal(result[:, :, 3], image[:, :, 3])


def test_exported_noise_reads_legacy_param_names():
    """sigma/std and density/amount should both be accepted."""
    image = _bgra_image()[:, :, :3]
    for g_params in ({"std": 12.0, "seed": 1}, {"sigma": 12.0, "seed": 1}):
        code, unsupported = export_pipeline_to_python(
            [PipelineStep(type="augmentation_gaussiannoise", params=g_params)]
        )
        assert unsupported == []
        _run_exported_pipeline(code, image.copy())
    for s_params in ({"amount": 0.15, "seed": 1}, {"density": 0.15, "seed": 1}):
        code, unsupported = export_pipeline_to_python(
            [PipelineStep(type="augmentation_saltpeppernoise", params=s_params)]
        )
        assert unsupported == []
        _run_exported_pipeline(code, image.copy())


def test_exported_brightness_and_contrast_matches_the_operator():
    """The exported script must give the same image as the app for Brightness and Contrast."""
    params = {"brightnessValue": 20, "contrastValue": 1.5}
    code, _ = export_pipeline_to_python(
        [PipelineStep(type="imageconversions_brightnessandcontrast", params=params)], "Brightness Contrast"
    )
    test_img = np.tile(np.arange(0, 256, 4, dtype=np.uint8), (8, 1))
    test_img = cv2.merge([test_img, test_img, test_img])

    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = os.path.join(tmpdir, "run_script.py")
        input_path = os.path.join(tmpdir, "input.png")
        output_path = os.path.join(tmpdir, "output.png")
        cv2.imwrite(input_path, test_img)
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(code)

        result = subprocess.run(
            [sys.executable, script_path, "--input", input_path, "--output", output_path],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"Script failed: {result.stderr}"

        expected = OPERATOR_REGISTRY["imageconversions_brightnessandcontrast"](params).compute(test_img)
        np.testing.assert_array_equal(cv2.imread(output_path), expected)


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    """Execute an exported script's run_pipeline on an image in-process."""
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


def _bgra_image() -> np.ndarray:
    """Deterministic BGRA test image with shape (24, 24, 4)."""
    h, w = 24, 24
    blue = np.tile(np.linspace(0, 255, w, dtype=np.uint8), (h, 1))
    green = np.tile(np.linspace(255, 0, w, dtype=np.uint8), (h, 1)).T
    red = np.rot90(blue).copy()
    alpha = np.full((h, w), 200, dtype=np.uint8)
    return np.dstack([blue, green, red, alpha])


def _gray_image() -> np.ndarray:
    h, w = 24, 24
    return np.tile(np.linspace(0, 255, w, dtype=np.uint8), (h, 1))


def test_exported_operators_match_app_on_alpha_images():
    """Exported scripts must reproduce the app exactly for BGRA input (#441)."""
    image = _bgra_image()
    cases = [
        ("imageconversions_histogramequalization", {}),
        ("imageconversions_colormaps", {}),
        ("imageconversions_invertimage", {}),
        ("imageconversions_brightnessandcontrast", {"brightnessValue": 25, "contrastValue": 1.4}),
        ("filtering_morphological", {"type": "TOPHAT"}),
        ("filtering_morphological", {"type": "OPEN"}),
        ("filtering_morphological", {"type": "GRADIENT"}),
        ("filtering_morphological", {"type": "BLACKHAT"}),
        ("filtering_sharpen", {"strength": 1.5}),
        ("filtering_bilateral", {}),
        ("blurring_applyblur", {"widthSize": 5, "heightSize": 3}),
        ("blurring_applygaussianblur", {"widthSize": 5, "heightSize": 3}),
        ("blurring_applymedianblur", {"kernelSize": 5}),
        ("filtering_boxfilter", {"width": 5, "height": 3, "depth": -1}),
        ("segmentation_meanshift", {}),
        ("segmentation_watershed", {}),
    ]
    for op_type, params in cases:
        operator = get_operator(op_type)(params)
        expected = operator.compute(image.copy())
        code, unsupported = export_pipeline_to_python([PipelineStep(type=op_type, params=params)])
        assert unsupported == [], f"{op_type} unexpectedly unsupported"
        result = _run_exported_pipeline(code, image.copy())
        assert result.shape == expected.shape, f"{op_type}: shape mismatch"
        np.testing.assert_array_equal(
            result, expected, err_msg=f"{op_type}: exported script output differs from the app"
        )


@pytest.mark.parametrize("morph_type", ["OPEN", "CLOSE", "GRADIENT", "TOPHAT", "BLACKHAT"])
def test_exported_morphological_preserves_bgra_alpha(morph_type):
    """Exported Morphological preserves alpha for every mode, matching the app."""
    rng = np.random.default_rng(714)
    image = rng.integers(0, 256, (24, 24, 4), dtype=np.uint8)
    params = {"type": morph_type, "kernelSize": 5}

    expected = get_operator("filtering_morphological")(params).compute(image.copy())
    np.testing.assert_array_equal(expected[:, :, 3], image[:, :, 3])

    code, unsupported = export_pipeline_to_python([PipelineStep(type="filtering_morphological", params=params)])
    assert unsupported == []

    result = _run_exported_pipeline(code, image.copy())
    assert result.shape == expected.shape
    np.testing.assert_array_equal(result, expected)
    np.testing.assert_array_equal(result[:, :, 3], image[:, :, 3])


@pytest.mark.parametrize(
    ("op_type", "params"),
    [
        ("blurring_applyblur", {"widthSize": 5, "heightSize": 3}),
        ("blurring_applygaussianblur", {"widthSize": 5, "heightSize": 3}),
        ("blurring_applymedianblur", {"kernelSize": 5}),
        ("filtering_boxfilter", {"width": 5, "height": 3, "depth": -1}),
    ],
)
def test_exported_blur_operators_preserve_bgra_alpha(op_type, params):
    """Exported blur operators keep the input alpha channel, matching the app (#721)."""
    rng = np.random.default_rng(721)
    image = rng.integers(0, 256, (24, 24, 4), dtype=np.uint8)

    expected = get_operator(op_type)(params).compute(image.copy())
    np.testing.assert_array_equal(expected[:, :, 3], image[:, :, 3])

    code, unsupported = export_pipeline_to_python([PipelineStep(type=op_type, params=params)])
    assert unsupported == []

    result = _run_exported_pipeline(code, image.copy())
    assert result.shape == expected.shape
    np.testing.assert_array_equal(result[:, :, 3], image[:, :, 3])
    np.testing.assert_array_equal(result, expected)


def test_exported_filtering_operators_match_app_on_single_channel_3d_images():
    """Exported scripts must preserve (H, W, 1) dims matching the app."""
    image = np.ones((40, 40, 1), dtype=np.uint8) * 128
    cases = [
        ("filtering_bilateral", {}),
        ("filtering_morphological", {"type": "TOPHAT"}),
        ("filtering_morphological", {"type": "OPEN"}),
        ("filtering_morphological", {"type": "GRADIENT"}),
        ("filtering_morphological", {"type": "BLACKHAT"}),
    ]
    for op_type, params in cases:
        operator = get_operator(op_type)(params)
        expected = operator.compute(image.copy())
        assert expected.shape == (40, 40, 1), f"{op_type}: operator did not preserve (H, W, 1)"
        code, unsupported = export_pipeline_to_python([PipelineStep(type=op_type, params=params)])
        assert unsupported == [], f"{op_type} unexpectedly unsupported"
        result = _run_exported_pipeline(code, image.copy())
        assert result.shape == expected.shape, f"{op_type}: exporter shape mismatch"
        np.testing.assert_array_equal(
            result, expected, err_msg=f"{op_type}: exported script output differs from operator"
        )


def test_exported_operators_match_app_on_grayscale_images():
    """Exported scripts must reproduce the app exactly for 2-D grayscale input (#441)."""
    image = _gray_image()
    cases = [
        ("imageconversions_hsvtobgr", {}),
        ("imageconversions_labtobgr", {}),
        ("imageconversions_ycrcbtobgr", {}),
        ("imageconversions_bgrtohsv", {}),
        ("imageconversions_bgrtolab", {}),
        ("imageconversions_bgrtoycrcb", {}),
        ("imageconversions_histogramequalization", {}),
        ("imageconversions_colormaps", {}),
    ]
    for op_type, params in cases:
        operator = get_operator(op_type)(params)
        expected = operator.compute(image.copy())
        code, unsupported = export_pipeline_to_python([PipelineStep(type=op_type, params=params)])
        assert unsupported == [], f"{op_type} unexpectedly unsupported"
        result = _run_exported_pipeline(code, image.copy())
        assert result.shape == expected.shape, f"{op_type}: shape mismatch"
        np.testing.assert_array_equal(
            result, expected, err_msg=f"{op_type}: exported script output differs from the app"
        )


def test_exported_watershed_handles_flat_regions():
    """Exported watershed must follow the app's early return when no foreground exists."""
    blank_bgra = np.zeros((12, 12, 4), dtype=np.uint8)
    operator = get_operator("segmentation_watershed")({})
    expected = operator.compute(blank_bgra.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type="segmentation_watershed", params={})])
    assert unsupported == []
    result = _run_exported_pipeline(code, blank_bgra.copy())
    np.testing.assert_array_equal(result, expected)


def test_exported_sharpen_respects_strength_on_bgr():
    """Exported sharpen must blend the sharpened image with the original by strength."""
    image = _bgra_image()[:, :, :3]
    operator = get_operator("filtering_sharpen")({"strength": 2.0})
    expected = operator.compute(image.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type="filtering_sharpen", params={"strength": 2.0})])
    assert unsupported == []
    result = _run_exported_pipeline(code, image.copy())
    np.testing.assert_array_equal(result, expected)


def test_exported_kmeans_returns_three_channels_for_alpha_input():
    """Exported kmeans must collapse BGRA to 3 channels like the app does."""
    image = _bgra_image()
    code, unsupported = export_pipeline_to_python([PipelineStep(type="segmentation_kmeans", params={})])
    assert unsupported == []
    result = _run_exported_pipeline(code, image.copy())
    assert result.shape == (24, 24, 3)
    assert result.dtype == np.uint8


@pytest.mark.parametrize("seed", [0, 7])
def test_exported_kmeans_matches_operator_for_seed(seed):
    """The exported script must give exactly the app's K-Means result for the same seed."""
    image = _bgra_image()[:, :, :3]
    params = {"k": 4, "attempts": 1, "seed": seed}
    expected = get_operator("segmentation_kmeans")(params).compute(image.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type="segmentation_kmeans", params=params)])
    assert unsupported == []
    result = _run_exported_pipeline(code, image.copy())
    np.testing.assert_array_equal(result, expected)


def test_exported_kmeans_clamps_seed():
    code, unsupported = export_pipeline_to_python([PipelineStep(type="segmentation_kmeans", params={"seed": -3})])
    assert unsupported == []
    assert "cv2.setRNGSeed(0)" in code


def test_exported_kmeans_succeeds_when_k_equals_pixel_count():
    image = np.arange(12, dtype=np.uint8).reshape(2, 2, 3)
    code, unsupported = export_pipeline_to_python([PipelineStep(type="segmentation_kmeans", params={"k": 4})])
    assert unsupported == []
    result = _run_exported_pipeline(code, image)
    assert result.shape == (2, 2, 3)


def test_exported_kmeans_raises_when_k_exceeds_pixel_count():
    image = np.arange(12, dtype=np.uint8).reshape(2, 2, 3)
    code, unsupported = export_pipeline_to_python([PipelineStep(type="segmentation_kmeans", params={"k": 5})])
    assert unsupported == []
    with pytest.raises(ValueError, match="Requested 5 clusters, but the image has only 4 pixels"):
        _run_exported_pipeline(code, image)


def test_gaussian_noise_exporter_uses_sigma_and_preserves_alpha():
    """Verify Gaussian noise export uses sigma parameter and preserves the alpha channel on BGRA images."""
    step = PipelineStep(type="augmentation_gaussiannoise", params={"mean": 5.0, "sigma": 40.0})
    code, unsupported = export_pipeline_to_python([step], "Gaussian Noise Pipeline")
    assert unsupported == []
    assert "40.0" in code
    ast.parse(code)

    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = os.path.join(tmpdir, "gaussian_script.py")
        input_path = os.path.join(tmpdir, "in.png")
        output_path = os.path.join(tmpdir, "out.png")

        # 4-channel BGRA image with distinct alpha
        bgra_img = np.full((30, 30, 4), 100, dtype=np.uint8)
        bgra_img[:, :, 3] = 185
        cv2.imwrite(input_path, bgra_img)

        with open(script_path, "w", encoding="utf-8") as f:
            f.write(code)

        result = subprocess.run(
            [sys.executable, script_path, "--input", input_path, "--output", output_path],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"Script failed: {result.stderr}"
        out_img = cv2.imread(output_path, cv2.IMREAD_UNCHANGED)
        assert out_img.shape == (30, 30, 4)
        assert np.all(out_img[:, :, 3] == 185), "Alpha channel was corrupted by Gaussian noise"

        # Also verify grayscale 2D input
        gray_img = np.full((30, 30), 120, dtype=np.uint8)
        cv2.imwrite(input_path, gray_img)
        result = subprocess.run(
            [sys.executable, script_path, "--input", input_path, "--output", output_path],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        out_gray = cv2.imread(output_path, cv2.IMREAD_UNCHANGED)
        assert out_gray.shape == (30, 30)


def test_salt_pepper_noise_exporter_uses_density_and_preserves_alpha():
    """Verify Salt & Pepper export uses density parameter and keeps alpha intact without creating transparent pixels."""
    step = PipelineStep(type="augmentation_saltpeppernoise", params={"density": 0.2})
    code, unsupported = export_pipeline_to_python([step], "Salt Pepper Pipeline")
    assert unsupported == []
    assert "0.2" in code
    ast.parse(code)

    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = os.path.join(tmpdir, "sp_script.py")
        input_path = os.path.join(tmpdir, "in.png")
        output_path = os.path.join(tmpdir, "out.png")

        # 4-channel BGRA image with constant alpha
        bgra_img = np.full((40, 40, 4), 128, dtype=np.uint8)
        bgra_img[:, :, 3] = 210
        cv2.imwrite(input_path, bgra_img)

        with open(script_path, "w", encoding="utf-8") as f:
            f.write(code)

        result = subprocess.run(
            [sys.executable, script_path, "--input", input_path, "--output", output_path],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"Script failed: {result.stderr}"
        out_img = cv2.imread(output_path, cv2.IMREAD_UNCHANGED)
        assert out_img.shape == (40, 40, 4)
        assert np.all(out_img[:, :, 3] == 210), "Alpha channel was zeroed out by salt and pepper noise"

        # Verify salt (255) and pepper (0) exist in BGR channels
        bgr = out_img[:, :, :3]
        assert np.any(bgr == 255), "Expected white salt pixels in output"
        assert np.any(bgr == 0), "Expected black pepper pixels in output"


@pytest.mark.parametrize(
    ("step_type", "params"),
    [
        ("blurring_applyblur", {"widthSize": 5, "heightSize": 3, "pointX": 0, "pointY": 0}),
        ("filtering_boxfilter", {"width": 5, "height": 3, "depth": -1, "point_x": 4, "point_y": 0}),
        ("filtering_erosion", {"kernelSize": 4, "iteration": 1, "point_x": 0, "point_y": 0}),
        ("filtering_dilation", {"kernelSize": 3, "iteration": 2, "point_x": 2, "point_y": 1}),
    ],
)
def test_exported_script_matches_operator_with_anchor(step_type, params):
    """The exported script uses the same anchor and kernel as the operator, so both give the same image."""
    rng = np.random.default_rng(0)
    image = rng.integers(0, 256, size=(24, 32, 3), dtype=np.uint8)
    expected = OPERATOR_REGISTRY[step_type](params).compute(image)

    code, _ = export_pipeline_to_python([PipelineStep(type=step_type, params=params)], "Anchor Test")

    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = os.path.join(tmpdir, "run_script.py")
        input_path = os.path.join(tmpdir, "input.png")
        output_path = os.path.join(tmpdir, "output.png")
        cv2.imwrite(input_path, image)
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(code)

        result = subprocess.run(
            [sys.executable, script_path, "--input", input_path, "--output", output_path],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"Script failed: {result.stderr}"
        exported = cv2.imread(output_path)

    assert np.array_equal(exported, expected)


@pytest.mark.parametrize(
    ("step_type", "params"),
    [
        ("filtering_erosion", {"kernelSize": 3, "iteration": 1}),
        ("filtering_dilation", {"kernelSize": 3, "iteration": 1}),
    ],
)
def test_exported_erosion_and_dilation_preserve_alpha(step_type, params):
    """Exported Erosion/Dilation must match the operators and keep BGRA alpha unchanged."""
    image = _bgra_image()
    image[:, :, 3] = 0
    image[8:16, 8:16, 3] = 255
    expected = OPERATOR_REGISTRY[step_type](params).compute(image.copy())

    code, unsupported = export_pipeline_to_python([PipelineStep(type=step_type, params=params)], "Morph Alpha Test")
    assert unsupported == []
    result = _run_exported_pipeline(code, image.copy())

    np.testing.assert_array_equal(result, expected)
    np.testing.assert_array_equal(result[:, :, 3], image[:, :, 3])


@pytest.mark.parametrize(
    "params",
    [
        {"lower1": 50, "upper1": 200, "outputMode": "mask"},
        {
            "lower1": 30,
            "upper1": 180,
            "lower2": 40,
            "upper2": 190,
            "lower3": 50,
            "upper3": 210,
            "outputMode": "mask",
        },
        {
            "lower1": 30,
            "upper1": 180,
            "lower2": 40,
            "upper2": 190,
            "lower3": 50,
            "upper3": 210,
            "outputMode": "masked_image",
        },
    ],
)
def test_exported_in_range_matches_operator(params):
    """The exported Python script for In-Range thresholding matches InRangeThreshold exactly."""
    rng = np.random.default_rng(42)
    image = rng.integers(0, 256, size=(20, 20, 3), dtype=np.uint8)
    expected = OPERATOR_REGISTRY["thresholding_inrange"](params).compute(image.copy())

    code, unsupported = export_pipeline_to_python(
        [PipelineStep(type="thresholding_inrange", params=params)], "In-Range Test"
    )
    assert unsupported == []

    result = _run_exported_pipeline(code, image.copy())
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize("output_mode", ["mask", "masked_image"])
@pytest.mark.parametrize("shape", [(20, 20), (20, 20, 1), (20, 20, 4)])
def test_exported_in_range_matches_operator_gray_and_bgra(output_mode, shape):
    """Exported In-Range handles 2D gray, (H, W, 1), and BGRA inputs matching InRangeThreshold."""
    rng = np.random.default_rng(7)
    image = rng.integers(0, 256, size=shape, dtype=np.uint8)
    params = {
        "lower1": 30,
        "upper1": 180,
        "lower2": 40,
        "upper2": 190,
        "lower3": 50,
        "upper3": 210,
        "outputMode": output_mode,
    }
    expected = OPERATOR_REGISTRY["thresholding_inrange"](params).compute(image.copy())

    code, unsupported = export_pipeline_to_python(
        [PipelineStep(type="thresholding_inrange", params=params)], "In-Range Test"
    )
    assert unsupported == []

    result = _run_exported_pipeline(code, image.copy())
    assert result.shape == expected.shape
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize("gamma", [0.5, 1.0, 2.0])
@pytest.mark.parametrize("make_image", [_gray_image, lambda: _bgra_image()[:, :, :3].copy(), _bgra_image])
def test_exported_gamma_correction_matches_the_operator(gamma, make_image):
    """The exported Gamma Correction gives the same image as the app for gray, BGR and BGRA input."""
    image = make_image()
    params = {"gamma": gamma}
    code, _ = export_pipeline_to_python([PipelineStep(type="imageconversions_gammacorrection", params=params)], "Gamma")

    expected = OPERATOR_REGISTRY["imageconversions_gammacorrection"](params).compute(image)
    np.testing.assert_array_equal(_run_exported_pipeline(code, image), expected)


@pytest.mark.parametrize(("gamma", "clamped"), [(0, 0.1), (-3, 0.1), (100, 5.0)])
def test_exported_gamma_correction_clamps_out_of_range_gamma(gamma, clamped):
    """An out-of-range gamma (e.g. 0 from an old saved workflow) is clamped instead of dividing by zero."""
    image = _bgra_image()
    code, _ = export_pipeline_to_python(
        [PipelineStep(type="imageconversions_gammacorrection", params={"gamma": gamma})], "Gamma"
    )

    expected = OPERATOR_REGISTRY["imageconversions_gammacorrection"]({"gamma": clamped}).compute(image)
    np.testing.assert_array_equal(_run_exported_pipeline(code, image), expected)


@pytest.mark.parametrize("log_scale", [True, False])
@pytest.mark.parametrize("make_image", [_gray_image, lambda: _bgra_image()[:, :, :3].copy(), _bgra_image])
def test_exported_dft_spectrum_matches_the_operator(log_scale, make_image):
    """The exported DFT Magnitude Spectrum gives the same image as the app for gray, BGR and BGRA input."""
    image = make_image()
    params = {"log_scale": log_scale}
    code, unsupported = export_pipeline_to_python([PipelineStep(type="frequency_dftspectrum", params=params)], "DFT")
    assert unsupported == []

    expected = OPERATOR_REGISTRY["frequency_dftspectrum"](params).compute(image)
    np.testing.assert_array_equal(_run_exported_pipeline(code, image), expected)


@pytest.mark.parametrize("filter_type", ["LOW_PASS", "HIGH_PASS"])
@pytest.mark.parametrize("shape", ["IDEAL", "GAUSSIAN", "BUTTERWORTH"])
@pytest.mark.parametrize("make_image", [_gray_image, lambda: _bgra_image()[:, :, :3].copy(), _bgra_image])
def test_exported_frequency_filter_matches_the_operator(filter_type, shape, make_image):
    """The exported Frequency Filter gives the same image as the app for every mode and input type."""
    image = make_image()
    params = {"filter_type": filter_type, "shape": shape, "cutoff": 6, "order": 3}
    code, unsupported = export_pipeline_to_python([PipelineStep(type="frequency_filter", params=params)], "Freq")
    assert unsupported == []

    expected = OPERATOR_REGISTRY["frequency_filter"](params).compute(image)
    np.testing.assert_array_equal(_run_exported_pipeline(code, image), expected)


@pytest.mark.parametrize(("order", "clamped"), [(0, 1), (99, 10), ("inf", 2), ("1e999", 2)])
def test_exported_frequency_filter_clamps_order(order, clamped):
    image = _bgra_image()
    params = {"shape": "BUTTERWORTH", "cutoff": 6, "order": order}
    code, _ = export_pipeline_to_python([PipelineStep(type="frequency_filter", params=params)], "Freq")

    expected = OPERATOR_REGISTRY["frequency_filter"]({"shape": "BUTTERWORTH", "cutoff": 6, "order": clamped}).compute(
        image
    )
    np.testing.assert_array_equal(_run_exported_pipeline(code, image), expected)


@pytest.mark.parametrize(("cutoff", "clamped"), [(0, 1), (9999, 500), ("inf", 30), ("1e999", 30), (10**400, 500)])
def test_exported_frequency_filter_clamps_cutoff(cutoff, clamped):
    image = _bgra_image()
    code, _ = export_pipeline_to_python([PipelineStep(type="frequency_filter", params={"cutoff": cutoff})], "Freq")

    expected = OPERATOR_REGISTRY["frequency_filter"]({"cutoff": clamped}).compute(image)
    np.testing.assert_array_equal(_run_exported_pipeline(code, image), expected)


@pytest.mark.parametrize("orientation", [1, 3, 6, 8])
def test_exported_script_loads_jpeg_like_the_app(orientation):
    """A JPEG with an EXIF orientation tag must come out of the script the same way as in the app."""
    from app.utils.image import decode_base64_image
    from tests.test_exif_orientation import _b64, _jpeg_with_orientation

    image = np.zeros((16, 32, 3), dtype=np.uint8)
    image[:8, :16] = 255
    jpeg = _jpeg_with_orientation(image, orientation)
    expected = decode_base64_image(_b64(jpeg))

    code, _ = export_pipeline_to_python([], "EXIF Test")
    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = os.path.join(tmpdir, "run_script.py")
        input_path = os.path.join(tmpdir, "photo.jpg")
        output_path = os.path.join(tmpdir, "output.png")
        with open(input_path, "wb") as f:
            f.write(jpeg)
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(code)

        result = subprocess.run(
            [sys.executable, script_path, "--input", input_path, "--output", output_path],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"Script failed: {result.stderr}"
        np.testing.assert_array_equal(cv2.imread(output_path, cv2.IMREAD_UNCHANGED), expected)


@pytest.mark.parametrize("orientation", [1, 3, 6, 8])
def test_exported_script_loads_png_like_the_app(orientation):
    """A PNG with an EXIF orientation tag must come out of the script the same way as in the app."""
    from app.utils.image import decode_base64_image
    from tests.test_exif_orientation import EXPECTED, _b64, _exif_block, _png_with_exif

    image = np.zeros((16, 32, 4), dtype=np.uint8)
    image[:8, :16] = 255
    image[:, :, 3] = np.arange(16 * 32, dtype=np.uint8).reshape(16, 32)
    png = _png_with_exif(image, _exif_block(orientation))
    expected = decode_base64_image(_b64(png))
    np.testing.assert_array_equal(expected, EXPECTED[orientation](image))

    code, _ = export_pipeline_to_python([], "EXIF Test")
    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = os.path.join(tmpdir, "run_script.py")
        input_path = os.path.join(tmpdir, "photo.png")
        output_path = os.path.join(tmpdir, "output.png")
        with open(input_path, "wb") as f:
            f.write(png)
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(code)

        result = subprocess.run(
            [sys.executable, script_path, "--input", input_path, "--output", output_path],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"Script failed: {result.stderr}"
        np.testing.assert_array_equal(cv2.imread(output_path, cv2.IMREAD_UNCHANGED), expected)


def test_exported_affine_transformation_matches_app():
    """Verify exported Affine Transformation matches operator for points, collinearity, and translation."""
    affine_cases = [
        # Full 3-point affine transformation on non-square image (rows=40, cols=60)
        {
            "src_x1": 0,
            "src_y1": 0,
            "src_x2": 59,
            "src_y2": 0,
            "src_x3": 0,
            "src_y3": 39,
            "dst_x1": 5,
            "dst_y1": 5,
            "dst_x2": 52,
            "dst_y2": 8,
            "dst_x3": 2,
            "dst_y3": 35,
        },
        # Partial point parameters relying on image corner defaults
        {
            "src_x1": 10,
            "src_y1": 5,
            "dst_x1": 12,
            "dst_y1": 8,
        },
        # Partial point parameters with translate_x / translate_y
        {
            "src_x1": 10,
            "src_y1": 5,
            "dst_x1": 15,
            "translate_x": 7,
            "translate_y": -3,
        },
        # Collinear source points (must leave image untouched)
        {
            "src_x1": 0,
            "src_y1": 0,
            "src_x2": 10,
            "src_y2": 10,
            "src_x3": 20,
            "src_y3": 20,
            "dst_x1": 5,
            "dst_y1": 5,
            "dst_x2": 15,
            "dst_y2": 15,
            "dst_x3": 25,
            "dst_y3": 25,
        },
        # Legacy translation parameters
        {"translate_x": 8, "translate_y": -4},
        # Default empty parameters
        {},
    ]

    rng = np.random.default_rng(42)
    bgr = rng.integers(0, 256, (40, 60, 3), dtype=np.uint8)
    cv2.circle(bgr, (30, 20), 12, (255, 255, 255), -1)
    images = [
        bgr,
        np.dstack([bgr, np.full((40, 60), 90, dtype=np.uint8)]),
        cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY),
    ]

    for params in affine_cases:
        code, unsupported = export_pipeline_to_python(
            [PipelineStep(type="geometric_affineimage", params=params)],
            "geometric_affineimage",
        )
        assert unsupported == []
        expected_op = OPERATOR_REGISTRY["geometric_affineimage"](dict(params))
        for test_img in images:
            expected = expected_op.compute(test_img.copy())
            result = _run_exported_pipeline(code, test_img.copy())
            assert result.shape == expected.shape
            np.testing.assert_array_equal(result, expected, err_msg=f"Affine failed for params {params}")


@pytest.mark.parametrize("bit", [0, 3, 7])
@pytest.mark.parametrize(
    "image", [_gray_image(), _bgra_image()[:, :, :3].copy(), _bgra_image()], ids=["gray", "bgr", "bgra"]
)
def test_exported_bit_plane_slicing_matches_the_operator(bit, image):
    """The exported script gives the same image as the BitPlaneSlicing operator."""
    expected = OPERATOR_REGISTRY["imageconversions_bitplaneslicing"]({"bit": bit}).compute(image.copy())
    code, unsupported = export_pipeline_to_python(
        [PipelineStep(type="imageconversions_bitplaneslicing", params={"bit": bit})]
    )
    assert unsupported == []
    np.testing.assert_array_equal(_run_exported_pipeline(code, image.copy()), expected)


@pytest.mark.parametrize(
    ("step_type", "params"),
    [
        ("blurring_applyblur", {"widthSize": 3, "heightSize": 3}),
        ("blurring_applygaussianblur", {"widthSize": 3, "heightSize": 3}),
    ],
)
def test_exported_blur_and_gaussian_preserve_single_channel_3d(step_type, params):
    """Exported Blur and GaussianBlur preserve (H, W, 1) shape matching the operators."""
    hw1 = np.full((12, 16, 1), 128, dtype=np.uint8)
    expected = OPERATOR_REGISTRY[step_type](params).compute(hw1.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type=step_type, params=params)])
    assert unsupported == []
    result = _run_exported_pipeline(code, hw1.copy())
    assert result.shape == (12, 16, 1)
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize(("bit", "clamped"), [(-3, 0), (12, 7)])
def test_exported_bit_plane_slicing_clamps_out_of_range_bit(bit, clamped):
    """Out-of-range bits are clamped to 0-7 in the exported script instead of failing."""
    image = _gray_image()
    expected = OPERATOR_REGISTRY["imageconversions_bitplaneslicing"]({"bit": clamped}).compute(image.copy())
    code, _ = export_pipeline_to_python([PipelineStep(type="imageconversions_bitplaneslicing", params={"bit": bit})])
    np.testing.assert_array_equal(_run_exported_pipeline(code, image.copy()), expected)


def test_exported_median_blur_preserves_single_channel_3d():
    """Exported MedianBlur preserves (H, W, 1) shape matching the operator."""
    hw1 = np.full((12, 16, 1), 128, dtype=np.uint8)
    params = {"kernelSize": 3}
    expected = OPERATOR_REGISTRY["blurring_applymedianblur"](params).compute(hw1.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type="blurring_applymedianblur", params=params)])
    assert unsupported == []
    result = _run_exported_pipeline(code, hw1.copy())
    assert result.shape == (12, 16, 1)
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize(("saved_size", "emitted_size"), [(255, 255), (256, 255), (363, 255), (1001, 255)])
def test_exported_median_blur_limits_saved_kernel_size(saved_size, emitted_size):
    """A saved kernel size above the OpenCV limit is clamped in the exported script."""
    step = PipelineStep(type="blurring_applymedianblur", params={"kernelSize": saved_size})
    code, unsupported = export_pipeline_to_python([step])
    assert unsupported == []
    assert "cv2.medianBlur(" in code and f", {emitted_size})" in code
    edge = np.zeros((300, 300, 3), dtype=np.uint8)
    edge[:, 150:] = 255
    np.testing.assert_array_equal(_run_exported_pipeline(code, edge.copy()), edge)


@pytest.mark.parametrize(
    ("step_type", "expected_shape"),
    [("filtering_pyramidup", (24, 32, 1)), ("filtering_pyramiddown", (6, 8, 1))],
)
def test_exported_pyramid_preserves_single_channel_3d(step_type, expected_shape):
    """Exported PyramidUp and PyramidDown preserve (H, W, 1) shape matching the operators."""
    hw1 = np.full((12, 16, 1), 128, dtype=np.uint8)
    expected = OPERATOR_REGISTRY[step_type]({}).compute(hw1.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type=step_type, params={})])
    assert unsupported == []
    result = _run_exported_pipeline(code, hw1.copy())
    assert result.shape == expected_shape
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize("image", [np.full((17, 19), 137, np.uint8), np.full((17, 19, 3), 137, np.uint8)])
@pytest.mark.parametrize("mask_shape", ["IDEAL", "GAUSSIAN"])
def test_exported_high_pass_of_a_flat_odd_sized_image_is_black(image, mask_shape):
    params = {"filter_type": "HIGH_PASS", "shape": mask_shape, "cutoff": 5}
    expected = OPERATOR_REGISTRY["frequency_filter"](params).compute(image.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type="frequency_filter", params=params)])
    assert unsupported == []
    result = _run_exported_pipeline(code, image.copy())
    assert not result.any()
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize("step_type", ["filtering_erosion", "filtering_dilation"])
def test_exported_erosion_and_dilation_preserve_single_channel_3d(step_type):
    """Exported Erosion and Dilation preserve (H, W, 1) shape matching the operators."""
    hw1 = np.full((12, 16, 1), 128, dtype=np.uint8)
    expected = OPERATOR_REGISTRY[step_type]({}).compute(hw1.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type=step_type, params={})])
    assert unsupported == []
    result = _run_exported_pipeline(code, hw1.copy())
    assert result.shape == (12, 16, 1)
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize(
    "params",
    [
        {"translate_x": 4, "translate_y": 2},
        {"src_x1": 0, "src_y1": 0, "dst_x1": 2, "dst_y1": 3},
    ],
)
def test_exported_affine_preserves_single_channel_3d(params):
    """Exported AffineImage preserves (H, W, 1) shape matching the operator."""
    hw1 = np.full((16, 24, 1), 128, dtype=np.uint8)
    expected = OPERATOR_REGISTRY["geometric_affineimage"](params).compute(hw1.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type="geometric_affineimage", params=params)])
    assert unsupported == []
    result = _run_exported_pipeline(code, hw1.copy())
    assert result.shape == (16, 24, 1)
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize("flip_type", ["X", "Y", "Both"])
def test_exported_reflect_preserves_single_channel_3d(flip_type):
    """Exported ReflectImage preserves (H, W, 1) shape matching the operator."""
    hw1 = np.arange(12 * 16, dtype=np.uint8).reshape(12, 16, 1)
    params = {"type": flip_type}
    expected = OPERATOR_REGISTRY["geometric_reflectimage"](params).compute(hw1.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type="geometric_reflectimage", params=params)])
    assert unsupported == []
    result = _run_exported_pipeline(code, hw1.copy())
    assert result.shape == (12, 16, 1)
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize(
    "shape",
    [(200, 200), (200, 200, 1), (200, 200, 3), (200, 200, 4)],
)
@pytest.mark.parametrize(
    "params",
    [
        {"drawFaceBoxes": "TRUE", "rgbcolors_input": "#00ff00", "thickness": 2},
        {"drawFaceBoxes": True, "rgbcolors_input": "#0064ff", "thickness": 2},
        {"drawFaceBoxes": False, "rgbcolors_input": "#00ff00", "thickness": 2},
    ],
)
def test_exported_smile_detection_matches_operator(monkeypatch, shape, params):
    """Exported Smile Detection matches SmileDetection on gray, (H, W, 1), BGR, and BGRA inputs."""

    class _StubCascade:
        def __init__(self, path):
            self.is_smile = "smile" in path

        def empty(self):
            return False

        def detectMultiScale(self, image, **kwargs):
            if self.is_smile:
                return np.array([[0, 0, 40, 20]])
            return np.array([[40, 40, 100, 100]])

    def _forbid_equalize_hist(_image):
        raise AssertionError("equalizeHist should not be called by Smile Detection")

    monkeypatch.setattr(cv2, "CascadeClassifier", _StubCascade)
    monkeypatch.setattr(cv2, "equalizeHist", _forbid_equalize_hist)

    rng = np.random.default_rng(11)
    image = rng.integers(0, 256, size=shape, dtype=np.uint8)
    expected = OPERATOR_REGISTRY["detection_smiledetection"](params).compute(image.copy())

    code, unsupported = export_pipeline_to_python(
        [PipelineStep(type="detection_smiledetection", params=params)], "Smile Detection Test"
    )
    assert unsupported == []

    result = _run_exported_pipeline(code, image.copy())
    assert result.shape == expected.shape
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize(
    ("image", "expected"),
    [
        (
            np.array([[0, 257, 32896, 65535]], dtype=np.uint16),
            np.array([[0, 1, 128, 255]], dtype=np.uint8),
        ),
        (
            np.full((4, 6, 3), 65535, dtype=np.uint16),
            np.full((4, 6, 3), 255, dtype=np.uint8),
        ),
        (
            np.full((4, 6, 4), 65535, dtype=np.uint16),
            np.full((4, 6, 4), 255, dtype=np.uint8),
        ),
        (
            np.arange(16, dtype=np.uint8).reshape(4, 4),
            np.arange(16, dtype=np.uint8).reshape(4, 4),
        ),
    ],
)
def test_exported_process_image_scales_uint16_to_uint8(tmp_path, image, expected):
    """Exported process_image scales uint16 PNGs to uint8 without requiring numpy and leaves uint8 unchanged."""
    code, unsupported = export_pipeline_to_python([], "U16 Scale Test")
    assert unsupported == []
    assert "import numpy" not in code

    inp = tmp_path / "in.png"
    out = tmp_path / "out.png"
    cv2.imwrite(str(inp), image)

    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    namespace["process_image"](str(inp), str(out))

    result = cv2.imread(str(out), cv2.IMREAD_UNCHANGED)
    assert result.dtype == expected.dtype
    assert result.shape == expected.shape
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize(
    "step_type",
    ["thresholding_adaptivethreshold", "imageconversions_bgrtohsv", "filtering_bilateral"],
)
def test_exported_process_image_matches_app_on_uint16_png(tmp_path, step_type):
    """Exported scripts run uint8-only operators on 16-bit PNGs without crashing."""
    import base64

    from app.utils.image import decode_base64_image

    image = np.linspace(0, 65535, 40 * 40 * 3, dtype=np.uint16).reshape(40, 40, 3)
    inp = tmp_path / "in16.png"
    out = tmp_path / "out.png"
    cv2.imwrite(str(inp), image)

    decoded = decode_base64_image(base64.b64encode(inp.read_bytes()).decode())
    expected = OPERATOR_REGISTRY[step_type]({}).compute(decoded)

    code, unsupported = export_pipeline_to_python([PipelineStep(type=step_type, params={})], "U16 Op Test")
    assert unsupported == []

    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    namespace["process_image"](str(inp), str(out))

    result = cv2.imread(str(out), cv2.IMREAD_UNCHANGED)
    assert result.dtype == expected.dtype
    assert result.shape == expected.shape
    np.testing.assert_array_equal(result, expected)


def test_templates_use_shared_safe_param_helpers():
    from app.services.python_exporter import templates
    from app.utils import params

    assert templates.safe_float is params.safe_float
    assert templates.safe_int is params.safe_int
    assert templates.safe_bool is params.safe_bool
    assert templates.safe_int("3.0", 5) == 3
    assert templates.safe_float(True, 5.0) == 5.0
    assert templates.safe_bool("unknown", default=True) is True


@pytest.mark.parametrize(
    "image",
    [np.full((12, 16, 1), 128, dtype=np.uint8), _bgra_image()],
    ids=["hw1", "bgra"],
)
def test_exported_transformation_laplacian_matches_operator(image):
    """Exported transformation_laplacian preserves (H, W, 1) dims and BGRA alpha."""
    params = {"ksize": 3, "ddepth": -1}
    expected = OPERATOR_REGISTRY["transformation_laplacian"](params).compute(image.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type="transformation_laplacian", params=params)])
    assert unsupported == []
    result = _run_exported_pipeline(code, image.copy())
    assert result.shape == expected.shape
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize(
    "image",
    [np.full((12, 16, 1), 128, dtype=np.uint8), _bgra_image()],
    ids=["hw1", "bgra"],
)
def test_exported_apply_threshold_matches_operator(image):
    """Exported ApplyThreshold preserves (H, W, 1) dims and BGRA alpha."""
    params = {"thresholdValue": 127, "maxValue": 255}
    expected = OPERATOR_REGISTRY["thresholding_applythreshold"](params).compute(image.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type="thresholding_applythreshold", params=params)])
    assert unsupported == []
    result = _run_exported_pipeline(code, image.copy())
    assert result.shape == expected.shape
    np.testing.assert_array_equal(result, expected)


def test_exported_clahe_preserves_single_channel_3d():
    """Exported ClaheImage preserves (H, W, 1) shape matching the operator."""
    hw1 = np.full((16, 24, 1), 128, dtype=np.uint8)
    params = {"clipLimit": 2.0, "tileGridSizeX": 8, "tileGridSizeY": 8}
    expected = OPERATOR_REGISTRY["imageconversions_clahe"](params).compute(hw1.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type="imageconversions_clahe", params=params)])
    assert unsupported == []
    result = _run_exported_pipeline(code, hw1.copy())
    assert result.shape == (16, 24, 1)
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize(
    "params",
    [
        {"fx": 0.0, "fy": 1.0},
        {"fx": 1.0, "fy": 0.0},
        {"fx": -1.0, "fy": 1.0},
        {"fx": 1.0, "fy": -0.5},
    ],
)
def test_exported_scale_image_rejects_nonpositive_factors(params):
    """ScaleImage.compute rejects these, so the export must not emit a 1-pixel resize instead."""
    image = np.full((24, 24, 3), 128, dtype=np.uint8)
    with pytest.raises(ValueError):
        OPERATOR_REGISTRY["geometric_scaleimage"](params).compute(image.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type="geometric_scaleimage", params=params)])
    assert unsupported == ["geometric_scaleimage"]
    assert "cv2.resize" not in code


@pytest.mark.parametrize(
    ("params", "size"),
    [
        ({"fx": 0.01, "fy": 0.01}, (1080, 1920)),
        ({"fx": 1.5, "fy": 0.7}, (24, 24)),
        ({"fx": 0.01}, (24, 24)),
        ({"fy": 0.01}, (24, 24)),
    ],
)
def test_exported_scale_image_matches_the_operator(params, size):
    """The exported script must pick the same output size as ScaleImage, including the 1-pixel floor."""
    image = np.full((*size, 3), 128, dtype=np.uint8)
    expected = OPERATOR_REGISTRY["geometric_scaleimage"](params).compute(image.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type="geometric_scaleimage", params=params)])
    assert unsupported == []
    result = _run_exported_pipeline(code, image.copy())
    assert result.shape == expected.shape
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize(
    "op_type",
    [
        "drawingoperations_drawline",
        "drawingoperations_drawarrowline",
        "drawingoperations_drawcircle",
        "drawingoperations_drawellipse",
        "drawingoperations_drawrectangle",
    ],
)
def test_exported_drawing_clamps_thickness_to_opencv_limit(op_type):
    image = np.full((60, 60, 3), 200, dtype=np.uint8)
    results = []
    for thickness in (40000, 32767):
        code, unsupported = export_pipeline_to_python([PipelineStep(type=op_type, params={"thickness": thickness})])
        assert unsupported == []
        results.append(_run_exported_pipeline(code, image))
    np.testing.assert_array_equal(results[0], results[1])


def test_exported_add_weighted_preserves_single_channel_3d():
    """Exported arithmetic_addweighted preserves (H, W, 1) dims matching the app."""
    hw1 = np.full((12, 16, 1), 100, dtype=np.uint8)
    params = {"alpha": 0.6, "beta": 0.4, "gamma": 10.0}

    expected = OPERATOR_REGISTRY["arithmetic_addweighted"](params).compute(hw1.copy())
    assert expected.shape == (12, 16, 1)

    code, unsupported = export_pipeline_to_python([PipelineStep(type="arithmetic_addweighted", params=params)])
    assert unsupported == []

    result = _run_exported_pipeline(code, hw1.copy())
    assert result.shape == (12, 16, 1)
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize(
    ("left_steps", "right_steps", "expected_shape"),
    [
        ([], [], (12, 16, 1)),
        ([], [PipelineStep(type="imageconversions_grayimage", params={})], (12, 16, 1)),
        ([PipelineStep(type="imageconversions_grayimage", params={})], [], (12, 16)),
    ],
)
def test_exported_macro_blend_preserves_single_channel_3d(left_steps, right_steps, expected_shape):
    """Exported macro_blend matches the app on single-channel 3-D inputs across branch layouts."""
    from app.services.pipeline_executor import execute_pipeline_array

    hw1 = np.full((12, 16, 1), 100, dtype=np.uint8)
    step = PipelineStep(
        type="macro_blend",
        params={"alpha": 0.6, "beta": 0.4, "gamma": 0.0},
        branches={"left": left_steps, "right": right_steps},
    )

    expected = execute_pipeline_array(hw1.copy(), [step])
    assert expected.shape == expected_shape

    code, unsupported = export_pipeline_to_python([step])
    assert unsupported == []

    result = _run_exported_pipeline(code, hw1.copy())
    assert result.shape == expected.shape
    np.testing.assert_array_equal(result, expected)


# Random output: the app and an exported script cannot match pixel for pixel.
RANDOM_OPERATORS = {"augmentation_cutout", "augmentation_gaussiannoise", "augmentation_saltpeppernoise"}
# The block always sends these fields; without them the operator and its template fall back to different defaults.
BLOCK_PARAMS = {
    "blurring_applymedianblur": {"kernelSize": 5},
    "geometric_resizeimage": {"width": 640, "height": 480},
}
PARITY_IMAGES = {
    "bgr": lambda: _bgra_image()[:, :, :3].copy(),
    "gray": _gray_image,
    "bgra": _bgra_image,
}


# These also need the request's second image; they have their own parity test below.
SECOND_IMAGE_OPERATORS = {name for name, operator in OPERATOR_REGISTRY.items() if operator.uses_second_image}
# Template matching needs a template smaller than the image, so it has its own parity test below
TEMPLATE_MATCHING = "detection_templatematch"


@pytest.mark.parametrize("kind", PARITY_IMAGES)
@pytest.mark.parametrize("op_type", sorted(set(OPERATOR_REGISTRY) - RANDOM_OPERATORS - SECOND_IMAGE_OPERATORS))
def test_every_exported_operator_matches_the_app(op_type, kind):
    """Every exportable operator's script must reproduce the app's output exactly (#698)."""
    params = BLOCK_PARAMS.get(op_type, {})
    code, unsupported = export_pipeline_to_python([PipelineStep(type=op_type, params=params)])
    assert unsupported == []
    image = PARITY_IMAGES[kind]()
    expected = OPERATOR_REGISTRY[op_type](dict(params)).compute(image.copy())

    result = _run_exported_pipeline(code, image.copy())

    assert result.shape == expected.shape
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize("second_kind", [*PARITY_IMAGES, "bigger"])
@pytest.mark.parametrize("kind", PARITY_IMAGES)
@pytest.mark.parametrize("op_type", sorted(SECOND_IMAGE_OPERATORS - {TEMPLATE_MATCHING}))
def test_every_second_image_operator_matches_the_app(op_type, kind, second_kind):
    """The exported script matches the app for every pair of first and second image kinds."""
    code, unsupported = export_pipeline_to_python([PipelineStep(type=op_type)])
    assert unsupported == []
    image = PARITY_IMAGES[kind]()
    if second_kind == "bigger":
        second = cv2.resize(np.rot90(_bgra_image()[:, :, :3]).copy(), (40, 32))
    else:
        second = np.rot90(PARITY_IMAGES[second_kind]()).copy()
    expected = OPERATOR_REGISTRY[op_type]({"second_image": second.copy()}).compute(image.copy())

    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    result = namespace["run_pipeline"](image.copy(), second.copy())

    assert result.shape == expected.shape
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize("piece", ["found", "not_found"])
@pytest.mark.parametrize("template_kind", PARITY_IMAGES)
@pytest.mark.parametrize("kind", PARITY_IMAGES)
def test_template_matching_export_matches_the_app(kind, template_kind, piece):
    """The exported script boxes the same place as the app, or leaves the image alone like it."""
    params = {"threshold": 0.9, "rgbcolors_input": "#ff0000", "thickness": 1}
    code, unsupported = export_pipeline_to_python([PipelineStep(type=TEMPLATE_MATCHING, params=params)])
    assert unsupported == []
    image = PARITY_IMAGES[kind]()
    # A piece of the image is found; a piece of the rotated image is not
    source = PARITY_IMAGES[template_kind]()
    template = (source if piece == "found" else np.rot90(source))[4:14, 2:16].copy()
    expected = OPERATOR_REGISTRY[TEMPLATE_MATCHING]({**params, "second_image": template.copy()}).compute(image.copy())

    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    result = namespace["run_pipeline"](image.copy(), template.copy())

    assert result.shape == expected.shape
    np.testing.assert_array_equal(result, expected)
