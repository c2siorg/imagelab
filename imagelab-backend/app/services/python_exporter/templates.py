"""Operator code generation templates for ImageLab Python exporter.

Each template takes `params: dict` and returns a tuple:
(lines_of_code: list[str], needs_numpy: bool)
"""

from collections.abc import Callable

import cv2

from app.operators.blurring.validation import MEDIAN_MAX_KERNEL_SIZE
from app.operators.drawing import MAX_THICKNESS
from app.utils.color import hex_to_bgr
from app.utils.params import safe_bool, safe_float, safe_int

# Map interpolation strings to OpenCV constants
INTERPOLATION_MAP = {
    "NEAREST": "cv2.INTER_NEAREST",
    "LINEAR": "cv2.INTER_LINEAR",
    "CUBIC": "cv2.INTER_CUBIC",
    "AREA": "cv2.INTER_AREA",
    "LANCZOS4": "cv2.INTER_LANCZOS4",
}

# Flip code map
FLIP_MAP = {
    "X": 0,  # Vertical flip (around x-axis)
    "Y": 1,  # Horizontal flip (around y-axis)
    "Both": -1,  # Both axes (same value the block and ReflectImage use)
}

BORDER_TYPE_MAP = {
    "CONSTANT": "cv2.BORDER_CONSTANT",
    "REPLICATE": "cv2.BORDER_REPLICATE",
    # ApplyBorders maps the block's "REFLECT" to BORDER_REFLECT_101, so the script must too.
    "REFLECT": "cv2.BORDER_REFLECT_101",
    "WRAP": "cv2.BORDER_WRAP",
    "REFLECT_101": "cv2.BORDER_REFLECT_101",
}

MORPH_OP_MAP = {
    "ERODE": "cv2.MORPH_ERODE",
    "DILATE": "cv2.MORPH_DILATE",
    "OPEN": "cv2.MORPH_OPEN",
    "CLOSE": "cv2.MORPH_CLOSE",
    "GRADIENT": "cv2.MORPH_GRADIENT",
    "TOPHAT": "cv2.MORPH_TOPHAT",
    "BLACKHAT": "cv2.MORPH_BLACKHAT",
}

COLORMAP_MAP = {
    "AUTUMN": "cv2.COLORMAP_AUTUMN",
    "BONE": "cv2.COLORMAP_BONE",
    "JET": "cv2.COLORMAP_JET",
    "WINTER": "cv2.COLORMAP_WINTER",
    "RAINBOW": "cv2.COLORMAP_RAINBOW",
    "OCEAN": "cv2.COLORMAP_OCEAN",
    "SUMMER": "cv2.COLORMAP_SUMMER",
    "SPRING": "cv2.COLORMAP_SPRING",
    "COOL": "cv2.COLORMAP_COOL",
    "HSV": "cv2.COLORMAP_HSV",
    "PINK": "cv2.COLORMAP_PINK",
    "HOT": "cv2.COLORMAP_HOT",
    "PARULA": "cv2.COLORMAP_PARULA",
    "MAGMA": "cv2.COLORMAP_MAGMA",
    "INFERNO": "cv2.COLORMAP_INFERNO",
    "PLASMA": "cv2.COLORMAP_PLASMA",
    "VIRIDIS": "cv2.COLORMAP_VIRIDIS",
    "CIVIDIS": "cv2.COLORMAP_CIVIDIS",
    "TWILIGHT": "cv2.COLORMAP_TWILIGHT",
    "TWILIGHT_SHIFTED": "cv2.COLORMAP_TWILIGHT_SHIFTED",
    "TURBO": "cv2.COLORMAP_TURBO",
    "DEEPGREEN": "cv2.COLORMAP_DEEPGREEN",
}

DIST_TYPE_MAP = {
    "DIST_L1": "cv2.DIST_L1",
    "DIST_L2": "cv2.DIST_L2",
    "DIST_C": "cv2.DIST_C",
}

THRESH_TYPE_MAP = {
    "threshold_binary": "cv2.THRESH_BINARY",
    "threshold_binary_inv": "cv2.THRESH_BINARY_INV",
    "threshold_trunc": "cv2.THRESH_TRUNC",
    "threshold_tozero": "cv2.THRESH_TOZERO",
    "threshold_tozero_inv": "cv2.THRESH_TOZERO_INV",
    "BINARY": "cv2.THRESH_BINARY",
    "BINARY_INV": "cv2.THRESH_BINARY_INV",
    "TRUNC": "cv2.THRESH_TRUNC",
    "TOZERO": "cv2.THRESH_TOZERO",
    "TOZERO_INV": "cv2.THRESH_TOZERO_INV",
}


def _get_bgr_color(params: dict, key: str = "rgbcolors_input", default: str = "#2828cc") -> tuple[int, int, int]:
    raw = params.get(key)
    if not isinstance(raw, str) or not raw:
        raw = default
    try:
        return hex_to_bgr(raw)
    except Exception:
        return hex_to_bgr(default)


def _draw_color_line(color: tuple[int, int, int], var: str) -> str:
    """Emit the draw color: opaque on images with an alpha channel, like hex_to_draw_color in the app."""
    return f"_color = {color} + ((255,) if {var}.ndim == 3 and {var}.shape[2] == 4 else ())"


# Template generator handlers
OPERATOR_TEMPLATES: dict[str, Callable[[dict, str], tuple[list[str], bool]]] = {}


def register(name: str):
    def decorator(fn: Callable[[dict, str], tuple[list[str], bool]]):
        OPERATOR_TEMPLATES[name] = fn
        return fn

    return decorator


# ── Conversions ───────────────────────────────────────────────────────────────
@register("imageconversions_grayimage")
def _grayimage(params: dict, var: str) -> tuple[list[str], bool]:
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    {var} = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
    ]
    return code, False


@register("imageconversions_bgrtohsv")
def _bgrtohsv(params: dict, var: str) -> tuple[list[str], bool]:
    # Mirrors BgrToHsv: gray input goes to BGR first, alpha is dropped for BGRA
    code = [
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGRA2BGR)",
        f"{var} = cv2.cvtColor({var}, cv2.COLOR_BGR2HSV)",
    ]
    return code, False


@register("imageconversions_hsvtobgr")
def _hsvtobgr(params: dict, var: str) -> tuple[list[str], bool]:
    # Mirrors HsvToBgr: gray input is only up-converted to BGR, alpha is dropped for BGRA
    code = [
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        "else:",
        f"    if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"        {var} = {var}[:, :, :3]",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_HSV2BGR)",
    ]
    return code, False


@register("imageconversions_bgrtolab")
def _bgrtolab(params: dict, var: str) -> tuple[list[str], bool]:
    # Mirrors BgrToLab: gray input goes to BGR first, alpha is dropped for BGRA
    code = [
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGRA2BGR)",
        f"{var} = cv2.cvtColor({var}, cv2.COLOR_BGR2LAB)",
    ]
    return code, False


@register("imageconversions_labtobgr")
def _labtobgr(params: dict, var: str) -> tuple[list[str], bool]:
    # Mirrors LabToBgr: gray input is only up-converted to BGR, alpha is dropped for BGRA
    code = [
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        "else:",
        f"    if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"        {var} = {var}[:, :, :3]",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_Lab2BGR)",
    ]
    return code, False


@register("imageconversions_bgrtoycrcb")
def _bgrtoycrcb(params: dict, var: str) -> tuple[list[str], bool]:
    # Mirrors BgrToYcrcb: gray input goes to BGR first, alpha is dropped for BGRA
    code = [
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGRA2BGR)",
        f"{var} = cv2.cvtColor({var}, cv2.COLOR_BGR2YCrCb)",
    ]
    return code, False


@register("imageconversions_ycrcbtobgr")
def _ycrcbtobgr(params: dict, var: str) -> tuple[list[str], bool]:
    # Mirrors YcrcbToBgr: gray input is only up-converted to BGR, alpha is dropped for BGRA
    code = [
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        "else:",
        f"    if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"        {var} = {var}[:, :, :3]",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_YCrCb2BGR)",
    ]
    return code, False


@register("imageconversions_invertimage")
def _invertimage(params: dict, var: str) -> tuple[list[str], bool]:
    # For BGRA the app preserves the alpha channel and inverts only BGR
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = np.concatenate([cv2.bitwise_not({var}[:, :, :3]), {var}[:, :, 3:4]], axis=2)",
        "else:",
        f"    _had_singleton = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"    {var} = cv2.bitwise_not({var})",
        "    if _had_singleton:",
        f"        {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


@register("imageconversions_brightnessandcontrast")
def _brightness_contrast(params: dict, var: str) -> tuple[list[str], bool]:
    # Same clamping and formula as the BrightnessAndContrast operator: contrast is applied
    # around mid-grey (128), which cv2.convertScaleAbs does not do.
    # For BGRA images, only the BGR channels are adjusted; alpha is preserved.
    brightness = max(-100, min(100, safe_int(params.get("brightnessValue"), 0)))
    contrast = max(0.0, min(3.0, safe_float(params.get("contrastValue"), 1.0)))
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _bgr = np.clip({contrast} * ({var}[:, :, :3].astype(np.float32) - 128.0) + 128.0 + {brightness}, 0, 255)"
        ".astype(np.uint8)",
        f"    {var} = np.dstack([_bgr, {var}[:, :, 3]])",
        "else:",
        f"    {var} = np.clip({contrast} * ({var}.astype(np.float32) - 128.0) + 128.0 + {brightness}, 0, 255)"
        ".astype(np.uint8)",
    ]
    return code, True


@register("imageconversions_gammacorrection")
def _gamma_correction(params: dict, var: str) -> tuple[list[str], bool]:
    # Clamp to the operator's 0.1-5.0 range so gamma=0 can't emit a 1 / 0.0 division
    gamma = min(5.0, max(0.1, safe_float(params.get("gamma"), 1.0)))
    code = [
        f"_gamma_table = np.clip(np.round(255 * (np.arange(256) / 255) ** (1 / {gamma})), 0, 255).astype(np.uint8)",
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = np.concatenate([cv2.LUT({var}[:, :, :3], _gamma_table), {var}[:, :, 3:4]], axis=2)",
        "else:",
        f"    _had_singleton = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"    {var} = cv2.LUT({var}, _gamma_table)",
        "    if _had_singleton:",
        f"        {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


@register("imageconversions_whitebalance")
def _whitebalance(params: dict, var: str) -> tuple[list[str], bool]:
    mode = str(params.get("mode", "GRAY_WORLD")).upper()
    if mode not in ("GRAY_WORLD", "WHITE_PATCH", "MANUAL"):
        mode = "GRAY_WORLD"
    temperature = max(-100.0, min(100.0, safe_float(params.get("temperature", 0.0), 0.0)))
    tint = max(-100.0, min(100.0, safe_float(params.get("tint", 0.0), 0.0)))

    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] in (3, 4):",
        f"    _wb_has_alpha = {var}.shape[2] == 4",
        f"    _wb_bgr = {var}[:, :, :3].astype(np.float32)",
    ]
    if mode == "GRAY_WORLD":
        code.extend(
            [
                "    _wb_means = _wb_bgr.mean(axis=(0, 1))",
                "    _wb_avg = float(_wb_means.mean())",
                "    _wb_scales = np.where(_wb_means > 1e-5, _wb_avg / np.maximum(_wb_means, 1e-5), 1.0)",
            ]
        )
    elif mode == "WHITE_PATCH":
        code.extend(
            [
                "    _wb_peaks = np.percentile(_wb_bgr, 99.0, axis=(0, 1))",
                "    _wb_scales = np.where(_wb_peaks > 1e-5, 255.0 / np.maximum(_wb_peaks, 1e-5), 1.0)",
            ]
        )
    else:
        temp_scale = temperature / 100.0 * 0.5
        tint_scale = tint / 100.0 * 0.5
        wb_arr = [1.0 - temp_scale, 1.0 + tint_scale, 1.0 + temp_scale]
        code.append(f"    _wb_scales = np.clip(np.array({wb_arr!r}, dtype=np.float32), 0.2, 2.0)")
    code.extend(
        [
            "    _wb_out = np.clip(_wb_bgr * _wb_scales, 0, 255).astype(np.uint8)",
            f"    {var} = np.dstack((_wb_out, {var}[:, :, 3])) if _wb_has_alpha else _wb_out",
        ]
    )
    return code, True


@register("imageconversions_bitplaneslicing")
def _bit_plane_slicing(params: dict, var: str) -> tuple[list[str], bool]:
    bit = max(0, min(7, safe_int(params.get("bit", 7), 7)))
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGRA2GRAY)",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 3:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY)",
        f"elif {var}.ndim == 3:",
        f"    {var} = {var}[:, :, 0]",
        f"{var} = ((({var} >> {bit}) & 1) * 255).astype(np.uint8)",
    ]
    return code, True


@register("imageconversions_histogramequalization")
def _hist_eq(params: dict, var: str) -> tuple[list[str], bool]:
    # Mirrors HistogramEqualization: BGRA keeps alpha untouched
    code = [
        f"{var}_alpha = {var}[:, :, 3] if {var}.ndim == 3 and {var}.shape[2] == 4 else None",
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = {var}[:, :, :3]",
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    _had_singleton = {var}.ndim == 3",
        f"    _gray = {var}[:, :, 0] if _had_singleton else {var}",
        f"    {var} = cv2.equalizeHist(_gray)",
        "    if _had_singleton:",
        f"        {var} = {var}[:, :, np.newaxis]",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 3:",
        f"    _ycrcb = cv2.cvtColor({var}, cv2.COLOR_BGR2YCrCb)",
        "    _ycrcb[:, :, 0] = cv2.equalizeHist(_ycrcb[:, :, 0])",
        f"    {var} = cv2.cvtColor(_ycrcb, cv2.COLOR_YCrCb2BGR)",
        f"if {var}_alpha is not None:",
        f"    {var} = np.dstack([{var}, {var}_alpha])",
    ]
    return code, True


@register("imageconversions_clahe")
def _clahe(params: dict, var: str) -> tuple[list[str], bool]:
    # Same as the ClaheImage operator: colour images are equalized on the L channel of LAB
    clip_limit = safe_float(params.get("clipLimit"), 2.0)
    grid_x = safe_int(params.get("tileGridSizeX"), 8)
    grid_y = safe_int(params.get("tileGridSizeY"), 8)
    code = [
        f"_clahe = cv2.createCLAHE(clipLimit={clip_limit}, tileGridSize=({grid_x}, {grid_y}))",
        f"if {var}.ndim == 3 and {var}.shape[2] in (3, 4):",
        f"    _lab = cv2.cvtColor(np.ascontiguousarray({var}[:, :, :3]), cv2.COLOR_BGR2LAB)",
        "    _lab[:, :, 0] = _clahe.apply(_lab[:, :, 0])",
        "    _bgr = cv2.cvtColor(_lab, cv2.COLOR_LAB2BGR)",
        f"    {var} = np.dstack([_bgr, {var}[:, :, 3]]) if {var}.shape[2] == 4 else _bgr",
        "else:",
        f"    _had_singleton = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"    {var} = _clahe.apply({var}[:, :, 0] if {var}.ndim == 3 else {var})",
        "    if _had_singleton:",
        f"        {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


@register("imageconversions_channelsplit")
def _channel_split(params: dict, var: str) -> tuple[list[str], bool]:
    channel_str = str(params.get("channel", "RED")).upper()
    ch_idx = 2 if channel_str in ("RED", "R") else (1 if channel_str in ("GREEN", "G") else 0)
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] >= 3:",
        f"    {var} = {var}[:, :, {ch_idx}]",
    ]
    return code, False


@register("imageconversions_colormaps")
def _colormaps(params: dict, var: str) -> tuple[list[str], bool]:
    cm_name = str(params.get("type", "HOT")).upper()
    cm_const = COLORMAP_MAP.get(cm_name, "cv2.COLORMAP_HOT")
    # Mirrors ColorMaps: any color input is reduced to grayscale before the colormap
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGRA2GRAY if {var}.shape[2] == 4 else cv2.COLOR_BGR2GRAY)",
        "else:",
        f"    _gray = {var}",
        f"{var} = cv2.applyColorMap(_gray, {cm_const})",
    ]
    return code, False


@register("imageconversions_graytobinary")
def _graytobinary(params: dict, var: str) -> tuple[list[str], bool]:
    threshold = safe_float(params.get("thresholdValue"), 127.0)
    max_val = safe_float(params.get("maxValue"), 255.0)
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    {var} = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        f"_, {var} = cv2.threshold({var}, {threshold}, {max_val}, cv2.THRESH_BINARY)",
    ]
    return code, False


@register("imageconversions_colortobinary")
def _colortobinary(params: dict, var: str) -> tuple[list[str], bool]:
    threshold = safe_float(params.get("thresholdValue"), 0.0)
    max_val = safe_float(params.get("maxValue"), 255.0)
    thresh_type_raw = str(params.get("thresholdType", "threshold_binary"))
    thresh_type = THRESH_TYPE_MAP.get(thresh_type_raw, "cv2.THRESH_BINARY")
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        "else:",
        f"    _gray = {var}",
        f"_, {var} = cv2.threshold(_gray, {threshold}, {max_val}, {thresh_type})",
    ]
    return code, False


# ── Blurring ──────────────────────────────────────────────────────────────────
@register("blurring_applyblur")
def _blur(params: dict, var: str) -> tuple[list[str], bool]:
    w = max(1, safe_int(params.get("widthSize", 3), 3))
    h = max(1, safe_int(params.get("heightSize", 3), 3))
    px = max(-1, min(w - 1, safe_int(params.get("pointX", -1), -1)))
    py = max(-1, min(h - 1, safe_int(params.get("pointY", -1), -1)))
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _res = cv2.blur({var}[:, :, :3], ({w}, {h}), anchor=({px}, {py}))",
        f"    {var} = np.dstack([_res, {var}[:, :, 3]])",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _res = cv2.blur({var}[:, :, 0], ({w}, {h}), anchor=({px}, {py}))",
        f"    {var} = _res[:, :, np.newaxis]",
        "else:",
        f"    {var} = cv2.blur({var}, ({w}, {h}), anchor=({px}, {py}))",
    ]
    return code, True


@register("blurring_applygaussianblur")
def _gaussian_blur(params: dict, var: str) -> tuple[list[str], bool]:
    w = max(1, safe_int(params.get("widthSize", 1), 1))
    h = max(1, safe_int(params.get("heightSize", 1), 1))
    # GaussianBlur requires odd kernel dimensions
    w = w if w % 2 != 0 else w + 1
    h = h if h % 2 != 0 else h + 1
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _res = cv2.GaussianBlur({var}[:, :, :3], ({w}, {h}), 0)",
        f"    {var} = np.dstack([_res, {var}[:, :, 3]])",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _res = cv2.GaussianBlur({var}[:, :, 0], ({w}, {h}), 0)",
        f"    {var} = _res[:, :, np.newaxis]",
        "else:",
        f"    {var} = cv2.GaussianBlur({var}, ({w}, {h}), 0)",
    ]
    return code, True


@register("blurring_applymedianblur")
def _median_blur(params: dict, var: str) -> tuple[list[str], bool]:
    k = max(3, safe_int(params.get("kernelSize", 5), 5))
    k = k if k % 2 != 0 else k + 1
    # cv2.medianBlur fails or returns wrong pixels above 255 on 8-bit images
    k = min(k, MEDIAN_MAX_KERNEL_SIZE)
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _res = cv2.medianBlur({var}[:, :, :3], {k})",
        f"    {var} = np.dstack([_res, {var}[:, :, 3]])",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _res = cv2.medianBlur({var}[:, :, 0], {k})",
        f"    {var} = _res[:, :, np.newaxis]",
        "else:",
        f"    {var} = cv2.medianBlur({var}, {k})",
    ]
    return code, True


@register("blurring_stackblur")
def _stack_blur(params: dict, var: str) -> tuple[list[str], bool]:
    from app.operators.blurring.stack_blur import normalize_stack_blur_params

    kw, kh = normalize_stack_blur_params(params)
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = np.dstack((cv2.stackBlur({var}[:, :, :3], ({kw}, {kh})), {var}[:, :, 3]))",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _sb_res = cv2.stackBlur({var}[:, :, 0], ({kw}, {kh}))",
        f"    {var} = _sb_res[:, :, np.newaxis] if _sb_res.ndim == 2 else _sb_res",
        "else:",
        f"    {var} = cv2.stackBlur({var}, ({kw}, {kh}))",
    ]
    return code, True


# ── Filtering ─────────────────────────────────────────────────────────────────
@register("filtering_bilateral")
def _bilateral(params: dict, var: str) -> tuple[list[str], bool]:
    d = safe_int(params.get("filterSize", 5), 5)
    sigma_c = safe_float(params.get("sigmaColor", 75), 75.0)
    sigma_s = safe_float(params.get("sigmaSpace", 75), 75.0)
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _bgr = {var}[:, :, :3]",
        f"    _res = cv2.bilateralFilter(_bgr, {d}, {sigma_c}, {sigma_s})",
        f"    {var} = np.dstack([_res, {var}[:, :, 3]])",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"    _res = cv2.bilateralFilter(_gray, {d}, {sigma_c}, {sigma_s})",
        f"    {var} = _res[:, :, np.newaxis]",
        "else:",
        f"    {var} = cv2.bilateralFilter({var}, {d}, {sigma_c}, {sigma_s})",
    ]
    return code, True


@register("filtering_edgepreserving")
def _edge_preserving(params: dict, var: str) -> tuple[list[str], bool]:
    mode_str = str(params.get("mode", "RECURS_FILTER")).upper()
    flag_str = "cv2.NORMCONV_FILTER" if mode_str == "NORMCONV_FILTER" else "cv2.RECURS_FILTER"
    sigma_s = max(1.0, min(200.0, safe_float(params.get("sigma_s", 60.0), 60.0)))
    sigma_r = max(0.01, min(1.0, safe_float(params.get("sigma_r", 0.4), 0.4)))
    filt_call = f"cv2.edgePreservingFilter({{0}}, flags={flag_str}, sigma_s={sigma_s}, sigma_r={sigma_r})"
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _filt = {filt_call.format(var + '[:, :, :3]')}",
        f"    {var} = np.dstack([_filt, {var}[:, :, 3]])",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _bgr = cv2.cvtColor({var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        f"    _filt = {filt_call.format('_bgr')}",
        f"    {var} = cv2.cvtColor(_filt, cv2.COLOR_BGR2GRAY)[:, :, np.newaxis]",
        f"elif {var}.ndim == 2:",
        f"    _bgr = cv2.cvtColor({var}, cv2.COLOR_GRAY2BGR)",
        f"    _filt = {filt_call.format('_bgr')}",
        f"    {var} = cv2.cvtColor(_filt, cv2.COLOR_BGR2GRAY)",
        "else:",
        f"    {var} = {filt_call.format(var)}",
    ]
    return code, True


@register("filtering_boxfilter")
def _boxfilter(params: dict, var: str) -> tuple[list[str], bool]:
    w = max(1, safe_int(params.get("width", 3), 3))
    h = max(1, safe_int(params.get("height", 3), 3))
    depth = safe_int(params.get("depth", -1), -1)
    px = max(-1, min(w - 1, safe_int(params.get("point_x", -1), -1)))
    py = max(-1, min(h - 1, safe_int(params.get("point_y", -1), -1)))
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _res = cv2.boxFilter({var}[:, :, :3], {depth}, ({w}, {h}), anchor=({px}, {py}))",
        f"    {var} = np.dstack([_res, {var}[:, :, 3]])",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _res = cv2.boxFilter({var}[:, :, 0], {depth}, ({w}, {h}), anchor=({px}, {py}))",
        f"    {var} = _res[:, :, np.newaxis]",
        "else:",
        f"    {var} = cv2.boxFilter({var}, {depth}, ({w}, {h}), anchor=({px}, {py}))",
    ]
    return code, True


@register("filtering_cannyedge")
def _canny(params: dict, var: str) -> tuple[list[str], bool]:
    t1 = max(0.0, safe_float(params.get("threshold1", 100), 100.0))
    t2 = max(0.0, safe_float(params.get("threshold2", 200), 200.0))
    aperture = safe_int(params.get("apertureSize", 3), 3)
    if aperture not in (3, 5, 7):
        aperture = 3
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        "else:",
        f"    _gray = {var}",
        "if _gray.dtype != np.uint8:",
        "    _gray = np.clip(_gray, 0, 255).astype(np.uint8)",
        f"_edges = cv2.Canny(_gray, {t1}, {t2}, apertureSize={aperture})",
        f"{var} = cv2.cvtColor(_edges, cv2.COLOR_GRAY2BGR)",
    ]
    return code, True


def _morph_kernel_params(params: dict) -> tuple[int, int, int, int]:
    """Kernel size, iterations and anchor as the Erosion and Dilation operators read them."""
    ksize = max(1, safe_int(params.get("kernelSize", 5), 5))
    if ksize % 2 == 0:
        ksize += 1
    iters = max(1, safe_int(params.get("iteration", 1), 1))
    px = max(-1, min(ksize - 1, safe_int(params.get("point_x", -1), -1)))
    py = max(-1, min(ksize - 1, safe_int(params.get("point_y", -1), -1)))
    return ksize, iters, px, py


@register("filtering_dilation")
def _dilate(params: dict, var: str) -> tuple[list[str], bool]:
    ksize, iters, px, py = _morph_kernel_params(params)
    code = [
        f"_had_singleton = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, ({ksize}, {ksize}))",
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _bgr = cv2.dilate({var}[:, :, :3], _kernel, anchor=({px}, {py}), iterations={iters})",
        f"    {var} = np.dstack([_bgr, {var}[:, :, 3]])",
        "else:",
        f"    {var} = cv2.dilate({var}, _kernel, anchor=({px}, {py}), iterations={iters})",
        f"if _had_singleton and {var}.ndim == 2:",
        f"    {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


@register("filtering_erosion")
def _erode(params: dict, var: str) -> tuple[list[str], bool]:
    ksize, iters, px, py = _morph_kernel_params(params)
    code = [
        f"_had_singleton = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, ({ksize}, {ksize}))",
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _bgr = cv2.erode({var}[:, :, :3], _kernel, anchor=({px}, {py}), iterations={iters})",
        f"    {var} = np.dstack([_bgr, {var}[:, :, 3]])",
        "else:",
        f"    {var} = cv2.erode({var}, _kernel, anchor=({px}, {py}), iterations={iters})",
        f"if _had_singleton and {var}.ndim == 2:",
        f"    {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


@register("filtering_morphological")
def _morph(params: dict, var: str) -> tuple[list[str], bool]:
    morph_name = str(params.get("type", "TOPHAT")).upper()
    op = MORPH_OP_MAP.get(morph_name, "cv2.MORPH_TOPHAT")
    ksize = max(1, safe_int(params.get("kernelSize", 5), 5))
    if ksize % 2 == 0:
        ksize += 1
    iters = max(1, safe_int(params.get("iteration", 1), 1))
    kernel_decl = f"_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, ({ksize}, {ksize}))"
    code = [kernel_decl]
    code.extend(
        [
            f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
            f"    _bgr = {var}[:, :, :3]",
            f"    _res = cv2.morphologyEx(_bgr, {op}, _kernel, iterations={iters})",
            f"    {var} = np.dstack([_res, {var}[:, :, 3]])",
            f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
            f"    _gray = {var}[:, :, 0]",
            f"    _res = cv2.morphologyEx(_gray, {op}, _kernel, iterations={iters})",
            f"    {var} = _res[:, :, np.newaxis]",
            "else:",
            f"    {var} = cv2.morphologyEx({var}, {op}, _kernel, iterations={iters})",
        ]
    )
    return code, True


@register("filtering_pyramiddown")
def _pyrdown(params: dict, var: str) -> tuple[list[str], bool]:
    code = [
        f"_had_singleton = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"{var} = cv2.pyrDown({var})",
        f"if _had_singleton and {var}.ndim == 2:",
        f"    {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


@register("filtering_pyramidup")
def _pyrup(params: dict, var: str) -> tuple[list[str], bool]:
    code = [
        f"_had_singleton = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"{var} = cv2.pyrUp({var})",
        f"if _had_singleton and {var}.ndim == 2:",
        f"    {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


@register("filtering_sharpen")
def _sharpen(params: dict, var: str) -> tuple[list[str], bool]:
    strength = safe_float(params.get("strength", 1.0), 1.0)
    # Clamp to the same bounds as Sharpen
    strength = max(0.0, min(2.0, strength))
    kernel_decl = "_kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]], dtype=np.float32)"
    blend = f"cv2.addWeighted({{0}}, {1.0 - strength}, _sharp, {strength}, 0)"
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {kernel_decl}",
        f"    _bgr = {var}[:, :, :3]",
        "    _sharp = cv2.filter2D(_bgr, -1, _kernel)",
        f"    _res = np.clip({blend.format('_bgr')}, 0, 255).astype(np.uint8)",
        f"    {var} = np.dstack([_res, {var}[:, :, 3]])",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    {kernel_decl}",
        f"    _gray = {var}[:, :, 0]",
        "    _sharp = cv2.filter2D(_gray, -1, _kernel)",
        f"    _res = np.clip({blend.format('_gray')}, 0, 255).astype(np.uint8)",
        f"    {var} = _res[:, :, np.newaxis]",
        "else:",
        f"    {kernel_decl}",
        f"    _sharp = cv2.filter2D({var}, -1, _kernel)",
        f"    {var} = np.clip({blend.format(var)}, 0, 255).astype(np.uint8)",
    ]
    return code, True


@register("filtering_unsharpmask")
def _unsharpmask(params: dict, var: str) -> tuple[list[str], bool]:
    kernel_size = safe_int(params.get("kernel_size", 5), 5)
    kernel_size = max(3, min(31, kernel_size))
    if kernel_size % 2 == 0:
        kernel_size += 1
        if kernel_size > 31:
            kernel_size = 31

    sigma = max(0.1, min(10.0, safe_float(params.get("sigma", 1.0), 1.0)))
    amount = max(0.1, min(5.0, safe_float(params.get("amount", 1.5), 1.5)))
    threshold = max(0, min(50, safe_int(params.get("threshold", 0), 0)))

    code = [
        f"if {var}.ndim == 2:",
        f"    _blurred = cv2.GaussianBlur({var}, ({kernel_size}, {kernel_size}), {sigma})",
        f"    _diff = {var}.astype(np.float32) - _blurred.astype(np.float32)",
    ]
    if threshold > 0:
        code.append(f"    _diff = np.where(np.abs(_diff) < {threshold}, 0.0, _diff)")
    code.extend(
        [
            f"    {var} = np.clip({var}.astype(np.float32) + {amount} * _diff, 0, 255).astype(np.uint8)",
            f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
            f"    _src = {var}[:, :, 0]",
            f"    _blurred = cv2.GaussianBlur(_src, ({kernel_size}, {kernel_size}), {sigma})",
            "    _diff = _src.astype(np.float32) - _blurred.astype(np.float32)",
        ]
    )
    if threshold > 0:
        code.append(f"    _diff = np.where(np.abs(_diff) < {threshold}, 0.0, _diff)")
    code.extend(
        [
            f"    _res = np.clip(_src.astype(np.float32) + {amount} * _diff, 0, 255).astype(np.uint8)",
            f"    {var} = _res[:, :, np.newaxis]",
            f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
            f"    _src = {var}[:, :, :3]",
            f"    _blurred = cv2.GaussianBlur(_src, ({kernel_size}, {kernel_size}), {sigma})",
            "    _diff = _src.astype(np.float32) - _blurred.astype(np.float32)",
        ]
    )
    if threshold > 0:
        code.append(f"    _diff = np.where(np.abs(_diff) < {threshold}, 0.0, _diff)")
    code.extend(
        [
            f"    _res = np.clip(_src.astype(np.float32) + {amount} * _diff, 0, 255).astype(np.uint8)",
            f"    {var} = np.dstack((_res, {var}[:, :, 3]))",
            "else:",
            f"    _blurred = cv2.GaussianBlur({var}, ({kernel_size}, {kernel_size}), {sigma})",
            f"    _diff = {var}.astype(np.float32) - _blurred.astype(np.float32)",
        ]
    )
    if threshold > 0:
        code.append(f"    _diff = np.where(np.abs(_diff) < {threshold}, 0.0, _diff)")
    code.append(f"    {var} = np.clip({var}.astype(np.float32) + {amount} * _diff, 0, 255).astype(np.uint8)")
    return code, True


@register("filtering_gaborfilter")
def _gabor(params: dict, var: str) -> tuple[list[str], bool]:
    # Same as the GaborFilter operator: theta is in degrees, the filter runs on the grayscale
    # image, and the absolute response is normalized to 0-255
    ksize = max(1, min(safe_int(params.get("kernelSize", 21), 21), 31))
    if ksize % 2 == 0:
        ksize = max(1, ksize - 1)
    sigma = max(0.1, safe_float(params.get("sigma", 5.0), 5.0))
    theta = safe_float(params.get("theta", 0.0), 0.0)
    lambd = max(1.0, safe_float(params.get("lambda_", 10.0), 10.0))
    gamma = max(0.01, safe_float(params.get("gamma", 0.5), 0.5))
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGRA2BGR)",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    {var} = {var}[:, :, 0]",
        f"_h, _w = {var}.shape[:2]",
        "_scale = min(800 / _w, 800 / _h, 1.0)",
        f"_work = {var}",
        "if _scale < 1.0:",
        f"    _work = cv2.resize({var}, (max(1, int(_w * _scale)), max(1, int(_h * _scale))), "
        "interpolation=cv2.INTER_AREA)",
        f"_gabor = cv2.getGaborKernel(({ksize}, {ksize}), {sigma}, np.deg2rad({theta}), {lambd}, {gamma}, "
        "psi=0, ktype=cv2.CV_32F)",
        "_gray = cv2.cvtColor(_work, cv2.COLOR_BGR2GRAY) if _work.ndim == 3 else _work",
        "_filtered = cv2.filter2D(_gray.astype(np.float32), cv2.CV_32F, _gabor)",
        "_gabor_out = cv2.normalize(np.abs(_filtered), None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)",
        f"{var} = cv2.cvtColor(_gabor_out, cv2.COLOR_GRAY2BGR)",
        "if _scale < 1.0:",
        f"    {var} = cv2.resize({var}, (_w, _h), interpolation=cv2.INTER_LINEAR)",
    ]
    return code, True


@register("filtering_contourdetection")
def _contours(params: dict, var: str) -> tuple[list[str], bool]:
    color = _get_bgr_color(params, "rgbcolors_input", "#00ff00")
    thickness = safe_int(params.get("thickness", 2), 2)
    mode_str = str(params.get("mode", "EXTERNAL")).upper()
    mode = "cv2.RETR_TREE" if mode_str == "TREE" else "cv2.RETR_EXTERNAL"
    method_str = str(params.get("method", "SIMPLE")).upper()
    method = "cv2.CHAIN_APPROX_NONE" if method_str == "NONE" else "cv2.CHAIN_APPROX_SIMPLE"
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        "else:",
        f"    _gray = {var}",
        "if _gray.dtype != np.uint8:",
        "    _gray = np.clip(_gray, 0, 255).astype(np.uint8)",
        f"_contours, _ = cv2.findContours(_gray, {mode}, {method})",
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        _draw_color_line(color, var),
        f"cv2.drawContours({var}, _contours, -1, _color, {thickness})",
    ]
    return code, True


@register("filtering_houghlines")
def _houghlines(params: dict, var: str) -> tuple[list[str], bool]:
    rho = safe_float(params.get("rho", 1.0), 1.0)
    theta_deg = safe_float(params.get("thetaDegrees", 1.0), 1.0)
    threshold = safe_int(params.get("threshold", 50), 50)
    min_line_len = safe_int(params.get("minLineLength", 50), 50)
    max_line_gap = safe_int(params.get("maxLineGap", 10), 10)
    color = _get_bgr_color(params, "color", "#00ff00")
    thickness = safe_int(params.get("thickness", 2), 2)
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        "else:",
        f"    _gray = {var}",
        "if _gray.dtype != np.uint8:",
        "    _gray = np.clip(_gray, 0, 255).astype(np.uint8)",
        "_edges = cv2.Canny(_gray, 50, 150, apertureSize=3)",
        f"_theta = np.deg2rad({theta_deg})",
        (
            f"_lines = cv2.HoughLinesP(_edges, {rho}, _theta, {threshold}, "
            f"minLineLength={min_line_len}, maxLineGap={max_line_gap})"
        ),
        # Mirrors HoughLines: gray input always comes back as BGR, and lines on BGRA are opaque
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        _draw_color_line(color, var),
        "if _lines is not None:",
        "    for _line in _lines:",
        "        _x1, _y1, _x2, _y2 = _line[0]",
        f"        cv2.line({var}, (_x1, _y1), (_x2, _y2), _color, {thickness})",
    ]
    return code, True


@register("filtering_houghcircles")
def _houghcircles(params: dict, var: str) -> tuple[list[str], bool]:
    dp = max(0.5, min(10.0, safe_float(params.get("dp", 1.2), 1.2)))
    min_dist = max(1.0, min(10000.0, safe_float(params.get("minDist", 20.0), 20.0)))
    param1 = max(1.0, min(1000.0, safe_float(params.get("param1", 100.0), 100.0)))
    param2 = max(1.0, min(1000.0, safe_float(params.get("param2", 30.0), 30.0)))
    min_radius = max(0, min(10000, safe_int(params.get("minRadius", 0), 0)))
    max_radius = max(0, min(10000, safe_int(params.get("maxRadius", 0), 0)))
    thickness = max(1, min(50, safe_int(params.get("thickness", 2), 2)))
    center_radius = max(1, min(50, safe_int(params.get("centerRadius", 3), 3)))
    raw_draw_centers = params.get("drawCenters", True)
    draw_centers = (
        raw_draw_centers.lower() in ("true", "1", "yes")
        if isinstance(raw_draw_centers, str)
        else bool(raw_draw_centers)
    )

    circle_color = _get_bgr_color(params, "circleColor", "#00ff00")
    if "color" in params and "circleColor" not in params:
        circle_color = _get_bgr_color(params, "color", "#00ff00")

    center_color = _get_bgr_color(params, "centerColor", "#ff0000")

    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        "else:",
        f"    _gray = {var}",
        "if _gray.dtype != np.uint8:",
        "    _gray = np.clip(_gray, 0, 255).astype(np.uint8)",
        "_blurred = cv2.medianBlur(_gray, 5)",
        (
            f"_circles = cv2.HoughCircles(_blurred, cv2.HOUGH_GRADIENT, "
            f"dp={dp}, minDist={min_dist}, param1={param1}, param2={param2}, "
            f"minRadius={min_radius}, maxRadius={max_radius})"
        ),
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        f"_circle_color = {circle_color} + ((255,) if {var}.ndim == 3 and {var}.shape[2] == 4 else ())",
        f"_center_color = {center_color} + ((255,) if {var}.ndim == 3 and {var}.shape[2] == 4 else ())",
        "if _circles is not None:",
        "    _circles = np.round(_circles[0, :]).astype(int)",
        "    for _c in _circles:",
        "        _x, _y, _r = int(_c[0]), int(_c[1]), int(_c[2])",
        f"        cv2.circle({var}, (_x, _y), _r, _circle_color, {thickness})",
    ]
    if draw_centers:
        code.append(f"        cv2.circle({var}, (_x, _y), {center_radius}, _center_color, -1)")

    return code, True


@register("filtering_emboss")
def _emboss(params: dict, var: str) -> tuple[list[str], bool]:
    direction_kernels = {
        "NW": [[-2, -1, 0], [-1, 1, 1], [0, 1, 2]],
        "N": [[-1, -2, -1], [0, 1, 0], [1, 2, 1]],
        "NE": [[0, -1, -2], [1, 1, -1], [2, 1, 0]],
        "E": [[1, 0, -1], [2, 1, -2], [1, 0, -1]],
        "SE": [[2, 1, 0], [1, 1, -1], [0, -1, -2]],
        "S": [[1, 2, 1], [0, 1, 0], [-1, -2, -1]],
        "SW": [[0, 1, 2], [-1, 1, 1], [-2, -1, 0]],
        "W": [[-1, 0, 1], [-2, 1, 2], [-1, 0, 1]],
    }
    direction = str(params.get("direction", "SE")).upper()
    base = direction_kernels.get(direction, direction_kernels["SE"])
    strength = max(0.1, min(5.0, safe_float(params.get("strength", 1.0), 1.0)))
    bias = max(0, min(255, safe_int(params.get("bias", 128), 128)))
    grayscale = safe_bool(params.get("grayscale", False), False)

    scaled = [
        [
            round(
                (1.0 if (r == 1 and c == 1) else 0.0) + strength * (base[r][c] - (1.0 if (r == 1 and c == 1) else 0.0)),
                6,
            )
            for c in range(3)
        ]
        for r in range(3)
    ]

    code = [f"_emb_k = np.array({scaled!r}, dtype=np.float32)", f"_emb_b = {float(bias)}"]
    if grayscale:
        code.extend(
            [
                f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
                f"    _emb_g = cv2.cvtColor({var}, cv2.COLOR_BGRA2GRAY)",
                "    _emb_res = np.clip(cv2.filter2D(_emb_g, cv2.CV_32F, _emb_k) + _emb_b, 0, 255).astype(np.uint8)",
                f"    {var} = np.dstack((cv2.cvtColor(_emb_res, cv2.COLOR_GRAY2BGR), {var}[:, :, 3]))",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 3:",
                f"    _emb_g = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY)",
                f"    {var} = np.clip(cv2.filter2D(_emb_g, cv2.CV_32F, _emb_k) + _emb_b, 0, 255).astype(np.uint8)",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
                f"    _emb_f = cv2.filter2D({var}[:, :, 0], cv2.CV_32F, _emb_k) + _emb_b",
                f"    {var} = np.clip(_emb_f, 0, 255).astype(np.uint8)[:, :, np.newaxis]",
                "else:",
                f"    {var} = np.clip(cv2.filter2D({var}, cv2.CV_32F, _emb_k) + _emb_b, 0, 255).astype(np.uint8)",
            ]
        )
    else:
        code.extend(
            [
                f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
                f"    _emb_f = cv2.filter2D({var}[:, :, :3], cv2.CV_32F, _emb_k) + _emb_b",
                f"    {var} = np.dstack((np.clip(_emb_f, 0, 255).astype(np.uint8), {var}[:, :, 3]))",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
                f"    _emb_f = cv2.filter2D({var}[:, :, 0], cv2.CV_32F, _emb_k) + _emb_b",
                f"    {var} = np.clip(_emb_f, 0, 255).astype(np.uint8)[:, :, np.newaxis]",
                "else:",
                f"    {var} = np.clip(cv2.filter2D({var}, cv2.CV_32F, _emb_k) + _emb_b, 0, 255).astype(np.uint8)",
            ]
        )
    return code, True


@register("filtering_highpass")
def _highpass(params: dict, var: str) -> tuple[list[str], bool]:
    from app.operators.filtering.high_pass import normalize_highpass_params

    mode, ksize, strength, bias = normalize_highpass_params(params)

    code = [
        f"_hp_has_alpha = {var}.ndim == 3 and {var}.shape[2] == 4",
        f"_hp_ch1 = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"_hp_src = {var}[:, :, :3] if _hp_has_alpha else ({var}[:, :, 0] if _hp_ch1 else {var})",
        f"_hp_low = cv2.GaussianBlur(_hp_src, ({ksize}, {ksize}), 0).astype(np.float32)",
        "_hp_src_f = _hp_src.astype(np.float32)",
        "_hp_high = _hp_src_f - _hp_low",
    ]
    if mode == "DETAIL_BOOST":
        code.append(f"_hp_out = np.clip(_hp_src_f + _hp_high * {strength}, 0, 255).astype(np.uint8)")
    else:
        code.append(f"_hp_out = np.clip(_hp_high * {strength} + {float(bias)}, 0, 255).astype(np.uint8)")
    code.extend(
        [
            "if _hp_has_alpha:",
            f"    {var} = np.dstack((_hp_out, {var}[:, :, 3]))",
            "elif _hp_ch1:",
            f"    {var} = _hp_out[:, :, np.newaxis]",
            "else:",
            f"    {var} = _hp_out",
        ]
    )
    return code, True


@register("filtering_lsd")
def _lsd(params: dict, var: str) -> tuple[list[str], bool]:
    refine_str = str(params.get("refine", "STD")).upper()
    refine_enum = {
        "NONE": "cv2.LSD_REFINE_NONE",
        "STD": "cv2.LSD_REFINE_STD",
        "ADV": "cv2.LSD_REFINE_ADV",
    }.get(refine_str, "cv2.LSD_REFINE_STD")
    scale = max(0.1, min(2.0, safe_float(params.get("scale", 0.8), 0.8)))
    thickness = max(1, min(20, safe_int(params.get("thickness", 2), 2)))
    color_bgr = list(hex_to_bgr(str(params.get("lineColor", "#00FF00"))))
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGRA2GRAY)",
        f"    _draw = {var}[:, :, :3].copy()",
        "    _has_alpha = True",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 3:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY)",
        f"    _draw = {var}.copy()",
        "    _has_alpha = False",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        "    _draw = cv2.cvtColor(_gray, cv2.COLOR_GRAY2BGR)",
        "    _has_alpha = False",
        "else:",
        f"    _gray = {var}",
        "    _draw = cv2.cvtColor(_gray, cv2.COLOR_GRAY2BGR)",
        "    _has_alpha = False",
        f"_detector = cv2.createLineSegmentDetector(refine={refine_enum}, scale={scale})",
        "_lines, _, _, _ = _detector.detect(_gray)",
        "if _lines is not None:",
        "    for _x1, _y1, _x2, _y2 in _lines[:, 0]:",
        "        _p1 = (int(round(float(_x1))), int(round(float(_y1))))",
        "        _p2 = (int(round(float(_x2))), int(round(float(_y2))))",
        f"        cv2.line(_draw, _p1, _p2, {color_bgr}, {thickness})",
        "if _has_alpha:",
        f"    {var} = np.dstack([_draw, {var}[:, :, 3]])",
        "else:",
        f"    {var} = _draw",
    ]
    return code, True


@register("filtering_nlmdenoising")
def _nlm_denoising(params: dict, var: str) -> tuple[list[str], bool]:
    from app.operators.filtering.nlm_denoising import NlmDenoising

    h, h_color, template_size, search_size = NlmDenoising.sanitize_params(params)

    code = [
        f"if {var}.ndim == 2:",
        (
            f"    {var} = cv2.fastNlMeansDenoising("
            f"{var}, None, h={h}, templateWindowSize={template_size}, searchWindowSize={search_size})"
        ),
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        (
            f"    _denoised = cv2.fastNlMeansDenoising("
            f"{var}[:, :, 0], None, h={h}, templateWindowSize={template_size}, searchWindowSize={search_size})"
        ),
        f"    {var} = _denoised[:, :, np.newaxis]",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
        (
            f"    _bgr = cv2.fastNlMeansDenoisingColored("
            f"{var}[:, :, :3], None, h={h}, hColor={h_color}, "
            f"templateWindowSize={template_size}, searchWindowSize={search_size})"
        ),
        f"    {var} = np.dstack([_bgr, {var}[:, :, 3]])",
        "else:",
        (
            f"    {var} = cv2.fastNlMeansDenoisingColored("
            f"{var}, None, h={h}, hColor={h_color}, "
            f"templateWindowSize={template_size}, searchWindowSize={search_size})"
        ),
    ]
    return code, True


@register("filtering_stylization")
def _stylization(params: dict, var: str) -> tuple[list[str], bool]:
    mode = str(params.get("mode", "WATERCOLOR")).upper()
    if mode not in ("WATERCOLOR", "PENCIL_GRAY", "PENCIL_COLOR", "DETAIL_ENHANCE"):
        mode = "WATERCOLOR"

    sigma_s = max(1.0, min(200.0, safe_float(params.get("sigma_s", 60.0), 60.0)))
    sigma_r = max(0.01, min(1.0, safe_float(params.get("sigma_r", 0.45), 0.45)))
    shade_factor = max(0.01, min(0.1, safe_float(params.get("shade_factor", 0.05), 0.05)))

    code = [
        f"if {var}.ndim == 2:",
        f"    _proc_bgr = cv2.cvtColor({var}, cv2.COLOR_GRAY2BGR)",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _proc_bgr = cv2.cvtColor({var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _proc_bgr = np.ascontiguousarray({var}[:, :, :3])",
        "else:",
        f"    _proc_bgr = np.ascontiguousarray({var})",
    ]

    if mode == "WATERCOLOR":
        code.append(f"_out_bgr = cv2.stylization(_proc_bgr, sigma_s={sigma_s}, sigma_r={sigma_r})")
    elif mode == "PENCIL_GRAY":
        code.extend(
            [
                (
                    f"_dst_gray, _ = cv2.pencilSketch("
                    f"_proc_bgr, sigma_s={sigma_s}, sigma_r={sigma_r}, shade_factor={shade_factor})"
                ),
                "_out_bgr = cv2.cvtColor(_dst_gray, cv2.COLOR_GRAY2BGR)",
            ]
        )
    elif mode == "PENCIL_COLOR":
        code.append(
            f"_, _out_bgr = cv2.pencilSketch("
            f"_proc_bgr, sigma_s={sigma_s}, sigma_r={sigma_r}, shade_factor={shade_factor})"
        )
    else:  # DETAIL_ENHANCE
        code.append(f"_out_bgr = cv2.detailEnhance(_proc_bgr, sigma_s={sigma_s}, sigma_r={sigma_r})")

    if mode == "PENCIL_GRAY":
        code.extend(
            [
                f"if {var}.ndim == 2:",
                f"    {var} = _dst_gray",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
                f"    {var} = _dst_gray[:, :, np.newaxis]",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
                f"    {var} = np.dstack((_out_bgr, {var}[:, :, 3]))",
                "else:",
                f"    {var} = _out_bgr",
            ]
        )
    else:
        code.extend(
            [
                f"if {var}.ndim == 2:",
                f"    {var} = cv2.cvtColor(_out_bgr, cv2.COLOR_BGR2GRAY)",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
                f"    {var} = cv2.cvtColor(_out_bgr, cv2.COLOR_BGR2GRAY)[:, :, np.newaxis]",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
                f"    {var} = np.dstack((_out_bgr, {var}[:, :, 3]))",
                "else:",
                f"    {var} = _out_bgr",
            ]
        )

    return code, True


# ── Drawing ───────────────────────────────────────────────────────────────────
@register("drawingoperations_drawline")
def _drawline(params: dict, var: str) -> tuple[list[str], bool]:
    x1_val = params.get("starting_point_x1") if "starting_point_x1" in params else params.get("starting_point_x", 0)
    y1_val = params.get("starting_point_y1") if "starting_point_y1" in params else params.get("starting_point_y", 0)
    x1 = safe_int(x1_val, 0)
    y1 = safe_int(y1_val, 0)
    x2 = safe_int(params.get("ending_point_x", 0), 0)
    y2 = safe_int(params.get("ending_point_y", 0), 0)
    color = _get_bgr_color(params)
    thickness = max(1, min(MAX_THICKNESS, safe_int(params.get("thickness", 2), 2)))
    code = [
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        _draw_color_line(color, var),
        f"cv2.line({var}, ({x1}, {y1}), ({x2}, {y2}), _color, {thickness})",
    ]
    return code, False


@register("drawingoperations_drawcircle")
def _drawcircle(params: dict, var: str) -> tuple[list[str], bool]:
    cx = safe_int(params.get("center_point_x", 0), 0)
    cy = safe_int(params.get("center_point_y", 0), 0)
    radius = max(0, safe_int(params.get("radius", 5), 5))
    color = _get_bgr_color(params)
    thickness_val = safe_int(params.get("thickness", 2), 2)
    thickness = -1 if thickness_val == -1 else max(1, min(MAX_THICKNESS, thickness_val))
    code = [
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        _draw_color_line(color, var),
        f"cv2.circle({var}, ({cx}, {cy}), {radius}, _color, {thickness})",
    ]
    return code, False


@register("drawingoperations_drawellipse")
def _drawellipse(params: dict, var: str) -> tuple[list[str], bool]:
    cx = safe_int(params.get("center_point_x", 0), 0)
    cy = safe_int(params.get("center_point_y", 0), 0)
    width = safe_int(params.get("width", 0), 0)
    height = safe_int(params.get("height", 0), 0)
    angle = safe_int(params.get("angle", 0), 0)
    color = _get_bgr_color(params)
    thickness_val = safe_int(params.get("thickness", 2), 2)
    thickness = -1 if thickness_val == -1 else max(1, min(MAX_THICKNESS, thickness_val))
    code = [
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        _draw_color_line(color, var),
        f"cv2.ellipse({var}, ({cx}, {cy}), ({width}, {height}), {angle}, 0, 360, _color, {thickness})",
    ]
    return code, False


@register("drawingoperations_gridoverlay")
def _gridoverlay(params: dict, var: str) -> tuple[list[str], bool]:
    from app.operators.drawing.grid_overlay import normalize_grid_overlay_params

    rows, cols, show_crosshair, thickness, opacity, color = normalize_grid_overlay_params(params)

    code = [
        f"_gr_has_alpha = {var}.ndim == 3 and {var}.shape[2] == 4",
        f"if {var}.ndim == 2:",
        f"    _gr_base = cv2.cvtColor({var}, cv2.COLOR_GRAY2BGR)",
        f"elif {var}.shape[2] == 1:",
        f"    _gr_base = cv2.cvtColor({var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        "elif _gr_has_alpha:",
        f"    _gr_base = {var}[:, :, :3].copy()",
        "else:",
        f"    _gr_base = {var}.copy()",
        "_gr_h, _gr_w = _gr_base.shape[:2]",
        "_gr_ov = _gr_base.copy()",
        f"for _gr_r in range(1, {rows}):",
        f"    _gr_y = int(round(_gr_r * _gr_h / {rows}))",
        f"    cv2.line(_gr_ov, (0, _gr_y), (_gr_w - 1, _gr_y), {color}, {thickness})",
        f"for _gr_c in range(1, {cols}):",
        f"    _gr_x = int(round(_gr_c * _gr_w / {cols}))",
        f"    cv2.line(_gr_ov, (_gr_x, 0), (_gr_x, _gr_h - 1), {color}, {thickness})",
    ]
    if show_crosshair:
        code.extend(
            [
                "_gr_cx, _gr_cy = _gr_w // 2, _gr_h // 2",
                "_gr_arm = max(8, min(_gr_w, _gr_h) // 10)",
                "_gr_x1, _gr_x2 = max(0, _gr_cx - _gr_arm), min(_gr_w - 1, _gr_cx + _gr_arm)",
                "_gr_y1, _gr_y2 = max(0, _gr_cy - _gr_arm), min(_gr_h - 1, _gr_cy + _gr_arm)",
                f"cv2.line(_gr_ov, (_gr_x1, _gr_cy), (_gr_x2, _gr_cy), {color}, {thickness})",
                f"cv2.line(_gr_ov, (_gr_cx, _gr_y1), (_gr_cx, _gr_y2), {color}, {thickness})",
            ]
        )
    code.extend(
        [
            f"_gr_blend = cv2.addWeighted(_gr_ov, {opacity}, _gr_base, {1.0 - opacity}, 0.0)",
            f"{var} = np.dstack((_gr_blend, {var}[:, :, 3])) if _gr_has_alpha else _gr_blend",
        ]
    )
    return code, True


@register("drawingoperations_drawrectangle")
def _drawrect(params: dict, var: str) -> tuple[list[str], bool]:
    x1 = safe_int(params.get("starting_point_x", 0), 0)
    y1 = safe_int(params.get("starting_point_y", 0), 0)
    x2 = safe_int(params.get("ending_point_x", 0), 0)
    y2 = safe_int(params.get("ending_point_y", 0), 0)
    color = _get_bgr_color(params)
    thickness_val = safe_int(params.get("thickness", 2), 2)
    thickness = -1 if thickness_val == -1 else max(1, min(MAX_THICKNESS, thickness_val))
    code = [
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        _draw_color_line(color, var),
        f"cv2.rectangle({var}, ({x1}, {y1}), ({x2}, {y2}), _color, {thickness})",
    ]
    return code, False


@register("drawingoperations_drawarrowline")
def _drawarrow(params: dict, var: str) -> tuple[list[str], bool]:
    x1 = safe_int(params.get("starting_point_x", 0), 0)
    y1 = safe_int(params.get("starting_point_y", 0), 0)
    x2 = safe_int(params.get("ending_point_x", 0), 0)
    y2 = safe_int(params.get("ending_point_y", 0), 0)
    color = _get_bgr_color(params)
    thickness = max(1, min(MAX_THICKNESS, safe_int(params.get("thickness", 2), 2)))
    code = [
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        _draw_color_line(color, var),
        f"cv2.arrowedLine({var}, ({x1}, {y1}), ({x2}, {y2}), _color, {thickness})",
    ]
    return code, False


@register("drawingoperations_drawtext")
def _drawtext(params: dict, var: str) -> tuple[list[str], bool]:
    text = str(params.get("draw_text", "Image Lab"))
    x = safe_int(params.get("starting_point_x", 0), 0)
    scale = max(0.1, safe_float(params.get("scale", 1.0), 1.0))
    color = _get_bgr_color(params)
    thickness = max(1, safe_int(params.get("thickness", 2), 2))
    (_, text_height), baseline = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thickness)
    y = safe_int(params.get("starting_point_y", text_height + baseline), text_height + baseline)
    code = [
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        _draw_color_line(color, var),
        f"cv2.putText({var}, {text!r}, ({x}, {y}), cv2.FONT_HERSHEY_SIMPLEX, {scale}, _color, {thickness}, "
        "cv2.LINE_AA)",
    ]
    return code, False


# ── Geometric ─────────────────────────────────────────────────────────────────
@register("geometric_reflectimage")
def _reflect(params: dict, var: str) -> tuple[list[str], bool]:
    flip_type = str(params.get("type", "X"))
    flip_code = FLIP_MAP.get(flip_type, 0)
    code = [
        f"_had_singleton = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"{var} = cv2.flip({var}, {flip_code})",
        f"if _had_singleton and {var}.ndim == 2:",
        f"    {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


@register("geometric_cropimage")
def _crop(params: dict, var: str) -> tuple[list[str], bool]:
    x1 = safe_int(params.get("x1", 0), 0)
    y1 = safe_int(params.get("y1", 0), 0)
    x2 = params.get("x2")
    y2 = params.get("y2")
    x2_str = str(safe_int(x2, 0)) if x2 is not None else "_crop_w"
    y2_str = str(safe_int(y2, 0)) if y2 is not None else "_crop_h"
    code = [
        f"_crop_h, _crop_w = {var}.shape[:2]",
        f"_left = max(0, min({x1}, _crop_w))",
        f"_top = max(0, min({y1}, _crop_h))",
        f"_right = max(0, min({x2_str}, _crop_w))",
        f"_bottom = max(0, min({y2_str}, _crop_h))",
        "if _left >= _right or _top >= _bottom:",
        "    raise ValueError(f'CropImage: crop rectangle is empty for a {_crop_w}x{_crop_h} image.')",
        f"{var} = {var}[_top:_bottom, _left:_right]",
    ]
    return code, False


@register("geometric_resizeimage")
def _resize(params: dict, var: str) -> tuple[list[str], bool]:
    w = int(round(safe_float(params.get("width", 0), 0.0))) if params.get("width") is not None else 0
    h = int(round(safe_float(params.get("height", 0), 0.0))) if params.get("height") is not None else 0
    interp_name = str(params.get("interpolation", "LINEAR")).upper()
    interp = INTERPOLATION_MAP.get(interp_name, "cv2.INTER_LINEAR")
    w_expr = str(w) if w >= 1 else f"{var}.shape[1]"
    h_expr = str(h) if h >= 1 else f"{var}.shape[0]"
    code = [
        f"_was_single_channel_3d = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"_target_w, _target_h = {w_expr}, {h_expr}",
        f"if _target_w != {var}.shape[1] or _target_h != {var}.shape[0]:",
        f"    {var} = cv2.resize({var}, (_target_w, _target_h), interpolation={interp})",
        f"    if _was_single_channel_3d and {var}.ndim == 2:",
        f"        {var} = {var}[..., None]",
    ]
    return code, False


@register("geometric_rotateimage")
def _rotate(params: dict, var: str) -> tuple[list[str], bool]:
    angle = safe_float(params.get("angle", 90.0), 90.0)
    scale = safe_float(params.get("scale", 1.0), 1.0)
    code = [
        f"_h, _w = {var}.shape[:2]",
        "_center = ((_w - 1) / 2.0, (_h - 1) / 2.0)",
        f"_m = cv2.getRotationMatrix2D(_center, {angle}, {scale})",
        "_cos = abs(_m[0, 0])",
        "_sin = abs(_m[0, 1])",
        "_new_w = max(1, int(round((_h * _sin) + (_w * _cos))))",
        "_new_h = max(1, int(round((_h * _cos) + (_w * _sin))))",
        "_m[0, 2] += ((_new_w - 1) / 2.0) - _center[0]",
        "_m[1, 2] += ((_new_h - 1) / 2.0) - _center[1]",
        f"_was_single_channel_3d = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"{var} = cv2.warpAffine({var}, _m, (_new_w, _new_h))",
        f"if _was_single_channel_3d and {var}.ndim == 2:",
        f"    {var} = {var}[..., None]",
    ]
    return code, False


@register("geometric_scaleimage")
def _scale(params: dict, var: str) -> tuple[list[str], bool]:
    fx = safe_float(params.get("fx", 1.0), 1.0)
    fy = safe_float(params.get("fy", 1.0), 1.0)
    if fx <= 0:
        raise ValueError(f"fx must be greater than 0, got {fx}")
    if fy <= 0:
        raise ValueError(f"fy must be greater than 0, got {fy}")
    interp_name = str(params.get("interpolation", "LINEAR")).upper()
    interp = INTERPOLATION_MAP.get(interp_name, "cv2.INTER_LINEAR")
    code = [
        f"_was_single_channel_3d = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"_sc_h, _sc_w = {var}.shape[:2]",
        f"_sc_size = (max(1, int(_sc_w * {fx})), max(1, int(_sc_h * {fy})))",
        f"{var} = cv2.resize({var}, _sc_size, interpolation={interp})",
        f"if _was_single_channel_3d and {var}.ndim == 2:",
        f"    {var} = {var}[..., None]",
    ]
    return code, False


@register("geometric_shear")
def _shear_image(params: dict, var: str) -> tuple[list[str], bool]:
    shear_x = max(-1.0, min(1.0, safe_float(params.get("shear_x", 0.2), 0.2)))
    shear_y = max(-1.0, min(1.0, safe_float(params.get("shear_y", 0.0), 0.0)))
    border_key = str(params.get("border_mode", "CONSTANT")).upper()
    border_const = BORDER_TYPE_MAP.get(border_key, "cv2.BORDER_CONSTANT")

    code = [
        f"_sh_h, _sh_w = {var}.shape[:2]",
        "_sh_cx, _sh_cy = (_sh_w - 1) / 2.0, (_sh_h - 1) / 2.0",
        f"_sh_m = np.array([[1.0, {shear_x}, -{shear_x} * _sh_cy], "
        f"[{shear_y}, {1.0 + shear_x * shear_y}, "
        f"-{shear_x * shear_y} * _sh_cy - {shear_y} * _sh_cx]], dtype=np.float32)",
        f"_sh_ch1 = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"{var} = cv2.warpAffine({var}, _sh_m, (_sh_w, _sh_h), flags=cv2.INTER_LINEAR, borderMode={border_const})",
        f"if _sh_ch1 and {var}.ndim == 2:",
        f"    {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


@register("geometric_affineimage")
def _affine(params: dict, var: str) -> tuple[list[str], bool]:
    has_points = any(f"{p}_{coord}{i}" in params for p in ("src", "dst") for coord in ("x", "y") for i in (1, 2, 3))

    if has_points:
        tx = safe_float(params.get("translate_x", 0.0), 0.0)
        ty = safe_float(params.get("translate_y", 0.0), 0.0)

        sx1 = f"{safe_float(params['src_x1'])}" if "src_x1" in params else "0.0"
        sy1 = f"{safe_float(params['src_y1'])}" if "src_y1" in params else "0.0"
        sx2 = f"{safe_float(params['src_x2'])}" if "src_x2" in params else "float(_w - 1)"
        sy2 = f"{safe_float(params['src_y2'])}" if "src_y2" in params else "0.0"
        sx3 = f"{safe_float(params['src_x3'])}" if "src_x3" in params else "0.0"
        sy3 = f"{safe_float(params['src_y3'])}" if "src_y3" in params else "float(_h - 1)"

        dx1 = f"{safe_float(params['dst_x1'])}" if "dst_x1" in params else (f"{tx}" if tx != 0.0 else "0.0")
        dy1 = f"{safe_float(params['dst_y1'])}" if "dst_y1" in params else (f"{ty}" if ty != 0.0 else "0.0")
        dx2_def = f"float(_w - 1) + {tx}" if tx != 0.0 else "float(_w - 1)"
        dx2 = f"{safe_float(params['dst_x2'])}" if "dst_x2" in params else dx2_def
        dy2 = f"{safe_float(params['dst_y2'])}" if "dst_y2" in params else (f"{ty}" if ty != 0.0 else "0.0")
        dx3 = f"{safe_float(params['dst_x3'])}" if "dst_x3" in params else (f"{tx}" if tx != 0.0 else "0.0")
        dy3_def = f"float(_h - 1) + {ty}" if ty != 0.0 else "float(_h - 1)"
        dy3 = f"{safe_float(params['dst_y3'])}" if "dst_y3" in params else dy3_def

        code = [
            f"_had_singleton = {var}.ndim == 3 and {var}.shape[2] == 1",
            f"_h, _w = {var}.shape[:2]",
            f"_src = np.float32([[{sx1}, {sy1}], [{sx2}, {sy2}], [{sx3}, {sy3}]])",
            f"_dst = np.float32([[{dx1}, {dy1}], [{dx2}, {dy2}], [{dx3}, {dy3}]])",
            "_twice_area = (",
            "    (_src[1][0] - _src[0][0]) * (_src[2][1] - _src[0][1])",
            "    - (_src[2][0] - _src[0][0]) * (_src[1][1] - _src[0][1])",
            ")",
            "if abs(float(_twice_area)) >= 1e-6:",
            "    _m = cv2.getAffineTransform(_src, _dst)",
            f"    {var} = cv2.warpAffine({var}, _m, (_w, _h))",
            f"if _had_singleton and {var}.ndim == 2:",
            f"    {var} = {var}[:, :, np.newaxis]",
        ]
        return code, True

    tx = safe_float(params.get("translate_x", 0.0), 0.0)
    ty = safe_float(params.get("translate_y", 0.0), 0.0)
    code = [
        f"_had_singleton = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"_h, _w = {var}.shape[:2]",
        f"_m = np.float32([[1, 0, {tx}], [0, 1, {ty}]])",
        f"{var} = cv2.warpAffine({var}, _m, (_w, _h))",
        f"if _had_singleton and {var}.ndim == 2:",
        f"    {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


@register("geometric_perspectivetransform")
def _perspectivetransform(params: dict, var: str) -> tuple[list[str], bool]:
    has_custom_src = any(f"src_{coord}{i}" in params for i in (1, 2, 3, 4) for coord in ("x", "y"))
    has_custom_dst = any(f"dst_{coord}{i}" in params for i in (1, 2, 3, 4) for coord in ("x", "y"))

    out_w = max(0, safe_int(params.get("output_width", 0), 0))
    out_h = max(0, safe_int(params.get("output_height", 0), 0))

    src_p1 = [safe_float(params.get("src_x1", 0.0), 0.0), safe_float(params.get("src_y1", 0.0), 0.0)]
    src_p2 = [safe_float(params.get("src_x2", 200.0), 200.0), safe_float(params.get("src_y2", 0.0), 0.0)]
    src_p3 = [safe_float(params.get("src_x3", 200.0), 200.0), safe_float(params.get("src_y3", 200.0), 200.0)]
    src_p4 = [safe_float(params.get("src_x4", 0.0), 0.0), safe_float(params.get("src_y4", 200.0), 200.0)]

    dst_p1 = [safe_float(params.get("dst_x1", 0.0), 0.0), safe_float(params.get("dst_y1", 0.0), 0.0)]
    dst_p2 = [safe_float(params.get("dst_x2", 200.0), 200.0), safe_float(params.get("dst_y2", 0.0), 0.0)]
    dst_p3 = [safe_float(params.get("dst_x3", 200.0), 200.0), safe_float(params.get("dst_y3", 200.0), 200.0)]
    dst_p4 = [safe_float(params.get("dst_x4", 0.0), 0.0), safe_float(params.get("dst_y4", 200.0), 200.0)]

    code = [
        f"_h, _w = {var}.shape[:2]",
        f"_is_single_channel_3d = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"_out_w = {out_w} if {out_w} > 0 else _w",
        f"_out_h = {out_h} if {out_h} > 0 else _h",
    ]
    if has_custom_src:
        code.append(f"_src = np.float32([{src_p1}, {src_p2}, {src_p3}, {src_p4}])")
    else:
        code.append("_src = np.float32([(0, 0), (_w - 1, 0), (_w - 1, _h - 1), (0, _h - 1)])")

    if has_custom_dst:
        code.append(f"_dst = np.float32([{dst_p1}, {dst_p2}, {dst_p3}, {dst_p4}])")
    else:
        code.append("_dst = np.float32([(0, 0), (_out_w - 1, 0), (_out_w - 1, _out_h - 1), (0, _out_h - 1)])")

    code.extend(
        [
            "_triplets = ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3))",
            "_is_collinear = any(",
            "    abs(float(",
            "        (_pts[j][0] - _pts[i][0]) * (_pts[k][1] - _pts[i][1])",
            "        - (_pts[k][0] - _pts[i][0]) * (_pts[j][1] - _pts[i][1])",
            "    )) < 1e-4",
            "    for _pts in (_src, _dst)",
            "    for i, j, k in _triplets",
            ")",
            "if not _is_collinear:",
            "    try:",
            "        _m = cv2.getPerspectiveTransform(_src, _dst)",
            "        if _m is not None and not np.allclose(_m[:2, :2], 0):",
            (
                f"            {var} = cv2.warpPerspective("
                f"{var}, _m, (_out_w, _out_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)"
            ),
            f"            if _is_single_channel_3d and {var}.ndim == 2:",
            f"                {var} = {var}[:, :, np.newaxis]",
            "    except cv2.error:",
            "        pass",
        ]
    )
    return code, True


# ── Thresholding ──────────────────────────────────────────────────────────────
@register("thresholding_applythreshold")
def _threshold(params: dict, var: str) -> tuple[list[str], bool]:
    thresh = max(0.0, min(255.0, safe_float(params.get("thresholdValue", 0.0), 0.0)))
    max_val = max(0.0, min(255.0, safe_float(params.get("maxValue", 255.0), 255.0)))
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _, _bgr_dst = cv2.threshold({var}[:, :, :3], {thresh}, {max_val}, cv2.THRESH_BINARY)",
        f"    {var} = np.dstack((_bgr_dst, {var}[:, :, 3]))",
        "else:",
        f"    _had_singleton = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"    _, {var} = cv2.threshold({var}, {thresh}, {max_val}, cv2.THRESH_BINARY)",
        f"    if _had_singleton and {var}.ndim == 2:",
        f"        {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


@register("thresholding_adaptivethreshold")
def _adaptive_threshold(params: dict, var: str) -> tuple[list[str], bool]:
    max_val = max(0.0, min(255.0, safe_float(params.get("maxValue", 255.0), 255.0)))
    block_size = max(3, safe_int(params.get("blockSize", 3), 3))
    block_size = block_size if block_size % 2 != 0 else block_size + 1
    c_val = safe_float(params.get("cValue", 2.0), 2.0)
    method_str = str(params.get("adaptiveMethod", "GAUSSIAN")).upper()
    method = "cv2.ADAPTIVE_THRESH_MEAN_C" if method_str == "MEAN" else "cv2.ADAPTIVE_THRESH_GAUSSIAN_C"
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    {var} = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        f"{var} = cv2.adaptiveThreshold({var}, {max_val}, {method}, cv2.THRESH_BINARY, {block_size}, {c_val})",
    ]
    return code, False


@register("thresholding_otsuthreshold")
def _otsu(params: dict, var: str) -> tuple[list[str], bool]:
    max_val = safe_float(params.get("maxValue", 255.0), 255.0)
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    {var} = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        f"_, {var} = cv2.threshold({var}, 0, {max_val}, cv2.THRESH_BINARY + cv2.THRESH_OTSU)",
    ]
    return code, False


@register("thresholding_percentile")
def _percentile_threshold(params: dict, var: str) -> tuple[list[str], bool]:
    from app.operators.thresholding.percentile_threshold import normalize_percentile_params

    percentile, thresh_key, max_val = normalize_percentile_params(params)
    thresh_const = {
        "BINARY": "cv2.THRESH_BINARY",
        "BINARY_INV": "cv2.THRESH_BINARY_INV",
        "TOZERO": "cv2.THRESH_TOZERO",
    }[thresh_key]

    code = [
        f"_pt_has_alpha = {var}.ndim == 3 and {var}.shape[2] == 4",
        f"_pt_ch1 = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"if {var}.ndim == 2:",
        f"    _pt_gray = {var}",
        "elif _pt_ch1:",
        f"    _pt_gray = {var}[:, :, 0]",
        "elif _pt_has_alpha:",
        f"    _pt_gray = cv2.cvtColor({var}, cv2.COLOR_BGRA2GRAY)",
        "else:",
        f"    _pt_gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY)",
        f"_pt_tval = float(np.percentile(_pt_gray, {percentile}))",
        f"_, _pt_out = cv2.threshold(_pt_gray, _pt_tval, {max_val}, {thresh_const})",
        "if _pt_ch1:",
        f"    {var} = _pt_out[:, :, np.newaxis]",
        "elif _pt_has_alpha:",
        f"    {var} = np.dstack((cv2.cvtColor(_pt_out, cv2.COLOR_GRAY2BGR), {var}[:, :, 3]))",
        "else:",
        f"    {var} = _pt_out",
    ]
    return code, True


@register("thresholding_inrange")
def _in_range(params: dict, var: str) -> tuple[list[str], bool]:
    l1 = max(0, min(255, safe_int(params.get("lower1", 0), 0)))
    u1 = max(0, min(255, safe_int(params.get("upper1", 255), 255)))
    l2 = max(0, min(255, safe_int(params.get("lower2", 0), 0)))
    u2 = max(0, min(255, safe_int(params.get("upper2", 255), 255)))
    l3 = max(0, min(255, safe_int(params.get("lower3", 0), 0)))
    u3 = max(0, min(255, safe_int(params.get("upper3", 255), 255)))
    output_mode = str(params.get("outputMode", "mask")).strip().lower()

    if output_mode == "masked_image":
        code = [
            f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
            f"    _src = {var} if {var}.ndim == 2 else {var}[:, :, 0]",
            f"    _mask = cv2.inRange(_src, np.array([{l1}], dtype=np.uint8), np.array([{u1}], dtype=np.uint8))",
            "    _masked = cv2.bitwise_and(_src, _src, mask=_mask)",
            f"    {var} = _masked[:, :, np.newaxis] if {var}.ndim == 3 else _masked",
            f"elif {var}.shape[2] == 4:",
            f"    _bgr = {var}[:, :, :3]",
            f"    _alpha = {var}[:, :, 3]",
            f"    _lower = np.array([{l1}, {l2}, {l3}], dtype=np.uint8)",
            f"    _upper = np.array([{u1}, {u2}, {u3}], dtype=np.uint8)",
            "    _mask = cv2.inRange(_bgr, _lower, _upper)",
            "    _masked_bgr = cv2.bitwise_and(_bgr, _bgr, mask=_mask)",
            "    _masked_alpha = cv2.bitwise_and(_alpha, _alpha, mask=_mask)",
            f"    {var} = np.dstack([_masked_bgr, _masked_alpha])",
            "else:",
            f"    _lower = np.array([{l1}, {l2}, {l3}], dtype=np.uint8)",
            f"    _upper = np.array([{u1}, {u2}, {u3}], dtype=np.uint8)",
            f"    _mask = cv2.inRange({var}, _lower, _upper)",
            f"    {var} = cv2.bitwise_and({var}, {var}, mask=_mask)",
        ]
    else:
        code = [
            f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
            f"    _src = {var} if {var}.ndim == 2 else {var}[:, :, 0]",
            f"    {var} = cv2.inRange(_src, np.array([{l1}], dtype=np.uint8), np.array([{u1}], dtype=np.uint8))",
            "else:",
            f"    _src = {var}[:, :, :3] if {var}.shape[2] == 4 else {var}",
            f"    _lower = np.array([{l1}, {l2}, {l3}], dtype=np.uint8)",
            f"    _upper = np.array([{u1}, {u2}, {u3}], dtype=np.uint8)",
            f"    {var} = cv2.inRange(_src, _lower, _upper)",
        ]
    return code, True


@register("thresholding_applyborders")
def _borders(params: dict, var: str) -> tuple[list[str], bool]:
    top = max(0, safe_int(params.get("borderTop", 0), 0))
    bottom = max(0, safe_int(params.get("borderBottom", 0), 0))
    left = max(0, safe_int(params.get("borderLeft", 0), 0))
    right = max(0, safe_int(params.get("borderRight", 0), 0))
    all_sides = params.get("border_all_sides")
    if all_sides is not None:
        val = max(0, safe_int(all_sides, 0))
        top, bottom, left, right = val, val, val, val
    btype_str = str(params.get("border_type", "CONSTANT")).upper()
    btype = BORDER_TYPE_MAP.get(btype_str, "cv2.BORDER_CONSTANT")
    color = _get_bgr_color(params, default="#000000")
    code = [
        f"_is_1ch_3d = {var}.ndim == 3 and {var}.shape[2] == 1",
    ]
    if btype_str == "CONSTANT":
        code.extend(
            [
                f"_border_val = {color} + (255,) if ({var}.ndim == 3 and {var}.shape[2] == 4) else "
                f"(0 if ({var}.ndim == 2 or _is_1ch_3d) else {color})",
                f"{var} = cv2.copyMakeBorder({var}, {top}, {bottom}, {left}, {right}, {btype}, value=_border_val)",
            ]
        )
    else:
        code.append(f"{var} = cv2.copyMakeBorder({var}, {top}, {bottom}, {left}, {right}, {btype})")
    code.extend(
        [
            f"if _is_1ch_3d and {var}.ndim == 2:",
            f"    {var} = {var}[..., None]",
        ]
    )
    return code, False


@register("border_for_all")
def _border_all(params: dict, var: str) -> tuple[list[str], bool]:
    return ["# border_for_all configuration handled in apply borders"], False


# ── Sobel Derivatives & Laplacian ─────────────────────────────────────────────
@register("sobelderivatives_soblederivate")
def _sobel(params: dict, var: str) -> tuple[list[str], bool]:
    # Same as the SobelDerivative operator: grayscale input, uint8 output via convertScaleAbs
    ddepth = safe_int(params.get("ddepth", 0), 0) or cv2.CV_64F
    direction = str(params.get("type", "HORIZONTAL")).upper()
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        "else:",
        f"    _gray = {var}",
    ]
    if direction == "HORIZONTAL":
        code.append(f"{var} = cv2.convertScaleAbs(cv2.Sobel(_gray, {ddepth}, 1, 0))")
    elif direction == "VERTICAL":
        code.append(f"{var} = cv2.convertScaleAbs(cv2.Sobel(_gray, {ddepth}, 0, 1))")
    else:
        code.append(
            f"{var} = cv2.convertScaleAbs(np.hypot(cv2.Sobel(_gray, {ddepth}, 1, 0), cv2.Sobel(_gray, {ddepth}, 0, 1)))"
        )
    return code, True


@register("sobelderivatives_scharrderivate")
def _scharr(params: dict, var: str) -> tuple[list[str], bool]:
    # Same as the ScharrDerivative operator: grayscale input, uint8 output via convertScaleAbs
    ddepth = safe_int(params.get("ddepth", 0), 0) or cv2.CV_64F
    direction = str(params.get("type", "HORIZONTAL")).upper()
    dx, dy = (1, 0) if direction == "HORIZONTAL" else (0, 1)
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        "else:",
        f"    _gray = {var}",
        f"{var} = cv2.convertScaleAbs(cv2.Scharr(_gray, {ddepth}, {dx}, {dy}))",
    ]
    return code, False


@register("sobelderivatives_prewittoperator")
def _prewitt(params: dict, var: str) -> tuple[list[str], bool]:
    # Same as the PrewittOperator: grayscale input, magnitude clipped to 0-255
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        "else:",
        f"    _gray = {var}",
        "_kx = np.array([[-1, 0, 1], [-1, 0, 1], [-1, 0, 1]], dtype=np.float64)",
        "_ky = np.array([[-1, -1, -1], [0, 0, 0], [1, 1, 1]], dtype=np.float64)",
        "_gx = cv2.filter2D(_gray, cv2.CV_64F, _kx)",
        "_gy = cv2.filter2D(_gray, cv2.CV_64F, _ky)",
        f"{var} = np.minimum(np.hypot(_gx, _gy), 255).astype(np.uint8)",
    ]
    return code, True


@register("sobelderivatives_robertsoperator")
def _roberts(params: dict, var: str) -> tuple[list[str], bool]:
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        "else:",
        f"    _gray = {var}",
        "_kx = np.array([[1, 0], [0, -1]], dtype=np.float64)",
        "_ky = np.array([[0, 1], [-1, 0]], dtype=np.float64)",
        "_gx = cv2.filter2D(_gray, cv2.CV_64F, _kx)",
        "_gy = cv2.filter2D(_gray, cv2.CV_64F, _ky)",
        "_mag = np.hypot(_gx, _gy)",
        f"{var} = np.minimum(_mag, 255).astype(np.uint8)",
    ]
    return code, True


@register("laplacian")
def _filtering_laplacian(params: dict, var: str) -> tuple[list[str], bool]:
    ksize = safe_int(params.get("ksize", 1), 1)
    # Mirrors filtering Laplacian: grayscale input, 64-bit result, absolute value
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    {var} = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        f"{var} = np.uint8(np.absolute(cv2.Laplacian({var}, cv2.CV_64F, ksize={ksize})))",
    ]
    return code, True


@register("transformation_laplacian")
def _transformation_laplacian(params: dict, var: str) -> tuple[list[str], bool]:
    ksize = safe_int(params.get("ksize", 1), 1)
    ddepth = safe_int(params.get("ddepth", -1), -1)
    # Mirrors transformation Laplacian: ddepth -1 on uint8 uses a 64-bit result so
    # negative edges are kept, then convertScaleAbs takes the absolute value
    ddepth_expr = f"cv2.CV_64F if np.issubdtype({var}.dtype, np.integer) else -1" if ddepth == -1 else str(ddepth)
    code = [
        f"_ddepth = {ddepth_expr}",
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _filtered = cv2.convertScaleAbs(cv2.Laplacian({var}[:, :, :3], _ddepth, ksize={ksize}))",
        "    _alpha = (",
        f"        cv2.convertScaleAbs({var}[:, :, 3], alpha=1 / 257) if {var}.dtype == np.uint16 else {var}[:, :, 3]",
        "    )",
        f"    {var} = np.dstack((_filtered, _alpha))",
        "else:",
        f"    _had_singleton = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"    {var} = cv2.convertScaleAbs(cv2.Laplacian({var}, _ddepth, ksize={ksize}))",
        f"    if _had_singleton and {var}.ndim == 2:",
        f"        {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


# ── Transformation ────────────────────────────────────────────────────────────
@register("transformation_minenclosing")
def _min_enclosing(params: dict, var: str) -> tuple[list[str], bool]:
    geometry = str(params.get("geometry", "ROTATED_BOX")).upper()
    if geometry not in ("ROTATED_BOX", "ENCLOSING_CIRCLE", "FIT_ELLIPSE", "ALL_SHAPES"):
        geometry = "ROTATED_BOX"
    min_area = max(0, min(100000, safe_int(params.get("min_area", 50), 50)))
    thickness = max(1, min(20, safe_int(params.get("thickness", 2), 2)))
    sc_raw = params.get("show_contours", False)
    show_contours = sc_raw == "TRUE" if isinstance(sc_raw, str) else bool(sc_raw)
    box_bgr = _get_bgr_color(params, key="box_color", default="#00ffff")
    circle_bgr = _get_bgr_color(params, key="circle_color", default="#ff00ff")
    ellipse_bgr = _get_bgr_color(params, key="ellipse_color", default="#ffff00")

    gray_box_col = int(sum(box_bgr) / len(box_bgr))
    gray_circ_col = int(sum(circle_bgr) / len(circle_bgr))
    gray_ell_col = int(sum(ellipse_bgr) / len(ellipse_bgr))

    code = [
        f"if {var}.ndim == 2:",
        f"    _gray = {var}",
        f"    {var} = {var}.copy()",
        f"    _box_col = {gray_box_col}",
        f"    _circ_col = {gray_circ_col}",
        f"    _ell_col = {gray_ell_col}",
        "    _cnt_col = 128",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"    {var} = {var}.copy()",
        f"    _box_col = {gray_box_col}",
        f"    _circ_col = {gray_circ_col}",
        f"    _ell_col = {gray_ell_col}",
        "    _cnt_col = 128",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = {var}.copy()",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGRA2GRAY)",
        f"    _box_col = (*{box_bgr}, 255)",
        f"    _circ_col = (*{circle_bgr}, 255)",
        f"    _ell_col = (*{ellipse_bgr}, 255)",
        "    _cnt_col = (128, 128, 128, 255)",
        "else:",
        f"    {var} = {var}.copy()",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY)",
        f"    _box_col = {box_bgr}",
        f"    _circ_col = {circle_bgr}",
        f"    _ell_col = {ellipse_bgr}",
        "    _cnt_col = (128, 128, 128)",
        "_contours, _ = cv2.findContours(_gray, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)",
        "for _c in _contours:",
        f"    if cv2.contourArea(_c) < {min_area} or len(_c) < 3:",
        "        continue",
    ]
    if show_contours:
        code.append(f"    cv2.drawContours({var}, [_c], -1, _cnt_col, 1)")

    if geometry in ("ROTATED_BOX", "ALL_SHAPES"):
        code.extend(
            [
                "    try:",
                "        _rect = cv2.minAreaRect(_c)",
                "        _box = cv2.boxPoints(_rect)",
                "        _box_pts = np.int32(np.round(_box))",
                f"        cv2.drawContours({var}, [_box_pts], 0, _box_col, {thickness})",
                "    except cv2.error:",
                "        pass",
            ]
        )
    if geometry in ("ENCLOSING_CIRCLE", "ALL_SHAPES"):
        code.extend(
            [
                "    try:",
                "        (_cx, _cy), _rad = cv2.minEnclosingCircle(_c)",
                "        _center = (int(round(_cx)), int(round(_cy)))",
                f"        cv2.circle({var}, _center, int(round(_rad)), _circ_col, {thickness})",
                "    except cv2.error:",
                "        pass",
            ]
        )
    if geometry in ("FIT_ELLIPSE", "ALL_SHAPES"):
        code.extend(
            [
                "    if len(_c) >= 5:",
                "        try:",
                "            _ellipse = cv2.fitEllipse(_c)",
                f"            cv2.ellipse({var}, _ellipse, _ell_col, {thickness})",
                "        except cv2.error:",
                "            pass",
            ]
        )
    return code, True


@register("transformation_convexhull")
def _convexhull(params: dict, var: str) -> tuple[list[str], bool]:
    mode = str(params.get("mode", "HULL_AND_DEFECTS")).upper()
    if mode not in ("HULL_ONLY", "HULL_AND_DEFECTS"):
        mode = "HULL_AND_DEFECTS"
    min_area = max(0, min(100000, safe_int(params.get("min_area", 50), 50)))
    min_defect_depth = max(0.0, min(500.0, safe_float(params.get("min_defect_depth", 5.0), 5.0)))
    thickness = max(1, min(20, safe_int(params.get("thickness", 2), 2)))
    sc_raw = params.get("show_contours", False)
    show_contours = sc_raw == "TRUE" if isinstance(sc_raw, str) else bool(sc_raw)
    hull_bgr = _get_bgr_color(params, key="hull_color", default="#00ffff")
    defect_bgr = _get_bgr_color(params, key="defect_color", default="#ff0000")
    defect_radius = max(3, thickness * 2)

    gray_hull_col = int(sum(hull_bgr) / len(hull_bgr))
    gray_def_col = int(sum(defect_bgr) / len(defect_bgr))

    code = [
        f"{var} = {var}.copy()",
        f"if {var}.ndim == 2:",
        f"    _gray = {var}",
        f"    _hull_col = {gray_hull_col}",
        f"    _def_col = {gray_def_col}",
    ]
    if show_contours:
        code.append("    _cnt_col = 200")
    code.extend(
        [
            f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
            f"    _gray = {var}[:, :, 0]",
            f"    _hull_col = {gray_hull_col}",
            f"    _def_col = {gray_def_col}",
        ]
    )
    if show_contours:
        code.append("    _cnt_col = 200")
    code.extend(
        [
            f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
            f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGRA2GRAY)",
            f"    _hull_col = (*{hull_bgr}, 255)",
            f"    _def_col = (*{defect_bgr}, 255)",
        ]
    )
    if show_contours:
        code.append("    _cnt_col = (200, 200, 200, 255)")
    code.extend(
        [
            "else:",
            f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY)",
            f"    _hull_col = {hull_bgr}",
            f"    _def_col = {defect_bgr}",
        ]
    )
    if show_contours:
        code.append("    _cnt_col = (200, 200, 200)")

    code.extend(
        [
            "_contours, _ = cv2.findContours(_gray, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)",
            "for _c in _contours:",
            f"    if cv2.contourArea(_c) < {min_area} or len(_c) < 3:",
            "        continue",
        ]
    )
    if show_contours:
        code.append(f"    cv2.drawContours({var}, [_c], -1, _cnt_col, 1)")
    code.extend(
        [
            "    try:",
            "        _hull_pts = cv2.convexHull(_c, returnPoints=True)",
            f"        cv2.drawContours({var}, [_hull_pts], -1, _hull_col, {thickness})",
            "    except cv2.error:",
            "        continue",
        ]
    )
    if mode == "HULL_AND_DEFECTS":
        code.extend(
            [
                "    if len(_c) >= 4:",
                "        try:",
                "            _hull_idx = cv2.convexHull(_c, returnPoints=False)",
                "            if _hull_idx is not None and len(_hull_idx) >= 3:",
                "                _hull_idx = np.sort(_hull_idx, axis=0)",
                "                _defects = cv2.convexityDefects(_c, _hull_idx)",
                "                if _defects is not None:",
                "                    for _d in _defects:",
                "                        _, _, _far_i, _d_fixed = _d[0]",
                f"                        if (_d_fixed / 256.0) >= {min_defect_depth}:",
                "                            _far_pt = tuple(map(int, _c[_far_i][0]))",
                f"                            cv2.circle({var}, _far_pt, {defect_radius}, _def_col, -1)",
                "        except cv2.error:",
                "            pass",
            ]
        )
    return code, True


@register("transformation_skeletonization")
def _skeletonization(params: dict, var: str) -> tuple[list[str], bool]:
    from app.operators.transformation.skeletonization import parse_skeletonization_params

    cfg = parse_skeletonization_params(params)
    elem_code = cfg["struct_elem_code"]
    ksize = cfg["kernel_size"]
    thresh = cfg["threshold"]
    invert = cfg["invert"]
    mode = cfg["output_mode"]
    color = cfg["bgr_color"]
    gray_col = cfg["gray_col"]
    max_loop_limit = cfg["max_loop_limit"]

    code = [
        f"if {var}.ndim == 2:",
        f"    _sk_gray = {var}",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _sk_gray = {var}[:, :, 0]",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _sk_gray = cv2.cvtColor({var}, cv2.COLOR_BGRA2GRAY)",
        "else:",
        f"    _sk_gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY)",
        f"_, _sk_bin = cv2.threshold(_sk_gray, {thresh}, 255, cv2.THRESH_BINARY)",
    ]
    if invert:
        code.append("_sk_bin = cv2.bitwise_not(_sk_bin)")

    code.extend(
        [
            f"_sk_elem = cv2.getStructuringElement({elem_code}, ({ksize}, {ksize}))",
            "_sk_out = np.zeros_like(_sk_bin)",
            "if cv2.countNonZero(_sk_bin) > 0:",
            "    _sk_curr = _sk_bin.copy()",
            "    _sk_i = 0",
            "    while True:",
            "        _sk_eroded = cv2.erode(_sk_curr, _sk_elem)",
            "        _sk_opened = cv2.dilate(_sk_eroded, _sk_elem)",
            "        _sk_diff = cv2.subtract(_sk_curr, _sk_opened)",
            "        _sk_out = cv2.bitwise_or(_sk_out, _sk_diff)",
            "        _sk_curr = _sk_eroded",
            "        _sk_i += 1",
            f"        if cv2.countNonZero(_sk_curr) == 0 or _sk_i >= {max_loop_limit}:",
            "            break",
        ]
    )

    if mode == "OVERLAY":
        code.extend(
            [
                f"{var} = {var}.copy()",
                f"if {var}.ndim == 2:",
                f"    {var}[_sk_out > 0] = {gray_col}",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
                f"    {var}[_sk_out > 0, 0] = {gray_col}",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
                f"    {var}[_sk_out > 0, :3] = {color}",
                f"    {var}[_sk_out > 0, 3] = 255",
                "else:",
                f"    {var}[_sk_out > 0] = {color}",
            ]
        )
    else:
        code.extend(
            [
                f"if {var}.ndim == 2:",
                f"    {var} = _sk_out",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
                f"    {var} = _sk_out[:, :, np.newaxis]",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
                f"    _sk_alpha = {var}[:, :, 3].copy()",
                "    _sk_alpha[_sk_out > 0] = 255",
                f"    {var} = np.dstack((cv2.cvtColor(_sk_out, cv2.COLOR_GRAY2BGR), _sk_alpha))",
                "else:",
                f"    {var} = cv2.cvtColor(_sk_out, cv2.COLOR_GRAY2BGR)",
            ]
        )
    return code, True


@register("transformation_distance")
def _distance_transform(params: dict, var: str) -> tuple[list[str], bool]:
    dist_type_name = str(params.get("type", "DIST_L2")).upper()
    dist_type = DIST_TYPE_MAP.get(dist_type_name, "cv2.DIST_L2")
    mask_size = safe_int(params.get("maskSize", 5), 5)
    mask_size = mask_size if mask_size in (3, 5) else 5
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"elif {var}.ndim == 3:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        "else:",
        f"    _gray = {var}",
        "_, _bin = cv2.threshold(_gray, 127, 255, cv2.THRESH_BINARY)",
        f"_dt = cv2.distanceTransform(_bin, {dist_type}, {mask_size})",
        # Mirrors DistanceTransform: normalize as float, then truncate to uint8
        f"{var} = cv2.normalize(_dt, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)",
    ]
    return code, True


# ── Augmentation ──────────────────────────────────────────────────────────────


@register("augmentation_lensdistortion")
def _lensdistortion(params: dict, var: str) -> tuple[list[str], bool]:
    k1 = max(-1.0, min(1.0, safe_float(params.get("k1", 0.3), 0.3)))
    k2 = max(-1.0, min(1.0, safe_float(params.get("k2", 0.0), 0.0)))
    zoom = max(0.5, min(2.0, safe_float(params.get("zoom", 1.0), 1.0)))
    border_key = str(params.get("border_mode", "CONSTANT")).upper()
    border_const = BORDER_TYPE_MAP.get(border_key, "cv2.BORDER_CONSTANT")

    code = [
        f"_ld_h, _ld_w = {var}.shape[:2]",
        "_ld_cx, _ld_cy = (_ld_w - 1) / 2.0, (_ld_h - 1) / 2.0",
        "_ld_nx, _ld_ny = max(_ld_cx, 1.0), max(_ld_cy, 1.0)",
        "_ld_xs = (np.arange(_ld_w, dtype=np.float32) - _ld_cx) / _ld_nx",
        "_ld_ys = (np.arange(_ld_h, dtype=np.float32) - _ld_cy) / _ld_ny",
        "_ld_gx, _ld_gy = np.meshgrid(_ld_xs, _ld_ys)",
        "_ld_r2 = _ld_gx * _ld_gx + _ld_gy * _ld_gy",
        f"_ld_fac = (1.0 + {k1} * _ld_r2 + {k2} * _ld_r2 * _ld_r2) / {zoom}",
        "_ld_mx = (_ld_gx * _ld_fac) * _ld_nx + _ld_cx",
        "_ld_my = (_ld_gy * _ld_fac) * _ld_ny + _ld_cy",
        f"_ld_ch1 = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"{var} = cv2.remap({var}, _ld_mx, _ld_my, interpolation=cv2.INTER_LINEAR, borderMode={border_const})",
        f"if _ld_ch1 and {var}.ndim == 2:",
        f"    {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


@register("augmentation_posterize")
def _posterize(params: dict, var: str) -> tuple[list[str], bool]:
    from app.operators.augmentation.posterize import normalize_posterize_params

    mode, bits, threshold = normalize_posterize_params(params)
    mask = (0xFF << (8 - bits)) & 0xFF

    code = [
        f"_ps_has_alpha = {var}.ndim == 3 and {var}.shape[2] == 4",
        f"_ps_work = {var}[:, :, :3].copy() if _ps_has_alpha else {var}.copy()",
    ]
    if mode in ("POSTERIZE", "BOTH"):
        code.append(f"_ps_work = (_ps_work & np.uint8({mask})).astype(np.uint8)")
    if mode in ("SOLARIZE", "BOTH"):
        code.append(f"_ps_work = np.where(_ps_work >= {threshold}, 255 - _ps_work, _ps_work).astype(np.uint8)")
    code.append(f"{var} = np.dstack((_ps_work, {var}[:, :, 3])) if _ps_has_alpha else _ps_work")
    return code, True


@register("augmentation_cutout")
def _cutout(params: dict, var: str) -> tuple[list[str], bool]:
    num_holes = max(1, min(20, safe_int(params.get("num_holes", 1), 1)))
    hole_size = max(4, min(512, safe_int(params.get("hole_size", 32), 32)))
    fill_mode = str(params.get("fill_mode", "CONSTANT")).upper()
    if fill_mode not in ("CONSTANT", "RANDOM_NOISE", "MEAN"):
        fill_mode = "CONSTANT"

    color = _get_bgr_color(params, key="fill_color", default="#000000")
    gray_col = int(round(0.114 * color[0] + 0.587 * color[1] + 0.299 * color[2]))
    seed = safe_int(params.get("seed", 0), 0)

    half = hole_size // 2
    rem = hole_size - half

    code = [
        f"{var} = {var}.copy()",
        f"_h, _w = {var}.shape[:2]",
    ]
    if seed > 0:
        code.append(f"_rng = np.random.default_rng({seed})")
    else:
        code.append("_rng = np.random.default_rng()")

    if fill_mode == "MEAN":
        code.extend(
            [
                f"if {var}.ndim == 2:",
                f"    _mean_val = int(round(float(np.mean({var}))))",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
                f"    _mean_val = int(round(float(np.mean({var}[:, :, 0]))))",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
                f"    _mean_val = [int(round(float(np.mean({var}[:, :, c])))) for c in range(3)]",
                "else:",
                f"    _mean_val = [int(round(float(np.mean({var}[:, :, c])))) for c in range(3)]",
            ]
        )

    code.extend(
        [
            f"for _ in range({num_holes}):",
            "    _cx = int(_rng.integers(0, _w))",
            "    _cy = int(_rng.integers(0, _h))",
            f"    _x1 = max(0, _cx - {half})",
            f"    _y1 = max(0, _cy - {half})",
            f"    _x2 = min(_w, _cx + {rem})",
            f"    _y2 = min(_h, _cy + {rem})",
            "    if _x2 <= _x1 or _y2 <= _y1:",
            "        continue",
            "    _ph = _y2 - _y1",
            "    _pw = _x2 - _x1",
        ]
    )

    if fill_mode == "CONSTANT":
        code.extend(
            [
                f"    if {var}.ndim == 2:",
                f"        {var}[_y1:_y2, _x1:_x2] = {gray_col}",
                f"    elif {var}.ndim == 3 and {var}.shape[2] == 1:",
                f"        {var}[_y1:_y2, _x1:_x2, 0] = {gray_col}",
                f"    elif {var}.ndim == 3 and {var}.shape[2] == 4:",
                f"        {var}[_y1:_y2, _x1:_x2, :3] = {color}",
                "    else:",
                f"        {var}[_y1:_y2, _x1:_x2] = {color}",
            ]
        )
    elif fill_mode == "RANDOM_NOISE":
        code.extend(
            [
                f"    if {var}.ndim == 2:",
                f"        {var}[_y1:_y2, _x1:_x2] = _rng.integers(0, 256, size=(_ph, _pw), dtype=np.uint8)",
                f"    elif {var}.ndim == 3 and {var}.shape[2] == 1:",
                f"        {var}[_y1:_y2, _x1:_x2] = _rng.integers(0, 256, size=(_ph, _pw, 1), dtype=np.uint8)",
                f"    elif {var}.ndim == 3 and {var}.shape[2] == 4:",
                f"        {var}[_y1:_y2, _x1:_x2, :3] = _rng.integers(0, 256, size=(_ph, _pw, 3), dtype=np.uint8)",
                "    else:",
                f"        {var}[_y1:_y2, _x1:_x2] = _rng.integers(0, 256, size=(_ph, _pw, 3), dtype=np.uint8)",
            ]
        )
    elif fill_mode == "MEAN":
        code.extend(
            [
                f"    if {var}.ndim == 2:",
                f"        {var}[_y1:_y2, _x1:_x2] = _mean_val",
                f"    elif {var}.ndim == 3 and {var}.shape[2] == 1:",
                f"        {var}[_y1:_y2, _x1:_x2, 0] = _mean_val",
                f"    elif {var}.ndim == 3 and {var}.shape[2] == 4:",
                f"        {var}[_y1:_y2, _x1:_x2, :3] = _mean_val",
                "    else:",
                f"        {var}[_y1:_y2, _x1:_x2] = _mean_val",
            ]
        )

    return code, True


@register("augmentation_gaussiannoise")
def _gaussian_noise(params: dict, var: str) -> tuple[list[str], bool]:
    mean = safe_float(params.get("mean", 0.0), 0.0)
    # Accept both the block param ("sigma") and the legacy name ("std")
    sigma = safe_float(params.get("sigma", params.get("std", 25.0)), 25.0)
    sigma = max(1.0, sigma)
    seed = params.get("seed")
    seed_expr = "None" if seed is None else f"int({seed!r})"
    # Mirrors GaussianNoise: noise only on BGR, alpha preserved, seeded RNG
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _alpha = {var}[:, :, 3].copy()",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGRA2BGR)",
        "else:",
        "    _alpha = None",
        f"_rng = np.random.default_rng({seed_expr})",
        f"_noise = _rng.normal({mean}, {sigma}, {var}.shape).astype(np.float32)",
        f"{var} = np.clip({var}.astype(np.float32) + _noise, 0, 255).astype(np.uint8)",
        "if _alpha is not None:",
        f"    {var} = np.dstack([{var}, _alpha])",
    ]
    return code, True


@register("augmentation_saltpeppernoise")
def _salt_pepper(params: dict, var: str) -> tuple[list[str], bool]:
    # Accept both the block param ("density") and the legacy name ("amount")
    density = safe_float(params.get("density", params.get("amount", 0.05)), 0.05)
    density = max(0.0, min(1.0, density))
    seed = params.get("seed")
    seed_expr = "None" if seed is None else f"int({seed!r})"
    # Mirrors SaltPepperNoise: noise only on BGR, alpha preserved, spatial pixel counts
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _alpha = {var}[:, :, 3].copy()",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGRA2BGR)",
        "else:",
        "    _alpha = None",
        f"_rng = np.random.default_rng({seed_expr})",
        f"_result = {var}.copy()",
        f"_total_pixels = {var}.shape[0] * {var}.shape[1]",
        f"_num_affected = int(_total_pixels * {density})",
        "_num_affected -= _num_affected % 2",
        "_flat_indices = _rng.choice(_total_pixels, _num_affected, replace=False)",
        "_salt_flat = _flat_indices[:_num_affected // 2]",
        "_pepper_flat = _flat_indices[_num_affected // 2:]",
        f"_salt_rows, _salt_cols = np.unravel_index(_salt_flat, ({var}.shape[0], {var}.shape[1]))",
        f"_pepper_rows, _pepper_cols = np.unravel_index(_pepper_flat, ({var}.shape[0], {var}.shape[1]))",
        "_result[_salt_rows, _salt_cols] = 255",
        "_result[_pepper_rows, _pepper_cols] = 0",
        f"{var} = _result",
        "if _alpha is not None:",
        f"    {var} = np.dstack([{var}, _alpha])",
    ]
    return code, True


@register("augmentation_sepiafilter")
def _sepia(params: dict, var: str) -> tuple[list[str], bool]:
    # Same steps as the SepiaFilter operator: the matrix is in BGR order, the result is
    # blended with the original by intensity, and the alpha channel is kept
    intensity = max(0.0, min(1.0, safe_float(params.get("intensity", 1.0), 1.0)))
    if intensity == 0.0:
        return [f"{var} = {var}.copy()"], False
    code = [
        "_sepia_alpha = None",
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _sepia_alpha = {var}[:, :, 3].copy()",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGRA2BGR)",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    {var} = cv2.cvtColor({var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        f"elif {var}.ndim == 2:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_GRAY2BGR)",
        "_sepia_matrix = np.array([",
        "    [0.131, 0.534, 0.272],",
        "    [0.168, 0.686, 0.349],",
        "    [0.189, 0.769, 0.393]",
        "], dtype=np.float32)",
        f"_sepia_src = {var}.astype(np.float32)",
        "_sepia = np.clip(cv2.transform(_sepia_src, _sepia_matrix), 0, 255)",
        f"{var} = ((1.0 - {intensity}) * _sepia_src + {intensity} * _sepia).astype(np.uint8)",
        "if _sepia_alpha is not None:",
        f"    {var} = cv2.merge([{var}[:, :, 0], {var}[:, :, 1], {var}[:, :, 2], _sepia_alpha])",
    ]
    return code, True


@register("augmentation_vignette")
def _vignette(params: dict, var: str) -> tuple[list[str], bool]:
    radius = max(0.1, min(2.0, safe_float(params.get("radius", 0.8), 0.8)))
    intensity = max(0.0, min(1.0, safe_float(params.get("intensity", 0.6), 0.6)))
    if intensity == 0.0:
        return [f"{var} = {var}.copy()"], False

    code = [
        f"{var} = {var}.copy()",
        f"_h, _w = {var}.shape[:2]",
        f"_sigma_x = max(1.0, float(_w) * {radius} / 2.0)",
        f"_sigma_y = max(1.0, float(_h) * {radius} / 2.0)",
        "_kx = cv2.getGaussianKernel(_w, _sigma_x).astype(np.float32)",
        "_ky = cv2.getGaussianKernel(_h, _sigma_y).astype(np.float32)",
        "_max_x = float(_kx.max())",
        "_nx = (_kx / _max_x) if _max_x > 0 else np.ones_like(_kx)",
        "_max_y = float(_ky.max())",
        "_ny = (_ky / _max_y) if _max_y > 0 else np.ones_like(_ky)",
        "_nx_T = _nx.T",
        f"_res = np.empty_like({var})",
        f"_one_minus = np.float32(1.0 - {intensity})",
        f"_inv_scale = np.float32({intensity})",
        f"if {var}.ndim == 2:",
        "    for _y in range(_h):",
        "        _rf = _one_minus + (_inv_scale * float(_ny[_y, 0])) * _nx_T",
        f"        _res[_y] = np.clip({var}[_y].astype(np.float32) * _rf, 0, 255).astype(np.uint8)",
        f"    {var} = _res",
        f"elif {var}.shape[2] == 1:",
        "    for _y in range(_h):",
        "        _rf = _one_minus + (_inv_scale * float(_ny[_y, 0])) * _nx_T",
        f"        _res[_y, :, 0] = np.clip({var}[_y, :, 0].astype(np.float32) * _rf, 0, 255).astype(np.uint8)",
        f"    {var} = _res",
        f"elif {var}.shape[2] == 4:",
        f"    _res[:, :, 3] = {var}[:, :, 3]",
        "    for _y in range(_h):",
        "        _rf = _one_minus + (_inv_scale * float(_ny[_y, 0])) * _nx_T",
        (
            f"        _res[_y, :, :3] = np.clip("
            f"{var}[_y, :, :3].astype(np.float32) * _rf[:, :, np.newaxis], 0, 255).astype(np.uint8)"
        ),
        f"    {var} = _res",
        "else:",
        "    for _y in range(_h):",
        "        _rf = _one_minus + (_inv_scale * float(_ny[_y, 0])) * _nx_T",
        f"        _res[_y] = np.clip({var}[_y].astype(np.float32) * _rf[:, :, np.newaxis], 0, 255).astype(np.uint8)",
        f"    {var} = _res",
    ]
    return code, True


@register("augmentation_motionblur")
def _motionblur(params: dict, var: str) -> tuple[list[str], bool]:
    kernel_size = safe_int(params.get("kernel_size", 15), 15)
    kernel_size = max(3, min(61, kernel_size))
    if kernel_size % 2 == 0:
        kernel_size += 1
    angle = safe_float(params.get("angle", 0.0), 0.0) % 360.0

    code = [
        f"_mb_k = {kernel_size}",
        "_mb_kernel = np.zeros((_mb_k, _mb_k), dtype=np.float32)",
        "_mb_kernel[_mb_k // 2, :] = 1.0",
    ]
    if angle != 0.0:
        code.extend(
            [
                f"_mb_rot_mat = cv2.getRotationMatrix2D(((_mb_k - 1) / 2.0, (_mb_k - 1) / 2.0), {angle}, 1.0)",
                "_mb_kernel = cv2.warpAffine(_mb_kernel, _mb_rot_mat, (_mb_k, _mb_k))",
            ]
        )
    code.extend(
        [
            "_mb_k_sum = float(np.sum(_mb_kernel))",
            "if _mb_k_sum > 0:",
            "    _mb_kernel /= _mb_k_sum",
            "else:",
            "    _mb_kernel[_mb_k // 2, _mb_k // 2] = 1.0",
            f"if {var}.ndim == 2:",
            f"    {var} = cv2.filter2D({var}, -1, _mb_kernel)",
            f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
            f"    {var} = cv2.filter2D({var}[:, :, 0], -1, _mb_kernel)[:, :, np.newaxis]",
            f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
            f"    _mb_bgr = cv2.filter2D({var}[:, :, :3], -1, _mb_kernel)",
            f"    {var} = np.dstack((_mb_bgr, {var}[:, :, 3]))",
            "else:",
            f"    {var} = cv2.filter2D({var}, -1, _mb_kernel)",
        ]
    )
    return code, True


@register("augmentation_pixelate")
def _pixelate(params: dict, var: str) -> tuple[list[str], bool]:
    from app.operators.augmentation.pixelate import normalize_pixelate_block_size

    block_size = normalize_pixelate_block_size(params.get("block_size", 12), 12)
    code = [
        f"_px_h, _px_w = {var}.shape[:2]",
        f"_px_sw, _px_sh = max(1, _px_w // {block_size}), max(1, _px_h // {block_size})",
        f"if {var}.ndim == 2:",
        f"    _px_s = cv2.resize({var}, (_px_sw, _px_sh), interpolation=cv2.INTER_AREA)",
        f"    {var} = cv2.resize(_px_s, (_px_w, _px_h), interpolation=cv2.INTER_NEAREST)",
        f"elif {var}.shape[2] == 1:",
        f"    _px_s = cv2.resize({var}[:, :, 0], (_px_sw, _px_sh), interpolation=cv2.INTER_AREA)",
        f"    {var} = cv2.resize(_px_s, (_px_w, _px_h), interpolation=cv2.INTER_NEAREST)[:, :, np.newaxis]",
        f"elif {var}.shape[2] == 4:",
        f"    _px_s = cv2.resize({var}[:, :, :3], (_px_sw, _px_sh), interpolation=cv2.INTER_AREA)",
        "    _px_bgr = cv2.resize(_px_s, (_px_w, _px_h), interpolation=cv2.INTER_NEAREST)",
        f"    {var} = np.dstack((_px_bgr, {var}[:, :, 3]))",
        "else:",
        f"    _px_s = cv2.resize({var}, (_px_sw, _px_sh), interpolation=cv2.INTER_AREA)",
        f"    {var} = cv2.resize(_px_s, (_px_w, _px_h), interpolation=cv2.INTER_NEAREST)",
    ]
    return code, True


# ── Segmentation ──────────────────────────────────────────────────────────────
@register("segmentation_kmeans")
def _kmeans(params: dict, var: str) -> tuple[list[str], bool]:
    k = safe_int(params.get("k", 3), 3)
    max_iter = safe_int(params.get("max_iter", 100), 100)
    eps = safe_float(params.get("epsilon", 0.2), 0.2)
    attempts = safe_int(params.get("attempts", 3), 3)
    seed = safe_int(params.get("seed", 0), 0)
    # Clamp to the same bounds as KMeansSegmentation
    k = max(2, min(10, k))
    max_iter = max(1, min(500, max_iter))
    eps = max(0.01, min(10.0, eps))
    attempts = max(1, min(10, attempts))
    seed = max(0, min(99999, seed))
    # Mirrors KMeansSegmentation: BGRA to BGR, gray to BGR
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGRA2BGR)",
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        f"_data = {var}.reshape((-1, 3)).astype(np.float32)",
        f"if _data.shape[0] < {k}:",
        f'    raise ValueError(f"Requested {k} clusters, but the image has only {{_data.shape[0]}} pixels.")',
        f"_criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, {max_iter}, {eps})",
        f"cv2.setRNGSeed({seed})",  # <-- ADD THIS LINE BACK RIGHT HERE!
        f"_, _labels, _centers = cv2.kmeans(_data, {k}, None, _criteria, {attempts}, cv2.KMEANS_RANDOM_CENTERS)",
        f"{var} = _centers[_labels.flatten()].reshape({var}.shape).astype(np.uint8)",
    ]
    return code, True


@register("segmentation_meanshift")
def _meanshift(params: dict, var: str) -> tuple[list[str], bool]:
    sp = safe_int(params.get("sp", 21), 21)
    sr = safe_int(params.get("sr", 51), 51)
    max_level = safe_int(params.get("maxLevel", 1), 1)
    # Clamp to the same bounds as MeanShiftSegmentation
    sp = max(1, min(sp, 200))
    sr = max(1, min(sr, 300))
    max_level = max(0, min(max_level, 4))
    # Mirrors MeanShiftSegmentation: BGRA to BGR, gray to BGR, and processing
    # happens on a max 800px working copy that is upscaled afterwards
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGRA2BGR)",
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        f"_h, _w = {var}.shape[:2]",
        "_scale = min(800 / _w, 800 / _h, 1.0)",
        "if _scale < 1.0:",
        "    _working = cv2.resize(",
        f"        {var}, (max(1, int(_w * _scale)), max(1, int(_h * _scale))), interpolation=cv2.INTER_AREA",
        "    )",
        "else:",
        f"    _working = {var}.copy()",
        f"_small = cv2.pyrMeanShiftFiltering(_working, sp={sp}, sr={sr}, maxLevel={max_level})",
        "if _scale < 1.0:",
        f"    {var} = cv2.resize(_small, (_w, _h), interpolation=cv2.INTER_LINEAR)",
        "else:",
        f"    {var} = _small",
    ]
    return code, False


@register("segmentation_watershed")
def _watershed(params: dict, var: str) -> tuple[list[str], bool]:
    fg_thresh = safe_float(params.get("foreground_threshold", 0.5), 0.5)
    # Clamp to the same bounds as Watershed
    fg_thresh = max(0.1, min(0.9, fg_thresh))
    # Mirrors Watershed: BGRA to BGR, gray to BGR, and a dilated boundary marker
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGRA2BGR)",
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        f"_gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY)",
        "_, _thresh = cv2.threshold(_gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)",
        "_kernel = np.ones((3, 3), np.uint8)",
        "_opening = cv2.morphologyEx(_thresh, cv2.MORPH_OPEN, _kernel, iterations=2)",
        "_sure_bg = cv2.dilate(_opening, _kernel, iterations=3)",
        "_dist = cv2.distanceTransform(_opening, cv2.DIST_L2, 5)",
        "if _dist.max() == 0:",
        f"    {var} = {var}.copy()",
        "else:",
        f"    _, _sure_fg = cv2.threshold(_dist, {fg_thresh} * _dist.max(), 255, 0)",
        "    _sure_fg = np.uint8(_sure_fg)",
        "    _unknown = cv2.subtract(_sure_bg, _sure_fg)",
        "    _, _markers = cv2.connectedComponents(_sure_fg)",
        "    _markers = _markers + 1",
        "    _markers[_unknown == 255] = 0",
        f"    _markers = cv2.watershed({var}, _markers)",
        f"    _result = {var}.copy()",
        "    _thick_boundary = cv2.dilate((_markers == -1).astype(np.uint8), np.ones((5, 5), np.uint8))",
        "    _result[_thick_boundary == 1] = [0, 0, 255]",
        f"    {var} = _result",
    ]
    return code, True


@register("segmentation_grabcut")
def _grabcut(params: dict, var: str) -> tuple[list[str], bool]:
    from app.operators.segmentation.grabcut import GRABCUT_SEED

    margin_pct = max(5, min(45, safe_int(params.get("margin_percent", 10), 10)))
    iterations = max(1, min(10, safe_int(params.get("iterations", 3), 3)))
    output_mode = str(params.get("output_mode", "FOREGROUND")).upper()
    if output_mode not in ("FOREGROUND", "MASK", "OVERLAY"):
        output_mode = "FOREGROUND"
    color_bgr = _get_bgr_color(params, key="overlay_color", default="#00ff00")

    code = [
        f"_gc_h, _gc_w = {var}.shape[:2]",
        f"if {var}.ndim == 2:",
        f"    _gc_bgr = cv2.cvtColor({var}, cv2.COLOR_GRAY2BGR)",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gc_bgr = cv2.cvtColor({var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _gc_bgr = {var}[:, :, :3].copy()",
        "else:",
        f"    _gc_bgr = {var}",
        f"_gc_mx = max(1, int(round(_gc_w * {margin_pct} / 100.0)))",
        f"_gc_my = max(1, int(round(_gc_h * {margin_pct} / 100.0)))",
        "_gc_rw = min(max(2, _gc_w - 2 * _gc_mx), _gc_w - _gc_mx - 1)",
        "_gc_rh = min(max(2, _gc_h - 2 * _gc_my), _gc_h - _gc_my - 1)",
        "_gc_rect = (_gc_mx, _gc_my, max(1, _gc_rw), max(1, _gc_rh))",
        "_gc_mask = np.zeros((_gc_h, _gc_w), np.uint8)",
        "_gc_bgd = np.zeros((1, 65), np.float64)",
        "_gc_fgd = np.zeros((1, 65), np.float64)",
        f"cv2.setRNGSeed({GRABCUT_SEED})",
        f"cv2.grabCut(_gc_bgr, _gc_mask, _gc_rect, _gc_bgd, _gc_fgd, {iterations}, cv2.GC_INIT_WITH_RECT)",
        "_gc_fg = np.where((_gc_mask == cv2.GC_FGD) | (_gc_mask == cv2.GC_PR_FGD), np.uint8(255), np.uint8(0))",
    ]
    if output_mode == "MASK":
        code.extend(
            [
                f"if {var}.ndim == 2:",
                f"    {var} = _gc_fg",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
                f"    {var} = _gc_fg[:, :, np.newaxis]",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
                f"    {var} = np.dstack((cv2.cvtColor(_gc_fg, cv2.COLOR_GRAY2BGR), {var}[:, :, 3]))",
                "else:",
                f"    {var} = cv2.cvtColor(_gc_fg, cv2.COLOR_GRAY2BGR)",
            ]
        )
    elif output_mode == "OVERLAY":
        code.extend(
            [
                "_gc_tinted = _gc_bgr.copy()",
                "_gc_bool = _gc_fg > 0",
                f"_gc_arr = np.array({list(color_bgr)!r}, dtype=np.float32)",
                "_gc_blend = _gc_tinted[_gc_bool].astype(np.float32) * 0.6 + _gc_arr * 0.4",
                "_gc_tinted[_gc_bool] = np.clip(_gc_blend, 0, 255).astype(np.uint8)",
                f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
                f"    {var} = np.dstack((_gc_tinted, {var}[:, :, 3]))",
                "else:",
                f"    {var} = _gc_tinted",
            ]
        )
    else:
        code.extend(
            [
                "_gc_bool = _gc_fg > 0",
                f"if {var}.ndim == 2:",
                f"    _gc_out = np.zeros_like({var})",
                f"    _gc_out[_gc_bool] = {var}[_gc_bool]",
                f"    {var} = _gc_out",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
                f"    _gc_out = np.zeros_like({var})",
                f"    _gc_out[_gc_bool, 0] = {var}[_gc_bool, 0]",
                f"    {var} = _gc_out",
                f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
                "    _gc_out = np.zeros_like(_gc_bgr)",
                "    _gc_out[_gc_bool] = _gc_bgr[_gc_bool]",
                f"    {var} = np.dstack((_gc_out, {var}[:, :, 3]))",
                "else:",
                f"    _gc_out = np.zeros_like({var})",
                f"    _gc_out[_gc_bool] = {var}[_gc_bool]",
                f"    {var} = _gc_out",
            ]
        )
    return code, True


@register("segmentation_connectedcomponents")
def _connected_components(params: dict, var: str) -> tuple[list[str], bool]:
    connectivity = safe_int(params.get("connectivity", 8), 8)
    if connectivity not in (4, 8):
        connectivity = 8

    output_mode = str(params.get("output_mode", "COLOR_MAP")).upper()
    if output_mode not in ("COLOR_MAP", "BOUNDING_BOX", "CENTROID"):
        output_mode = "COLOR_MAP"

    raw_inv = params.get("invert", False)
    invert = raw_inv == "TRUE" if isinstance(raw_inv, str) else bool(raw_inv)

    threshold = safe_int(params.get("threshold", 0), 0)
    threshold = max(0, min(255, threshold))

    min_area = safe_int(params.get("min_area", 50), 50)
    min_area = max(0, min(100000, min_area))

    color = _get_bgr_color(params, default="#00ffff")
    thickness = safe_int(params.get("thickness", 2), 2)
    thickness = max(1, min(20, thickness))

    code = [
        f"if {var}.ndim == 2:",
        f"    _gray = {var}",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGRA2GRAY)",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 3:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY)",
        "else:",
        f"    _gray = {var}[:, :, 0]",
        f"_binary = (_gray > {threshold}).astype(np.uint8) * 255",
    ]
    if invert:
        code.append("_binary = cv2.bitwise_not(_binary)")

    code.append(
        f"_num_labels, _labels, _stats, _centroids = "
        f"cv2.connectedComponentsWithStats(_binary, connectivity={connectivity})"
    )

    if output_mode == "COLOR_MAP":
        code.extend(
            [
                "if _num_labels <= 1:",
                "    _res = np.zeros((*_gray.shape[:2], 3), dtype=np.uint8)",
                "else:",
                "    _colors = np.zeros((_num_labels, 3), dtype=np.uint8)",
                "    for _i in range(1, _num_labels):",
                f"        if _stats[_i, cv2.CC_STAT_AREA] >= {min_area}:",
                "            _colors[_i] = [(_i * 37) % 180, 255 - ((_i * 53) % 89), 255 - ((_i * 71) % 83)]",
                "    _lut = cv2.cvtColor(_colors[None, :, :], cv2.COLOR_HSV2BGR)[0]",
                "    _lut[0] = [0, 0, 0]",
                "    for _i in range(1, _num_labels):",
                f"        if _stats[_i, cv2.CC_STAT_AREA] < {min_area}:",
                "            _lut[_i] = [0, 0, 0]",
                "    _res = _lut[_labels]",
                f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
                f"    {var} = np.concatenate([_res, {var}[:, :, 3:4]], axis=2)",
                "else:",
                f"    {var} = _res",
            ]
        )
    elif output_mode == "BOUNDING_BOX":
        code.extend(
            [
                f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
                f"    {var} = cv2.cvtColor(_gray, cv2.COLOR_GRAY2BGR)",
                "else:",
                f"    {var} = {var}.copy()",
                f"_draw_color = (*{color}, 255) if {var}.ndim == 3 and {var}.shape[2] == 4 else {color}",
                "for _i in range(1, _num_labels):",
                f"    if _stats[_i, cv2.CC_STAT_AREA] >= {min_area}:",
                "        _x = int(_stats[_i, cv2.CC_STAT_LEFT])",
                "        _y = int(_stats[_i, cv2.CC_STAT_TOP])",
                "        _w = int(_stats[_i, cv2.CC_STAT_WIDTH])",
                "        _h = int(_stats[_i, cv2.CC_STAT_HEIGHT])",
                f"        cv2.rectangle({var}, (_x, _y), (_x + _w, _y + _h), _draw_color, {thickness})",
            ]
        )
    else:  # CENTROID
        code.extend(
            [
                f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
                f"    {var} = cv2.cvtColor(_gray, cv2.COLOR_GRAY2BGR)",
                "else:",
                f"    {var} = {var}.copy()",
                f"_draw_color = (*{color}, 255) if {var}.ndim == 3 and {var}.shape[2] == 4 else {color}",
                f"_radius = max(3, {thickness} * 2)",
                "for _i in range(1, _num_labels):",
                f"    if _stats[_i, cv2.CC_STAT_AREA] >= {min_area}:",
                "        _cx = int(round(_centroids[_i, 0]))",
                "        _cy = int(round(_centroids[_i, 1]))",
                f"        cv2.circle({var}, (_cx, _cy), _radius, _draw_color, -1)",
            ]
        )

    return code, True


# ── Frequency Domain ──────────────────────────────────────────────────────────
@register("frequency_dftspectrum")
def _dft_spectrum(params: dict, var: str) -> tuple[list[str], bool]:
    # Mirrors DftSpectrum: grayscale, centred DFT, optional log scale, stretched to 0-255
    log_scale = safe_bool(params.get("log_scale", True), True)
    code = [
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGRA2GRAY)",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 3:",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY)",
        f"elif {var}.ndim == 3:",
        f"    {var} = {var}[:, :, 0]",
        f"_magnitude = np.abs(np.fft.fftshift(np.fft.fft2({var}.astype(np.float64))))",
    ]
    if log_scale:
        code.append("_magnitude = np.log1p(_magnitude)")
    code += [
        "_peak = _magnitude.max()",
        "if _peak > 0:",
        f"    {var} = np.round(_magnitude / _peak * 255).astype(np.uint8)",
        "else:",
        f"    {var} = np.zeros(_magnitude.shape, dtype=np.uint8)",
    ]
    return code, True


@register("frequency_filter")
def _frequency_filter(params: dict, var: str) -> tuple[list[str], bool]:
    # Mirrors FrequencyFilter: per-channel DFT, centred ideal/Gaussian/Butterworth mask, alpha kept
    from app.operators.frequency.frequency_filter import (
        DEFAULT_CUTOFF,
        DEFAULT_ORDER,
        HIGH_PASS_TOLERANCE,
        parse_cutoff,
        parse_order,
    )

    filter_type = str(params.get("filter_type", "LOW_PASS")).upper()
    if filter_type not in ("LOW_PASS", "HIGH_PASS"):
        filter_type = "LOW_PASS"
    shape = str(params.get("shape", "GAUSSIAN")).upper()
    if shape not in ("IDEAL", "GAUSSIAN", "BUTTERWORTH"):
        shape = "GAUSSIAN"
    cutoff = parse_cutoff(params.get("cutoff", DEFAULT_CUTOFF))
    order = parse_order(params.get("order", DEFAULT_ORDER))
    code = [
        "_alpha = None",
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _alpha = {var}[:, :, 3:4]",
        f"    {var} = {var}[:, :, :3]",
        f"_rows, _cols = {var}.shape[:2]",
        "_y = np.fft.ifftshift(np.arange(_rows) - _rows // 2)[:, np.newaxis]",
        "_dist_sq = _y**2 + np.arange(_cols // 2 + 1) ** 2",
    ]
    if shape == "IDEAL":
        code.append(f"_mask = _dist_sq <= {cutoff} ** 2")
    elif shape == "BUTTERWORTH":
        code += [
            'with np.errstate(over="ignore"):',
            f"    _mask = 1.0 / (1.0 + (_dist_sq / ({cutoff} ** 2)) ** {order})",
        ]
    else:
        code.append(f"_mask = np.exp(-_dist_sq / (2.0 * {cutoff} ** 2))")
    if filter_type == "HIGH_PASS":
        code.append("_mask = 1.0 - _mask")
    code += [
        f"_chans = {var}[:, :, np.newaxis] if {var}.ndim == 2 else {var}",
        "_mask = _mask.astype(np.float32)",
        "_filtered = np.empty(_chans.shape, dtype=np.float32)",
        "for _c in range(_chans.shape[2]):",
        "    _spec = np.fft.rfft2(_chans[:, :, _c]) * _mask",
        "    _filtered[:, :, _c] = np.fft.irfft2(_spec, s=(_rows, _cols))",
    ]
    if filter_type == "HIGH_PASS":
        code += [
            "_low, _high = _filtered.min(), _filtered.max()",
            "_filtered = (_filtered - _low) * (255 / (_high - _low)) "
            f"if _high - _low > {HIGH_PASS_TOLERANCE} else np.zeros_like(_filtered)",
        ]
    code += [
        "_out = np.clip(np.round(_filtered), 0, 255).astype(np.uint8)",
        f"if {var}.ndim == 2:",
        "    _out = _out[:, :, 0]",
        "if _alpha is not None:",
        "    _out = np.concatenate([_out, _alpha], axis=2)",
        f"{var} = _out",
    ]
    return code, True


# ── Detection ─────────────────────────────────────────────────────────────────
@register("detection_cornerdetection")
def _cornerdetection(params: dict, var: str) -> tuple[list[str], bool]:
    method = str(params.get("method", "SHI_TOMASI")).upper()
    if method not in ("SHI_TOMASI", "HARRIS"):
        method = "SHI_TOMASI"
    use_harris = method == "HARRIS"

    max_corners = safe_int(params.get("maxCorners", 50), 50)
    max_corners = max(1, min(1000, max_corners))

    quality_level = safe_float(params.get("qualityLevel", 0.01), 0.01)
    quality_level = max(0.001, min(1.0, quality_level))

    min_distance = safe_float(params.get("minDistance", 10.0), 10.0)
    min_distance = max(1.0, min(500.0, min_distance))

    block_size = safe_int(params.get("blockSize", 3), 3)
    if block_size < 3:
        block_size = 3
    elif block_size % 2 == 0:
        block_size += 1
    block_size = min(31, block_size)

    k = safe_float(params.get("k", 0.04), 0.04)
    k = max(0.01, min(0.2, k))

    radius = safe_int(params.get("radius", 4), 4)
    radius = max(1, min(50, radius))

    thickness = safe_int(params.get("thickness", -1), -1)
    if thickness != -1 and thickness < 1:
        thickness = -1

    color = _get_bgr_color(params, default="#ff0000")

    code = [
        f"if {var}.ndim == 2:",
        f"    _gray = {var}",
        f"    {var} = cv2.cvtColor({var}, cv2.COLOR_GRAY2BGR)",
        f"    _draw_color = {color}",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        f"    {var} = cv2.cvtColor(_gray, cv2.COLOR_GRAY2BGR)",
        f"    _draw_color = {color}",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGRA2GRAY)",
        f"    _draw_color = (*{color}, 255)",
        "else:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY)",
        f"    _draw_color = {color}",
        "_corners = cv2.goodFeaturesToTrack(",
        f"    _gray, maxCorners={max_corners}, qualityLevel={quality_level}, minDistance={min_distance},",
        f"    blockSize={block_size}, useHarrisDetector={use_harris}, k={k}",
        ")",
        "if _corners is not None:",
        "    for _pt in _corners:",
        "        _x, _y = map(int, _pt.ravel())",
        f"        cv2.circle({var}, (_x, _y), {radius}, _draw_color, {thickness})",
    ]
    return code, False


@register("detection_orb")
def _orb_detection(params: dict, var: str) -> tuple[list[str], bool]:
    nfeatures = safe_int(params.get("nfeatures", 500), 500)
    nfeatures = max(10, min(2000, nfeatures))

    scale_factor = safe_float(params.get("scaleFactor", 1.2), 1.2)
    scale_factor = max(1.05, min(2.0, scale_factor))

    nlevels = safe_int(params.get("nlevels", 8), 8)
    nlevels = max(1, min(16, nlevels))

    edge_threshold = safe_int(params.get("edgeThreshold", 31), 31)
    edge_threshold = max(2, min(64, edge_threshold))

    fast_threshold = safe_int(params.get("fastThreshold", 20), 20)
    fast_threshold = max(1, min(100, fast_threshold))

    score_type_str = str(params.get("scoreType", "HARRIS_SCORE")).upper()
    score_type = "cv2.ORB_FAST_SCORE" if score_type_str == "FAST_SCORE" else "cv2.ORB_HARRIS_SCORE"

    draw_rich = params.get("drawRichKeypoints", True)
    is_rich = draw_rich.lower() in ("true", "1", "yes") if isinstance(draw_rich, str) else bool(draw_rich)

    flags = "cv2.DRAW_MATCHES_FLAGS_DRAW_RICH_KEYPOINTS" if is_rich else "cv2.DRAW_MATCHES_FLAGS_DEFAULT"

    color_key = "color" if "color" in params else "rgbcolors_input"
    color = _get_bgr_color(params, key=color_key, default="#00ff00")

    code = [
        f"if {var}.ndim == 2:",
        f"    _gray = {var}",
        f"    _canvas = cv2.cvtColor({var}, cv2.COLOR_GRAY2BGR)",
        f"    _draw_color = {color}",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        "    _canvas = cv2.cvtColor(_gray, cv2.COLOR_GRAY2BGR)",
        f"    _draw_color = {color}",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGRA2GRAY)",
        f"    _canvas = {var}.copy()",
        f"    _draw_color = (*{color}, 255)",
        "else:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY)",
        f"    _canvas = {var}.copy()",
        f"    _draw_color = {color}",
        "_min_dim = min(_gray.shape[:2])",
        "_max_edge = max(2, min(_min_dim // 2, 64))",
        f"_edge_threshold = max(2, min(_max_edge, {edge_threshold}))",
        "_max_levels = 1",
        "_cur_dim = _min_dim / _edge_threshold",
        f"while _cur_dim >= {scale_factor} and _max_levels < 16:",
        f"    _cur_dim /= {scale_factor}",
        "    _max_levels += 1",
        f"_nlevels = max(1, min({nlevels}, _max_levels))",
        "_orb = cv2.ORB_create(",
        f"    nfeatures={nfeatures}, scaleFactor={scale_factor}, nlevels=_nlevels,",
        "    edgeThreshold=_edge_threshold, firstLevel=0, WTA_K=2,",
        f"    scoreType={score_type}, patchSize=_edge_threshold, fastThreshold={fast_threshold},",
        ")",
        "_keypoints = _orb.detect(_gray, None)",
        "if _keypoints:",
        f"    {var} = cv2.drawKeypoints(_canvas, _keypoints, None, color=_draw_color, flags={flags})",
        "else:",
        f"    {var} = _canvas",
    ]
    return code, False


@register("detection_eyedetection")
def _eyedetection(params: dict, var: str) -> tuple[list[str], bool]:
    sf = safe_float(params.get("scaleFactor", 1.1), 1.1)
    mn = safe_int(params.get("minNeighbors", 5), 5)
    mw = safe_int(params.get("minWidth", 10), 10)
    mh = safe_int(params.get("minHeight", 10), 10)
    color = _get_bgr_color(params, default="#00ff00")
    thickness = safe_int(params.get("thickness", 2), 2)
    code = [
        "_eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye.xml')",
        (
            f"_gray = {var}[:, :, 0] if ({var}.ndim == 3 and {var}.shape[2] == 1) else "
            f"(cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY) "
            f"if {var}.ndim == 3 else {var})"
        ),
        "_eq = cv2.equalizeHist(_gray)",
        f"_eyes = _eye_cascade.detectMultiScale(_eq, scaleFactor={sf}, minNeighbors={mn}, minSize=({mw}, {mh}))",
        # Mirrors the detector: with no detections the image comes back unchanged,
        # otherwise gray input becomes BGR and boxes on BGRA are opaque
        "if len(_eyes) > 0:",
        f"    if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"        {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        "    " + _draw_color_line(color, var),
        "    for (_x, _y, _w, _h) in _eyes:",
        f"        cv2.rectangle({var}, (_x, _y), (_x + _w, _y + _h), _color, {thickness})",
    ]
    return code, False


@register("detection_facedetection")
def _facedetection(params: dict, var: str) -> tuple[list[str], bool]:
    sf = safe_float(params.get("scaleFactor", 1.1), 1.1)
    mn = safe_int(params.get("minNeighbors", 5), 5)
    mw = safe_int(params.get("minWidth", 30), 30)
    mh = safe_int(params.get("minHeight", 30), 30)
    color = _get_bgr_color(params, default="#00ff00")
    thickness = safe_int(params.get("thickness", 2), 2)
    code = [
        "_face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')",
        (
            f"_gray = {var}[:, :, 0] if ({var}.ndim == 3 and {var}.shape[2] == 1) else "
            f"(cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY) "
            f"if {var}.ndim == 3 else {var})"
        ),
        "_eq = cv2.equalizeHist(_gray)",
        f"_faces = _face_cascade.detectMultiScale(_eq, scaleFactor={sf}, minNeighbors={mn}, minSize=({mw}, {mh}))",
        # Mirrors the detector: with no detections the image comes back unchanged,
        # otherwise gray input becomes BGR and boxes on BGRA are opaque
        "if len(_faces) > 0:",
        f"    if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"        {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        "    " + _draw_color_line(color, var),
        "    for (_x, _y, _w, _h) in _faces:",
        f"        cv2.rectangle({var}, (_x, _y), (_x + _w, _y + _h), _color, {thickness})",
    ]
    return code, False


@register("detection_smiledetection")
def _smiledetection(params: dict, var: str) -> tuple[list[str], bool]:
    sf = safe_float(params.get("scaleFactor", 1.1), 1.1)
    mn = safe_int(params.get("minNeighbors", 5), 5)
    mw = safe_int(params.get("minWidth", 30), 30)
    mh = safe_int(params.get("minHeight", 30), 30)
    color = _get_bgr_color(params, default="#00ff00")
    face_color = (0, 100, 255) if color == (255, 100, 0) else (255, 100, 0)
    thickness = safe_int(params.get("thickness", 2), 2)
    draw_faces_raw = params.get("drawFaceBoxes", False)
    draw_faces = draw_faces_raw == "TRUE" if isinstance(draw_faces_raw, str) else bool(draw_faces_raw)
    code = [
        "_face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')",
        "_smile_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_smile.xml')",
        (
            f"_gray = {var}[:, :, 0] if ({var}.ndim == 3 and {var}.shape[2] == 1) else "
            f"(cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY) "
            f"if {var}.ndim == 3 else {var})"
        ),
        f"_faces = _face_cascade.detectMultiScale(_gray, scaleFactor={sf}, minNeighbors={mn}, minSize=({mw}, {mh}))",
        f"if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"    {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        _draw_color_line(color, var),
    ]
    if draw_faces:
        code.append(f"_face_color = {face_color} + ((255,) if {var}.ndim == 3 and {var}.shape[2] == 4 else ())")
    code.extend(
        [
            "for (_x, _y, _w, _h) in _faces:",
            "    _roi_y = _y + int(_h * 0.6)",
            "    _smile_roi = _gray[_roi_y : _y + _h, _x : _x + _w]",
            (
                f"    _smiles = _smile_cascade.detectMultiScale("
                f"_smile_roi, scaleFactor={sf}, minNeighbors={mn}, minSize=({mw} // 2, {mh} // 2))"
            ),
            "    for (_sx, _sy, _sw, _sh) in _smiles:",
            (
                f"        cv2.rectangle("
                f"{var}, (_x + _sx, _roi_y + _sy), (_x + _sx + _sw, _roi_y + _sy + _sh), _color, {thickness})"
            ),
        ]
    )
    if draw_faces:
        code.append(f"    cv2.rectangle({var}, (_x, _y), (_x + _w, _y + _h), _face_color, {thickness})")
    return code, False


@register("detection_qrcodedetection")
def _qrcodedetection(params: dict, var: str) -> tuple[list[str], bool]:
    box_color = _get_bgr_color(params, default="#00e676")
    thickness = safe_int(params.get("thickness", 3), 3)
    thickness = max(1, min(10, thickness))
    draw_label_raw = params.get("drawLabel", True)
    draw_label = (
        draw_label_raw.strip().upper() in ("TRUE", "1", "YES")
        if isinstance(draw_label_raw, str)
        else bool(draw_label_raw)
    )
    text_color = hex_to_bgr(str(params.get("textColor", "#ffffff")))

    code = [
        "_qr_detector = cv2.QRCodeDetector()",
        (
            f"_gray = {var}[:, :, 0] if ({var}.ndim == 3 and {var}.shape[2] == 1) else "
            f"(cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY if {var}.shape[2] == 3 else cv2.COLOR_BGRA2GRAY) "
            f"if {var}.ndim == 3 else {var})"
        ),
        "_h, _w = _gray.shape[:2]",
        "_qr_list = []",
        "# Pass 1: Raw grayscale detection",
        "_ret, _decoded_info, _points, _ = _qr_detector.detectAndDecodeMulti(_gray)",
        "if _ret and _points is not None and len(_points) > 0:",
        "    for _text, _p in zip(_decoded_info, _points):",
        "        _p_arr = np.asarray(_p, dtype=np.float32).reshape(-1, 2)",
        "        if len(_p_arr) == 4 and _text:",
        "            _qr_list.append((str(_text), _p_arr))",
        "if not _qr_list:",
        "    _text, _single_pts, _ = _qr_detector.detectAndDecode(_gray)",
        "    if _single_pts is not None and len(_single_pts) > 0 and _text:",
        "        _p_arr = np.asarray(_single_pts, dtype=np.float32).reshape(-1, 2)",
        "        if len(_p_arr) == 4:",
        "            _qr_list.append((str(_text), _p_arr))",
        "# Pass 2: Quiet-zone padding fallback for tightly-cropped codes",
        "if not _qr_list:",
        "    _pad = max(24, int(min(_h, _w) * 0.1))",
        "    _padded = cv2.copyMakeBorder(_gray, _pad, _pad, _pad, _pad, cv2.BORDER_CONSTANT, value=255)",
        "    _ret, _decoded_info, _points, _ = _qr_detector.detectAndDecodeMulti(_padded)",
        "    if _ret and _points is not None and len(_points) > 0:",
        "        for _text, _p in zip(_decoded_info, _points):",
        "            _p_arr = np.asarray(_p, dtype=np.float32).reshape(-1, 2)",
        "            if len(_p_arr) == 4 and _text:",
        "                _p_unpad = np.clip(_p_arr - _pad, [0, 0], [_w - 1, _h - 1])",
        "                _qr_list.append((str(_text), _p_unpad))",
        "    if not _qr_list:",
        "        _text, _single_pts, _ = _qr_detector.detectAndDecode(_padded)",
        "        if _single_pts is not None and len(_single_pts) > 0 and _text:",
        "            _p_arr = np.asarray(_single_pts, dtype=np.float32).reshape(-1, 2)",
        "            if len(_p_arr) == 4:",
        "                _p_unpad = np.clip(_p_arr - _pad, [0, 0], [_w - 1, _h - 1])",
        "                _qr_list.append((str(_text), _p_unpad))",
        "# Pass 3: Otsu binarization fallback for anti-aliased/low-contrast codes",
        "if not _qr_list:",
        "    _pad = max(24, int(min(_h, _w) * 0.1))",
        "    _, _thresh = cv2.threshold(_gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)",
        "    _padded_t = cv2.copyMakeBorder(_thresh, _pad, _pad, _pad, _pad, cv2.BORDER_CONSTANT, value=255)",
        "    _ret, _decoded_info, _points, _ = _qr_detector.detectAndDecodeMulti(_padded_t)",
        "    if _ret and _points is not None and len(_points) > 0:",
        "        for _text, _p in zip(_decoded_info, _points):",
        "            _p_arr = np.asarray(_p, dtype=np.float32).reshape(-1, 2)",
        "            if len(_p_arr) == 4 and _text:",
        "                _p_unpad = np.clip(_p_arr - _pad, [0, 0], [_w - 1, _h - 1])",
        "                _qr_list.append((str(_text), _p_unpad))",
        "    if not _qr_list:",
        "        _text, _single_pts, _ = _qr_detector.detectAndDecode(_padded_t)",
        "        if _single_pts is not None and len(_single_pts) > 0 and _text:",
        "            _p_arr = np.asarray(_single_pts, dtype=np.float32).reshape(-1, 2)",
        "            if len(_p_arr) == 4:",
        "                _p_unpad = np.clip(_p_arr - _pad, [0, 0], [_w - 1, _h - 1])",
        "                _qr_list.append((str(_text), _p_unpad))",
        "if len(_qr_list) > 0:",
        f"    if {var}.ndim == 2 or ({var}.ndim == 3 and {var}.shape[2] == 1):",
        f"        {var} = cv2.cvtColor({var} if {var}.ndim == 2 else {var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        "    " + _draw_color_line(box_color, var),
        f"    _text_color = {text_color}",
        f"    if {var}.ndim == 3 and {var}.shape[2] == 4:",
        "        _text_color = (*_text_color, 255)",
        "    for _text, _pts in _qr_list:",
        "        _pts_int = _pts.astype(np.int32)",
        f"        cv2.polylines({var}, [_pts_int], True, _color, {thickness}, cv2.LINE_AA)",
        f"        _radius = max(3, {thickness} + 1)",
        "        for _pt in _pts_int:",
        f"            cv2.circle({var}, (int(_pt[0]), int(_pt[1])), _radius, _color, -1, cv2.LINE_AA)",
    ]
    if draw_label:
        code.extend(
            [
                "        _lbl = f'QR: {_text}' if _text else 'QR Code'",
                "        if len(_lbl) > 35:",
                "            _lbl = _lbl[:32] + '...'",
                "        (_lw, _lh), _base = cv2.getTextSize(_lbl, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)",
                "        _top_idx = int(np.argmin(_pts[:, 1]))",
                "        _top_x, _top_y = int(_pts[_top_idx, 0]), int(_pts[_top_idx, 1])",
                "        _lbl_h = _lh + _base + 8",
                "        if _top_y >= _lbl_h + 2:",
                "            _by1 = _top_y - _lbl_h",
                "            _by2 = _top_y - 2",
                "        else:",
                f"            _by1 = min({var}.shape[0] - _lbl_h, _top_y + 4)",
                "            _by2 = _by1 + _lbl_h",
                f"        _bx1 = max(0, min({var}.shape[1] - _lw - 8, _top_x))",
                f"        _bx2 = min({var}.shape[1], _bx1 + _lw + 8)",
                (f"        _bg_c = (30, 30, 30, 255) if ({var}.ndim == 3 and {var}.shape[2] == 4) else (30, 30, 30)"),
                f"        cv2.rectangle({var}, (_bx1, _by1), (_bx2, _by2), _bg_c, -1)",
                (
                    f"        cv2.putText({var}, _lbl, (_bx1 + 4, _by2 - _base - 2), "
                    "cv2.FONT_HERSHEY_SIMPLEX, 0.45, _text_color, 1, cv2.LINE_AA)"
                ),
            ]
        )
    return code, True


@register("restoration_dehaze")
def _dehaze(params: dict, var: str) -> tuple[list[str], bool]:
    strength = max(0.0, min(1.0, safe_float(params.get("strength", 0.75), 0.75)))
    code = [
        f"if {strength} > 0.0:",
        f"    if {var}.ndim == 2:",
        f"        _dh_bgr = cv2.cvtColor({var}, cv2.COLOR_GRAY2BGR)",
        f"    elif {var}.shape[2] == 1:",
        f"        _dh_bgr = cv2.cvtColor({var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        "    else:",
        f"        _dh_bgr = {var}[:, :, :3]",
        "    _dh_f = _dh_bgr.astype(np.float32) / 255.0",
        "    _dh_atm = np.maximum(np.percentile(_dh_f.reshape(-1, 3), 99.0, axis=0), 0.1)",
        "    _dh_k = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 15))",
        "    _dh_dark = cv2.erode(np.min(_dh_f / _dh_atm, axis=2), _dh_k)",
        f"    _dh_t = np.clip(1.0 - {strength} * 0.95 * _dh_dark, 0.15, 1.0)[:, :, np.newaxis]",
        "    _dh_out = (np.clip((_dh_f - _dh_atm) / _dh_t + _dh_atm, 0.0, 1.0) * 255.0).astype(np.uint8)",
        f"    if {var}.ndim == 2:",
        f"        {var} = cv2.cvtColor(_dh_out, cv2.COLOR_BGR2GRAY)",
        f"    elif {var}.shape[2] == 1:",
        f"        {var} = cv2.cvtColor(_dh_out, cv2.COLOR_BGR2GRAY)[:, :, np.newaxis]",
        f"    elif {var}.shape[2] == 4:",
        f"        {var} = np.dstack((_dh_out, {var}[:, :, 3]))",
        "    else:",
        f"        {var} = _dh_out",
    ]
    return code, True


@register("restoration_shadowhighlight")
def _shadow_highlight(params: dict, var: str) -> tuple[list[str], bool]:
    shadows = max(0.0, min(100.0, safe_float(params.get("shadows", 40.0), 40.0))) / 100.0
    highlights = max(0.0, min(100.0, safe_float(params.get("highlights", 30.0), 30.0))) / 100.0
    code = [
        f"if {shadows} > 0.0 or {highlights} > 0.0:",
        f"    if {var}.ndim == 2:",
        f"        _sh_bgr = cv2.cvtColor({var}, cv2.COLOR_GRAY2BGR)",
        f"    elif {var}.shape[2] == 1:",
        f"        _sh_bgr = cv2.cvtColor({var}[:, :, 0], cv2.COLOR_GRAY2BGR)",
        "    else:",
        f"        _sh_bgr = {var}[:, :, :3]",
        "    _sh_f = _sh_bgr.astype(np.float32) / 255.0",
        "    _sh_lum = 0.114 * _sh_f[:, :, 0] + 0.587 * _sh_f[:, :, 1] + 0.299 * _sh_f[:, :, 2]",
        "    _sh_sm = np.clip(1.0 - _sh_lum * 2.0, 0.0, 1.0)",
        "    _sh_hm = np.clip((_sh_lum - 0.5) * 2.0, 0.0, 1.0)",
        f"    _sh_gain = 1.0 + {shadows} * _sh_sm - {highlights} * 0.25 * _sh_hm",
        "    _sh_out = np.clip(_sh_f * _sh_gain[:, :, np.newaxis] * 255.0, 0, 255).astype(np.uint8)",
        f"    if {var}.ndim == 2:",
        f"        {var} = cv2.cvtColor(_sh_out, cv2.COLOR_BGR2GRAY)",
        f"    elif {var}.shape[2] == 1:",
        f"        {var} = cv2.cvtColor(_sh_out, cv2.COLOR_BGR2GRAY)[:, :, np.newaxis]",
        f"    elif {var}.shape[2] == 4:",
        f"        {var} = np.dstack((_sh_out, {var}[:, :, 3]))",
        "    else:",
        f"        {var} = _sh_out",
    ]
    return code, True


# ── Arithmetic ────────────────────────────────────────────────────────────────
@register("arithmetic_addweighted")
def _add_weighted(params: dict, var: str) -> tuple[list[str], bool]:
    alpha = safe_float(params.get("alpha", 0.5), 0.5)
    beta = safe_float(params.get("beta", 1.0 - alpha), 1.0 - alpha)
    gamma = safe_float(params.get("gamma", 0.0), 0.0)
    code = [
        f"_had_singleton = {var}.ndim == 3 and {var}.shape[2] == 1",
        f"{var} = cv2.addWeighted({var}, {alpha}, {var}, {beta}, {gamma})",
        f"if _had_singleton and {var}.ndim == 2:",
        f"    {var} = {var}[..., None]",
    ]
    return code, False


@register("arithmetic_difference")
def _difference(params: dict, var: str) -> tuple[list[str], bool]:
    # Same steps as ArithmeticDifference: match the second image's size, channels and dtype to the first,
    # then take the absolute difference, keeping the first image's alpha channel.
    code = [
        "if second_image is None:",
        '    raise ValueError("Difference with second image needs a second image: pass --second PATH")',
        "_second = second_image",
        f"if _second.shape[:2] != {var}.shape[:2]:",
        f"    _second = cv2.resize(_second, ({var}.shape[1], {var}.shape[0]), interpolation=cv2.INTER_AREA)",
        f"_ch = 1 if {var}.ndim == 2 else {var}.shape[2]",
        "_ch2 = 1 if _second.ndim == 2 else _second.shape[2]",
        "_codes = {",
        "    (1, 3): cv2.COLOR_GRAY2BGR,",
        "    (1, 4): cv2.COLOR_GRAY2BGRA,",
        "    (3, 1): cv2.COLOR_BGR2GRAY,",
        "    (3, 4): cv2.COLOR_BGR2BGRA,",
        "    (4, 1): cv2.COLOR_BGRA2GRAY,",
        "    (4, 3): cv2.COLOR_BGRA2BGR,",
        "}",
        "if (_ch2, _ch) in _codes:",
        "    _second = cv2.cvtColor(_second, _codes[(_ch2, _ch)])",
        f"if _second.ndim == 2 and {var}.ndim == 3:",
        "    _second = _second[:, :, np.newaxis]",
        f"elif _second.ndim == 3 and {var}.ndim == 2:",
        "    _second = _second[:, :, 0]",
        f"_second = _second.astype({var}.dtype, copy=False)",
        f"if {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    {var} = {var}.copy()",
        f"    {var}[:, :, :3] = cv2.absdiff({var}[:, :, :3], _second[:, :, :3])",
        "else:",
        f"    _had_axis = {var}.ndim == 3",
        f"    {var} = cv2.absdiff(np.ascontiguousarray({var}), np.ascontiguousarray(_second))",
        f"    if _had_axis and {var}.ndim == 2:",
        f"        {var} = {var}[:, :, np.newaxis]",
    ]
    return code, True


@register("detection_templatematch")
def _templatematch(params: dict, var: str) -> tuple[list[str], bool]:
    # Same steps as TemplateMatching: compare in one-channel float32, box the best match if it reaches the threshold
    threshold = safe_float(params.get("threshold", 0.8), 0.8)
    color = _get_bgr_color(params, default="#00ff00")
    thickness = safe_int(params.get("thickness", 2), 2)
    code = [
        "if second_image is None:",
        '    raise ValueError("Template matching needs a second image (the template): pass --second PATH")',
        "def _to_gray_float(img):",
        "    img = img.astype(np.float32)",
        "    if img.ndim == 3 and img.shape[2] == 1:",
        "        return img[:, :, 0]",
        "    if img.ndim == 3:",
        "        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY if img.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)",
        "    return img",
        f"_gray = _to_gray_float({var})",
        "_template = _to_gray_float(second_image)",
        "_th, _tw = _template.shape",
        "if _th > _gray.shape[0] or _tw > _gray.shape[1]:",
        '    raise ValueError("The template must not be bigger than the image")',
        "if _template.min() == _template.max():",
        '    raise ValueError("The template is a single flat colour, so there is no pattern to look for")',
        "_scores = cv2.matchTemplate(_gray, _template, cv2.TM_CCOEFF_NORMED)",
        "_, _best, _, (_x, _y) = cv2.minMaxLoc(_scores)",
        f"if _best >= {threshold}:",
        f"    if {var}.ndim == 2:",
        f"        {var} = cv2.merge([{var}, {var}, {var}])",
        f"    elif {var}.shape[2] == 1:",
        f"        {var} = cv2.merge([{var}[:, :, 0]] * 3)",
        "    else:",
        f"        {var} = {var}.copy()",
        "    " + _draw_color_line(color, var),
        f"    cv2.rectangle({var}, (_x, _y), (_x + _tw, _y + _th), _color, {thickness})",
    ]
    return code, True


@register("detection_blobdetection")
def _blobdetection(params: dict, var: str) -> tuple[list[str], bool]:
    min_thresh = max(0.0, min(254.0, safe_float(params.get("min_threshold", 10.0), 10.0)))
    max_thresh = max(1.0, min(255.0, safe_float(params.get("max_threshold", 200.0), 200.0)))
    if min_thresh > max_thresh:
        min_thresh, max_thresh = max_thresh, min_thresh
    if min_thresh == max_thresh:
        min_thresh = max(0.0, max_thresh - 1.0)

    filter_by_area = safe_bool(params.get("filter_by_area", True), True)
    min_area = max(1.0, min(100000.0, safe_float(params.get("min_area", 20.0), 20.0)))
    max_area = max(1.0, min(100000.0, safe_float(params.get("max_area", 50000.0), 50000.0)))
    if min_area > max_area:
        min_area, max_area = max_area, min_area

    filter_by_circularity = safe_bool(params.get("filter_by_circularity", False), False)
    min_circularity = max(0.01, min(1.0, safe_float(params.get("min_circularity", 0.7), 0.7)))

    filter_by_convexity = safe_bool(params.get("filter_by_convexity", False), False)
    min_convexity = max(0.01, min(1.0, safe_float(params.get("min_convexity", 0.8), 0.8)))

    filter_by_inertia = safe_bool(params.get("filter_by_inertia", False), False)
    min_inertia = max(0.01, min(1.0, safe_float(params.get("min_inertia_ratio", 0.1), 0.1)))

    color = _get_bgr_color(params, default="#00ffff")

    code = [
        "_p = cv2.SimpleBlobDetector_Params()",
        f"_p.minThreshold = {min_thresh}",
        f"_p.maxThreshold = {max_thresh}",
        f"_p.thresholdStep = {min(10.0, (max_thresh - min_thresh) / 2.0)}",
        "_p.filterByColor = False",
        f"_p.filterByArea = {filter_by_area}",
        f"_p.minArea = {min_area}",
        f"_p.maxArea = {max_area}",
        f"_p.filterByCircularity = {filter_by_circularity}",
        f"_p.minCircularity = {min_circularity}",
        f"_p.filterByConvexity = {filter_by_convexity}",
        f"_p.minConvexity = {min_convexity}",
        f"_p.filterByInertia = {filter_by_inertia}",
        f"_p.minInertiaRatio = {min_inertia}",
        "_detector = cv2.SimpleBlobDetector_create(_p)",
        f"if {var}.ndim == 2:",
        f"    _gray = {var}",
        f"    _base = cv2.cvtColor({var}, cv2.COLOR_GRAY2BGR)",
        "    _alpha = None",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 1:",
        f"    _gray = {var}[:, :, 0]",
        "    _base = cv2.cvtColor(_gray, cv2.COLOR_GRAY2BGR)",
        "    _alpha = None",
        f"elif {var}.ndim == 3 and {var}.shape[2] == 4:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGRA2GRAY)",
        f"    _base = cv2.cvtColor({var}, cv2.COLOR_BGRA2BGR)",
        f"    _alpha = {var}[:, :, 3]",
        "else:",
        f"    _gray = cv2.cvtColor({var}, cv2.COLOR_BGR2GRAY)",
        f"    _base = {var}.copy()",
        "    _alpha = None",
        "_kps = _detector.detect(_gray)",
        (
            f"_drawn = cv2.drawKeypoints(_base, _kps, None, color={color}, "
            "flags=cv2.DRAW_MATCHES_FLAGS_DRAW_RICH_KEYPOINTS)"
        ),
        "if _alpha is not None:",
        "    _b, _g, _r = cv2.split(_drawn)",
        f"    {var} = cv2.merge([_b, _g, _r, _alpha])",
        "else:",
        f"    {var} = _drawn",
    ]
    return code, True
