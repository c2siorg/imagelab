"""Pipeline Python Exporter generator.

Generates standalone, runnable Python OpenCV scripts from ImageLab pipelines
and graphs, supporting all registered operators and macro control flow.
"""

import re
from typing import Any

from sqlmodel import Session

from app.models.graph import PipelineGraph
from app.models.pipeline import PipelineStep
from app.operators.registry import get_operator, resolve_operator_name
from app.services.graph_engine import _coerce_graph, compile_graph
from app.services.python_exporter.templates import (
    OPERATOR_TEMPLATES,
    safe_float,
)

NOOP_TYPES = {
    "basic_readimage",
    "basic_writeimage",
    "macro_input",
    "macro_output",
    "border_each_side",
}

OPERATOR_NAMES: dict[str, str] = {
    "imageconversions_grayimage": "Convert to Grayscale",
    "imageconversions_bgrtohsv": "Convert BGR to HSV",
    "imageconversions_hsvtobgr": "Convert HSV to BGR",
    "imageconversions_bgrtolab": "Convert BGR to Lab",
    "imageconversions_labtobgr": "Convert Lab to BGR",
    "imageconversions_bgrtoycrcb": "Convert BGR to YCrCb",
    "imageconversions_ycrcbtobgr": "Convert YCrCb to BGR",
    "imageconversions_invertimage": "Invert Image",
    "imageconversions_brightnessandcontrast": "Brightness and Contrast",
    "imageconversions_gammacorrection": "Gamma Correction",
    "imageconversions_histogramequalization": "Histogram Equalization",
    "imageconversions_clahe": "CLAHE (Contrast Limited Adaptive Histogram Equalization)",
    "imageconversions_channelsplit": "Channel Split",
    "imageconversions_colormaps": "Apply Colormap",
    "imageconversions_colortobinary": "Color to Binary",
    "imageconversions_graytobinary": "Grayscale to Binary",
    "imageconversions_bitplaneslicing": "Bit-Plane Slicing",
    "imageconversions_whitebalance": "White Balance",
    "blurring_applyblur": "Averaging Blur",
    "blurring_applygaussianblur": "Gaussian Blur",
    "blurring_applymedianblur": "Median Blur",
    "blurring_stackblur": "Stack Blur",
    "filtering_boxfilter": "Box Filter",
    "filtering_bilateral": "Bilateral Filter",
    "filtering_cannyedge": "Canny Edge Detection",
    "filtering_houghlines": "Hough Line Transform",
    "filtering_houghcircles": "Hough Circle Transform",
    "filtering_nlmdenoising": "Non-Local Means Denoising",
    "filtering_edgepreserving": "Edge-Preserving Filter",
    "filtering_emboss": "Emboss Filter",
    "filtering_highpass": "High-Pass Filter",
    "filtering_lsd": "Line Segment Detector",
    "filtering_sharpen": "Sharpen Filter",
    "filtering_stylization": "Non-Photorealistic Stylization",
    "filtering_unsharpmask": "Unsharp Masking",
    "filtering_pyramiddown": "Pyramid Down",
    "filtering_pyramidup": "Pyramid Up",
    "filtering_erosion": "Erosion",
    "filtering_dilation": "Dilation",
    "filtering_morphological": "Morphological Operations",
    "filtering_gaborfilter": "Gabor Filter",
    "filtering_contourdetection": "Contour Detection",
    "geometric_resizeimage": "Resize Image",
    "geometric_scaleimage": "Scale Image",
    "geometric_rotateimage": "Rotate Image",
    "geometric_reflectimage": "Flip / Reflect Image",
    "geometric_affineimage": "Affine Transformation",
    "geometric_perspectivetransform": "Perspective Transformation",
    "geometric_shear": "Shear Transform",
    "geometric_cropimage": "Crop Image",
    "drawingoperations_gridoverlay": "Grid & Crosshair Overlay",
    "thresholding_applythreshold": "Simple Threshold",
    "thresholding_adaptivethreshold": "Adaptive Threshold",
    "thresholding_inrange": "In-Range Color Mask",
    "thresholding_otsuthreshold": "Otsu Threshold",
    "thresholding_percentile": "Percentile Threshold",
    "thresholding_applyborders": "Apply Borders",
    "sobelderivatives_soblederivate": "Sobel Derivative",
    "sobelderivatives_scharrderivate": "Scharr Derivative",
    "sobelderivatives_prewittoperator": "Prewitt Operator",
    "sobelderivatives_robertsoperator": "Roberts Cross Operator",
    "transformation_convexhull": "Convex Hull & Defect Analysis",
    "transformation_distance": "Distance Transform",
    "transformation_laplacian": "Laplacian Filter",
    "transformation_minenclosing": "Minimum Enclosing Geometries",
    "transformation_skeletonization": "Morphological Skeletonization",
    "laplacian": "Laplacian Filter",
    "segmentation_kmeans": "K-Means Color Segmentation",
    "segmentation_meanshift": "Mean Shift Segmentation",
    "segmentation_watershed": "Watershed Segmentation",
    "segmentation_connectedcomponents": "Connected Components Labeling",
    "segmentation_grabcut": "GrabCut Foreground Extraction",
    "frequency_dftspectrum": "DFT Magnitude Spectrum",
    "frequency_filter": "Frequency Filter",
    "restoration_dehaze": "Dehaze",
    "restoration_shadowhighlight": "Shadow / Highlight",
    "augmentation_cutout": "Cutout Augmentation",
    "augmentation_lensdistortion": "Lens Distortion",
    "augmentation_posterize": "Posterize & Solarize",
    "augmentation_gaussiannoise": "Gaussian Noise",
    "augmentation_motionblur": "Motion Blur",
    "augmentation_saltpeppernoise": "Salt & Pepper Noise",
    "augmentation_sepiafilter": "Sepia Filter",
    "augmentation_vignette": "Vignette Filter",
    "detection_blobdetection": "Simple Blob Detection",
    "detection_cornerdetection": "Corner Detection (Shi-Tomasi / Harris)",
    "detection_orb": "ORB Feature Detection",
    "detection_eyedetection": "Eye Detection (Haar Cascade)",
    "detection_smiledetection": "Smile Detection (Haar Cascade)",
    "detection_facedetection": "Face Detection (Haar Cascade)",
    "detection_templatematch": "Template Matching",
    "arithmetic_addweighted": "Blend / Add Weighted",
    "arithmetic_difference": "Difference with Second Image",
    "macro_blend": "Blend Branches",
    "macro_if_else": "Conditional Branch",
}


def slugify_filename(pipeline_name: str) -> str:
    """Sanitize pipeline name into a safe, valid .py filename."""
    name_for_slug = (pipeline_name or "pipeline").strip()
    if name_for_slug.lower().endswith(".py"):
        name_for_slug = name_for_slug[:-3]
    script_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", name_for_slug.lower()).strip("_")
    return f"{script_slug or 'pipeline'}.py"


def _sanitize_single_line(text: Any, max_len: int = 120) -> str:
    """Strip newlines and control characters from text so it can safely sit on a single comment line."""
    s = str(text or "")
    s = re.sub(r"[\r\n\x00-\x1f\x7f-\x9f]", " ", s)
    s = " ".join(s.split())
    if len(s) > max_len:
        s = s[:max_len] + "..."
    return s


def _sanitize_step_type(step_type: str) -> str:
    """Allow only safe identifier characters in operator types to prevent comment break-outs."""
    clean = re.sub(r"[^a-zA-Z0-9_.-]", "_", str(step_type or ""))
    return clean[:80] or "unknown_operator"


def _sanitize_docstring(text: str) -> str:
    """Sanitize text inside module docstrings against triple-quotes and control characters."""
    s = re.sub(r"[\r\n\x00-\x1f\x7f-\x9f]", " ", str(text or ""))
    s = s.replace('"""', r"\"\"\"").replace("'''", r"\'\'\'")
    return " ".join(s.split())


def _format_operator_name(step_type: str) -> str:
    safe_type = _sanitize_step_type(step_type)
    name = OPERATOR_NAMES.get(step_type)
    if name:
        return f"{name} ({safe_type})"
    clean = safe_type.replace("_", " ").title()
    return f"{clean} ({safe_type})"


def _coerce_step(raw: PipelineStep | dict[str, Any]) -> PipelineStep:
    if isinstance(raw, PipelineStep):
        return raw
    return PipelineStep(
        type=raw.get("type") or raw.get("op") or "",
        block_id=raw.get("block_id") or raw.get("id"),
        params=raw.get("params", {}),
        branches=raw.get("branches", {}),
        macro_stack=raw.get("macro_stack", []),
    )


def _emit_steps(
    steps: list[PipelineStep],
    var_name: str = "image",
    indent_level: int = 1,
    var_counter: int = 0,
) -> tuple[list[str], bool, list[str], int]:
    """Recursively emits python code lines for a list of steps.

    Returns:
        (lines, needs_numpy, unsupported_operators, updated_var_counter)
    """
    indent = "    " * indent_level
    lines: list[str] = []
    needs_numpy = False
    unsupported_ops: list[str] = []

    for idx, raw_step in enumerate(steps, 1):
        step = _coerce_step(raw_step)
        step_type = resolve_operator_name(step.type)

        if not step_type:
            continue

        if step_type in NOOP_TYPES:
            display_name = _format_operator_name(step_type)
            lines.append(f"{indent}# Step {idx}: {display_name} (handled by I/O)")
            continue

        # Control flow: macro_blend
        if step_type == "macro_blend":
            var_counter += 1
            blend_id = var_counter
            branches = dict(step.branches)
            if "op1_branch" in step.params and "left" not in branches:
                branches["left"] = step.params["op1_branch"]
            if "op2_branch" in step.params and "right" not in branches:
                branches["right"] = step.params["op2_branch"]

            alpha = safe_float(step.params.get("alpha", 0.5), 0.5)
            beta = safe_float(step.params.get("beta", 1.0 - alpha), 1.0 - alpha)
            gamma = safe_float(step.params.get("gamma", 0.0), 0.0)

            left_steps = [_coerce_step(s) for s in branches.get("left", [])]
            right_steps = [_coerce_step(s) for s in branches.get("right", [])]

            left_var = f"_branch_left_{blend_id}"
            right_var = f"_branch_right_{blend_id}"
            left_ch = f"_ch_left_{blend_id}"
            right_ch = f"_ch_right_{blend_id}"

            lines.append(f"{indent}# Step {idx}: Blend Branches (alpha={alpha}, beta={beta}, gamma={gamma})")
            lines.append(f"{indent}{left_var} = {var_name}.copy()")
            left_lines, left_np, left_unsupported, var_counter = _emit_steps(
                left_steps, var_name=left_var, indent_level=indent_level, var_counter=var_counter
            )
            lines.extend(left_lines)

            lines.append(f"{indent}{right_var} = {var_name}.copy()")
            right_lines, right_np, right_unsupported, var_counter = _emit_steps(
                right_steps, var_name=right_var, indent_level=indent_level, var_counter=var_counter
            )
            lines.extend(right_lines)

            needs_numpy = needs_numpy or left_np or right_np
            unsupported_ops.extend(left_unsupported)
            unsupported_ops.extend(right_unsupported)

            lines.extend(
                [
                    f"{indent}if {right_var}.shape[:2] != {left_var}.shape[:2]:",
                    f"{indent}    {right_var} = cv2.resize(",
                    f"{indent}        {right_var},",
                    f"{indent}        ({left_var}.shape[1], {left_var}.shape[0]),",
                    f"{indent}        interpolation=cv2.INTER_AREA,",
                    f"{indent}    )",
                    f"{indent}_left_singleton = {left_var}.ndim == 3 and {left_var}.shape[2] == 1",
                    f"{indent}{left_ch} = 1 if {left_var}.ndim == 2 else {left_var}.shape[2]",
                    f"{indent}{right_ch} = 1 if {right_var}.ndim == 2 else {right_var}.shape[2]",
                    f"{indent}if {left_ch} != {right_ch}:",
                    f"{indent}    # Promote the branch with fewer channels so colour or alpha is kept",
                    f"{indent}    _codes = {{",
                    f"{indent}        (1, 3): cv2.COLOR_GRAY2BGR,",
                    f"{indent}        (1, 4): cv2.COLOR_GRAY2BGRA,",
                    f"{indent}        (3, 4): cv2.COLOR_BGR2BGRA,",
                    f"{indent}    }}",
                    f"{indent}    if {left_ch} < {right_ch}:",
                    f"{indent}        {left_var} = cv2.cvtColor({left_var}, _codes[({left_ch}, {right_ch})])",
                    f"{indent}    else:",
                    f"{indent}        {right_var} = cv2.cvtColor({right_var}, _codes[({right_ch}, {left_ch})])",
                    f"{indent}if {right_var}.dtype != {left_var}.dtype:",
                    f"{indent}    {right_var} = {right_var}.astype({left_var}.dtype)",
                    f"{indent}{var_name} = cv2.addWeighted({left_var}, {alpha}, {right_var}, {beta}, {gamma})",
                    f"{indent}if _left_singleton and {var_name}.ndim == 2:",
                    f"{indent}    {var_name} = {var_name}[..., None]",
                ]
            )
            continue

        # Control flow: macro_if_else
        if step_type == "macro_if_else":
            branches = dict(step.branches)
            if "if_branch" in step.params and "then" not in branches:
                branches["then"] = step.params["if_branch"]
            if "else_branch" in step.params and "else" not in branches:
                branches["else"] = step.params["else_branch"]

            metric_name = str(
                step.params.get("metric") or step.params.get("condition_metric") or "mean_brightness"
            ).lower()
            comparator_raw = str(step.params.get("comparator") or step.params.get("operator") or ">").strip()
            if comparator_raw == "=":
                comparator = "=="
            elif comparator_raw in {">", "<", ">=", "<=", "==", "!="}:
                comparator = comparator_raw
            else:
                comparator = ">"
            threshold = safe_float(step.params.get("threshold", 0.0), 0.0)

            gray_line = None
            if metric_name == "width":
                val_expr = f"float({var_name}.shape[1])"
            elif metric_name == "height":
                val_expr = f"float({var_name}.shape[0])"
            else:
                # mean_brightness: cv2.mean on a color image would only give the blue channel here.
                is_gray = f"{var_name}.ndim == 2 or {var_name}.shape[2] == 1"
                gray_line = f"_gray = {var_name} if {is_gray} else cv2.cvtColor({var_name}, cv2.COLOR_BGR2GRAY)"
                val_expr = "float(cv2.mean(_gray)[0])"

            cond_expr = f"{val_expr} {comparator} {threshold}"

            then_steps = [_coerce_step(s) for s in branches.get("then", [])]
            else_steps = [_coerce_step(s) for s in branches.get("else", [])]

            lines.append(f"{indent}# Step {idx}: Conditional Branch ({metric_name} {comparator} {threshold})")
            if gray_line:
                lines.append(f"{indent}{gray_line}")
            lines.append(f"{indent}if {cond_expr}:")

            then_lines, then_np, then_unsupported, var_counter = _emit_steps(
                then_steps, var_name=var_name, indent_level=indent_level + 1, var_counter=var_counter
            )
            if then_lines:
                lines.extend(then_lines)
            else:
                lines.append(f"{indent}    pass")

            lines.append(f"{indent}else:")
            else_lines, else_np, else_unsupported, var_counter = _emit_steps(
                else_steps, var_name=var_name, indent_level=indent_level + 1, var_counter=var_counter
            )
            if else_lines:
                lines.extend(else_lines)
            else:
                lines.append(f"{indent}    pass")

            needs_numpy = needs_numpy or then_np or else_np
            unsupported_ops.extend(then_unsupported)
            unsupported_ops.extend(else_unsupported)
            continue

        # Regular operator step
        template_fn = OPERATOR_TEMPLATES.get(step_type)
        if template_fn is None:
            safe_type = _sanitize_step_type(step_type)
            unsupported_ops.append(safe_type)
            lines.append(f"{indent}# Step {idx}: Unsupported operator '{safe_type}' (skipped)")
            lines.append(
                f"{indent}warnings.warn("
                f"\"Step {idx}: Operator '{safe_type}' is not supported in exported script and was skipped.\", "
                f"RuntimeWarning,"
                f")"
            )
            continue

        try:
            code_lines, req_np = template_fn(step.params, var_name)
            if req_np:
                needs_numpy = True
            display_title = _format_operator_name(step_type)
            lines.append(f"{indent}# Step {idx}: {display_title}")
            for cl in code_lines:
                lines.append(f"{indent}{cl}")
        except Exception as err:
            safe_type = _sanitize_step_type(step_type)
            safe_err = _sanitize_single_line(err, max_len=100)
            unsupported_ops.append(safe_type)
            lines.append(f"{indent}# Step {idx}: Error generating '{safe_type}': {safe_err}")
            lines.append(
                f"{indent}warnings.warn("
                f"\"Step {idx}: Failed generating code for '{safe_type}' and was skipped.\", "
                f"RuntimeWarning,"
                f")"
            )

    return lines, needs_numpy, unsupported_ops, var_counter


def _uses_second_image(steps: list) -> bool:
    """True when a step, or a step inside a control-flow branch, needs the second image."""
    for raw_step in steps:
        step = _coerce_step(raw_step)
        operator_cls = get_operator(resolve_operator_name(step.type) or "")
        if operator_cls is not None and operator_cls.uses_second_image:
            return True
        nested = [*step.branches.values()]
        nested += [step.params.get(key) for key in ("op1_branch", "op2_branch", "if_branch", "else_branch")]
        if any(isinstance(branch, list) and _uses_second_image(branch) for branch in nested):
            return True
    return False


def get_unsupported_operators(steps: list[PipelineStep]) -> list[str]:
    """Return list of any operator types in steps or control flow branches not supported."""
    _, _, unsupported, _ = _emit_steps(steps)
    return sorted(list(set(unsupported)))


def export_pipeline_to_python(
    steps: list[PipelineStep],
    pipeline_name: str = "ImageLab Pipeline",
    input_default: str = "input.jpg",
    output_default: str = "output.jpg",
) -> tuple[str, list[str]]:
    """Export pipeline steps to a runnable Python OpenCV script.

    Returns:
        (python_code, unsupported_operators_list)
    """
    body_lines, needs_numpy, unsupported_ops, _ = _emit_steps(steps, var_name="image", indent_level=1)
    unique_unsupported = sorted(list(set(unsupported_ops)))
    uses_second = _uses_second_image(steps)

    script_filename = slugify_filename(pipeline_name)
    clean_pipeline_name = _sanitize_docstring(pipeline_name)
    doc_input = _sanitize_docstring(input_default)
    doc_output = _sanitize_docstring(output_default)

    second_usage = " --second second.jpg" if uses_second else ""
    header_doc = f'''"""Image processing pipeline generated by ImageLab.

Pipeline: {clean_pipeline_name}
Total Steps: {len(steps)}

Usage:
    python {script_filename} --input {doc_input} --output {doc_output}{second_usage}
"""'''

    imports = ["import argparse", "import os", "import struct", "import sys", "import warnings", "", "import cv2"]
    if needs_numpy:
        imports.append("import numpy as np")
    imports_str = "\n".join(imports)

    run_pipeline_header = (
        "def run_pipeline(image: np.ndarray) -> np.ndarray:" if needs_numpy else "def run_pipeline(image):"
    )
    if uses_second:
        run_pipeline_header = (
            "def run_pipeline(image: np.ndarray, second_image: np.ndarray | None = None) -> np.ndarray:"
        )
    run_pipeline_doc = '    """Execute the image processing pipeline."""'

    if body_lines:
        pipeline_code_body = "\n".join(body_lines)
        pipeline_func = f"{run_pipeline_header}\n{run_pipeline_doc}\n{pipeline_code_body}\n    return image"
    else:
        pipeline_func = f"{run_pipeline_header}\n{run_pipeline_doc}\n    return image"

    process_func = '''def exif_orientation(exif: bytes) -> int:
    """Return the orientation tag (1-8) from an EXIF block, or 1 if it has none."""
    if exif[:6] == b"Exif\\x00\\x00":
        exif = exif[6:]
    order = {b"II": "<", b"MM": ">"}.get(exif[:2])
    if order is None:
        return 1
    try:
        (offset,) = struct.unpack_from(order + "I", exif, 4)
        (count,) = struct.unpack_from(order + "H", exif, offset)
        for i in range(count):
            tag, _, _, value = struct.unpack_from(order + "HHIH", exif, offset + 2 + 12 * i)
            if tag == 0x0112:
                return value if 1 <= value <= 8 else 1
    except struct.error:
        pass
    return 1


def apply_exif_orientation(image, orientation: int):
    """Turn a stored image the way a viewer shows it for the given EXIF orientation."""
    if orientation >= 5:
        image = cv2.transpose(image)
    flip_code = {2: 1, 3: -1, 4: 0, 6: 1, 7: -1, 8: 0}.get(orientation)
    return image if flip_code is None else cv2.flip(image, flip_code)


def process_image(input_path: str, output_path: str) -> None:
    """Load image from disk, process it, and save the result."""
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input image not found: {input_path}")

    # IMREAD_UNCHANGED ignores the EXIF orientation tag. JPEG has no alpha channel,
    # so for JPEG these flags keep the same pixels and also apply the rotation.
    is_jpeg = input_path.lower().endswith((".jpg", ".jpeg"))
    flags = cv2.IMREAD_ANYCOLOR | cv2.IMREAD_ANYDEPTH if is_jpeg else cv2.IMREAD_UNCHANGED
    if input_path.lower().endswith(".png") and hasattr(cv2, "imreadWithMetadata"):
        # Browsers also apply the EXIF orientation of a PNG, so read it and rotate here.
        image, types, metadata = cv2.imreadWithMetadata(input_path, flags=flags)
        for kind, block in zip(list(types), metadata, strict=True):
            if image is not None and kind == cv2.IMAGE_METADATA_EXIF:
                image = apply_exif_orientation(image, exif_orientation(block.tobytes()))
    else:
        image = cv2.imread(input_path, flags)
    if image is None:
        raise ValueError(f"Failed to read image from: {input_path}")
    # Scale 16-bit values (0-65535) down to 8-bit to match decode_base64_image.
    if image.dtype.name == "uint16":
        image = cv2.convertScaleAbs(image, alpha=1 / 257)

    result = run_pipeline(image)

    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    success = cv2.imwrite(output_path, result)
    if not success:
        raise IOError(f"Failed to write output image to: {output_path}")
    print(f"Successfully processed image and saved to: {output_path}")'''

    main_func = f"""def main() -> None:
    parser = argparse.ArgumentParser(description={repr(f"{clean_pipeline_name} (ImageLab exported script)")})
    parser.add_argument(
        "-i", "--input", default={repr(input_default)}, help={repr(f"Path to input image (default: {doc_input})")}
    )
    parser.add_argument(
        "-o", "--output", default={repr(output_default)}, help={repr(f"Path to output image (default: {doc_output})")}
    )
    args = parser.parse_args()

    process_image(args.input, args.output)


if __name__ == "__main__":
    main()
"""

    if uses_second:
        process_func, main_func = _with_second_input(process_func, main_func)

    full_code = f"{header_doc}\n{imports_str}\n\n\n{pipeline_func}\n\n\n{process_func}\n\n\n{main_func}"
    return full_code, unique_unsupported


_READ_START = "    if not os.path.exists(input_path):\n"
_READ_END = "        image = cv2.convertScaleAbs(image, alpha=1 / 257)\n"


def _with_second_input(process_func: str, main_func: str) -> tuple[str, str]:
    """Turn the script's image reading into read_image(path) and add an optional --second image."""
    start = process_func.index(_READ_START)
    end = process_func.index(_READ_END) + len(_READ_END)
    reading = process_func[start:end].replace("input_path", "path")
    read_func = (
        "def read_image(path: str) -> np.ndarray:\n"
        '    """Load an image from disk the way ImageLab decodes an upload."""\n'
        f"{reading}    return image\n\n\n"
    )
    process_func = (
        process_func[:start]
        + "    image = read_image(input_path)\n"
        + "    second_image = read_image(second_path) if second_path else None\n"
        + process_func[end:]
    )
    process_func = process_func.replace(
        "def process_image(input_path: str, output_path: str) -> None:",
        f"{read_func}def process_image(input_path: str, output_path: str, second_path: str | None = None) -> None:",
    ).replace("    result = run_pipeline(image)\n", "    result = run_pipeline(image, second_image)\n")
    main_func = main_func.replace(
        "    args = parser.parse_args()\n\n    process_image(args.input, args.output)\n",
        "    parser.add_argument(\n"
        '        "-s", "--second", default=None, help="Path to the second image, for blocks that use two images"\n'
        "    )\n"
        "    args = parser.parse_args()\n\n    process_image(args.input, args.output, args.second)\n",
    )
    return process_func, main_func


def export_graph_to_python(
    graph: PipelineGraph | dict[str, Any],
    session: Session | None = None,
    input_channels: int = 3,
    pipeline_name: str = "ImageLab Pipeline",
    input_default: str = "input.jpg",
    output_default: str = "output.jpg",
) -> tuple[str, list[str]]:
    """Compile graph to steps, then export to runnable Python script."""
    if isinstance(graph, dict):
        graph = _coerce_graph(graph)
    steps = compile_graph(graph, session=session, input_channels=input_channels)
    return export_pipeline_to_python(
        steps=steps,
        pipeline_name=pipeline_name,
        input_default=input_default,
        output_default=output_default,
    )
