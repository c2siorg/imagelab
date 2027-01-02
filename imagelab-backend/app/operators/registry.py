from app.operators.arithmetic.add_weighted import ArithmeticAddWeighted
from app.operators.arithmetic.difference import ArithmeticDifference
from app.operators.augmentation.cutout import Cutout
from app.operators.augmentation.gaussian_noise import GaussianNoise
from app.operators.augmentation.lens_distortion import LensDistortion
from app.operators.augmentation.motion_blur import MotionBlur
from app.operators.augmentation.pixelate import Pixelate
from app.operators.augmentation.posterize import PosterizeSolarize
from app.operators.augmentation.salt_pepper_noise import SaltPepperNoise
from app.operators.augmentation.sepia_filter import SepiaFilter
from app.operators.augmentation.vignette import VignetteFilter
from app.operators.base import BaseOperator
from app.operators.basic.read_image import ReadImage
from app.operators.basic.write_image import WriteImage
from app.operators.blurring.blur import Blur
from app.operators.blurring.gaussian_blur import GaussianBlur
from app.operators.blurring.median_blur import MedianBlur
from app.operators.blurring.stack_blur import StackBlur
from app.operators.conversions.bgr_to_hsv import BgrToHsv
from app.operators.conversions.bgr_to_lab import BgrToLab
from app.operators.conversions.bgr_to_ycrcb import BgrToYcrcb
from app.operators.conversions.bit_plane_slicing import BitPlaneSlicing
from app.operators.conversions.brightness_and_contrast import BrightnessAndContrast
from app.operators.conversions.channel_split import ChannelSplit
from app.operators.conversions.clahe import ClaheImage
from app.operators.conversions.color_maps import ColorMaps
from app.operators.conversions.color_to_binary import ColorToBinary
from app.operators.conversions.gamma_correction import GammaCorrection
from app.operators.conversions.gray_image import GrayImage
from app.operators.conversions.gray_to_binary import GrayToBinary
from app.operators.conversions.histogram_equalization import HistogramEqualization
from app.operators.conversions.hsv_to_bgr import HsvToBgr
from app.operators.conversions.invert_image import InvertImage
from app.operators.conversions.lab_to_bgr import LabToBgr
from app.operators.conversions.white_balance import WhiteBalance
from app.operators.conversions.ycrcb_to_bgr import YcrcbToBgr
from app.operators.detection.blob_detection import BlobDetection
from app.operators.detection.corner_detection import CornerDetection
from app.operators.detection.eye_detection import EyeDetection
from app.operators.detection.face_detection import FaceDetection
from app.operators.detection.orb_detection import OrbDetection
from app.operators.detection.qrcode_detection import QRCodeDetection
from app.operators.detection.smile_detection import SmileDetection
from app.operators.detection.template_matching import TemplateMatching
from app.operators.drawing.draw_arrow_line import DrawArrowLine
from app.operators.drawing.draw_circle import DrawCircle
from app.operators.drawing.draw_ellipse import DrawEllipse
from app.operators.drawing.draw_line import DrawLine
from app.operators.drawing.draw_rectangle import DrawRectangle
from app.operators.drawing.draw_text import DrawText
from app.operators.drawing.grid_overlay import GridOverlay
from app.operators.filtering.bilateral_filter import BilateralFilter
from app.operators.filtering.box_filter import BoxFilter
from app.operators.filtering.canny_edge import CannyEdge
from app.operators.filtering.contour_detection import ContourDetection
from app.operators.filtering.dilation import Dilation
from app.operators.filtering.edge_preserving import EdgePreservingFilter
from app.operators.filtering.emboss import EmbossFilter
from app.operators.filtering.erosion import Erosion
from app.operators.filtering.gabor_filter import GaborFilter
from app.operators.filtering.high_pass import HighPassFilter
from app.operators.filtering.hough_circles import HoughCircles
from app.operators.filtering.hough_lines import HoughLines
from app.operators.filtering.laplacian import Laplacian as FilteringLaplacian
from app.operators.filtering.lsd import LineSegmentDetector
from app.operators.filtering.morphological import Morphological
from app.operators.filtering.nlm_denoising import NlmDenoising
from app.operators.filtering.pyramid_down import PyramidDown
from app.operators.filtering.pyramid_up import PyramidUp
from app.operators.filtering.sharpen import Sharpen
from app.operators.filtering.stylization import Stylization
from app.operators.filtering.unsharp_mask import UnsharpMask
from app.operators.frequency.dft_spectrum import DftSpectrum
from app.operators.frequency.frequency_filter import FrequencyFilter
from app.operators.geometric.affine_image import AffineImage
from app.operators.geometric.crop_image import CropImage
from app.operators.geometric.perspective_transform import PerspectiveTransform
from app.operators.geometric.reflect_image import ReflectImage
from app.operators.geometric.resize_image import ResizeImage
from app.operators.geometric.rotate_image import RotateImage
from app.operators.geometric.scale_image import ScaleImage
from app.operators.geometric.shear_image import ShearImage
from app.operators.restoration.dehaze import Dehaze
from app.operators.restoration.shadow_highlight import ShadowHighlight
from app.operators.segmentation.connected_components import ConnectedComponents
from app.operators.segmentation.grabcut import GrabCutSegmentation
from app.operators.segmentation.kmeans_segmentation import KMeansSegmentation
from app.operators.segmentation.mean_shift_segmentation import MeanShiftSegmentation
from app.operators.segmentation.watershed import Watershed
from app.operators.sobel_derivatives.prewitt_operator import PrewittOperator
from app.operators.sobel_derivatives.roberts_operator import RobertsOperator
from app.operators.sobel_derivatives.scharr_derivative import ScharrDerivative
from app.operators.sobel_derivatives.sobel_derivative import SobelDerivative
from app.operators.thresholding.adaptive_threshold import AdaptiveThreshold
from app.operators.thresholding.apply_borders import ApplyBorders
from app.operators.thresholding.apply_threshold import ApplyThreshold
from app.operators.thresholding.in_range import InRangeThreshold
from app.operators.thresholding.otsu_threshold import OtsuThreshold
from app.operators.thresholding.percentile_threshold import PercentileThreshold
from app.operators.transformation.convex_hull import ConvexHull
from app.operators.transformation.distance_transform import DistanceTransform
from app.operators.transformation.laplacian import Laplacian as TransformationLaplacian
from app.operators.transformation.min_enclosing import MinEnclosing
from app.operators.transformation.skeletonization import Skeletonization

OPERATOR_REGISTRY: dict[str, type[BaseOperator]] = {
    # Basic
    "basic_readimage": ReadImage,
    "basic_writeimage": WriteImage,
    # Geometric
    "geometric_reflectimage": ReflectImage,
    "geometric_resizeimage": ResizeImage,
    "geometric_rotateimage": RotateImage,
    "geometric_scaleimage": ScaleImage,
    "geometric_affineimage": AffineImage,
    "geometric_perspectivetransform": PerspectiveTransform,
    "geometric_shear": ShearImage,
    "geometric_cropimage": CropImage,
    # Conversions
    "imageconversions_clahe": ClaheImage,
    "imageconversions_grayimage": GrayImage,
    "imageconversions_channelsplit": ChannelSplit,
    "imageconversions_graytobinary": GrayToBinary,
    "imageconversions_colormaps": ColorMaps,
    "imageconversions_colortobinary": ColorToBinary,
    "imageconversions_histogramequalization": HistogramEqualization,
    "imageconversions_bgrtohsv": BgrToHsv,
    "imageconversions_hsvtobgr": HsvToBgr,
    "imageconversions_bgrtolab": BgrToLab,
    "imageconversions_labtobgr": LabToBgr,
    "imageconversions_bgrtoycrcb": BgrToYcrcb,
    "imageconversions_ycrcbtobgr": YcrcbToBgr,
    "imageconversions_invertimage": InvertImage,
    "imageconversions_brightnessandcontrast": BrightnessAndContrast,
    "imageconversions_gammacorrection": GammaCorrection,
    "imageconversions_bitplaneslicing": BitPlaneSlicing,
    "imageconversions_whitebalance": WhiteBalance,
    # Drawing
    "drawingoperations_drawline": DrawLine,
    "drawingoperations_drawcircle": DrawCircle,
    "drawingoperations_drawellipse": DrawEllipse,
    "drawingoperations_drawrectangle": DrawRectangle,
    "drawingoperations_drawarrowline": DrawArrowLine,
    "drawingoperations_drawtext": DrawText,
    "drawingoperations_gridoverlay": GridOverlay,
    # Blurring
    "blurring_applyblur": Blur,
    "blurring_applygaussianblur": GaussianBlur,
    "blurring_applymedianblur": MedianBlur,
    "blurring_stackblur": StackBlur,
    # Filtering
    "filtering_boxfilter": BoxFilter,
    "filtering_bilateral": BilateralFilter,
    "filtering_cannyedge": CannyEdge,
    "filtering_houghlines": HoughLines,
    "filtering_houghcircles": HoughCircles,
    "filtering_sharpen": Sharpen,
    "filtering_stylization": Stylization,
    "filtering_unsharpmask": UnsharpMask,
    "filtering_pyramidup": PyramidUp,
    "filtering_pyramiddown": PyramidDown,
    "filtering_erosion": Erosion,
    "filtering_dilation": Dilation,
    "filtering_morphological": Morphological,
    "filtering_nlmdenoising": NlmDenoising,
    "filtering_edgepreserving": EdgePreservingFilter,
    "filtering_emboss": EmbossFilter,
    "filtering_highpass": HighPassFilter,
    "filtering_lsd": LineSegmentDetector,
    # Augmentation
    "augmentation_cutout": Cutout,
    "augmentation_gaussiannoise": GaussianNoise,
    "augmentation_lensdistortion": LensDistortion,
    "augmentation_motionblur": MotionBlur,
    "augmentation_pixelate": Pixelate,
    "augmentation_posterize": PosterizeSolarize,
    "augmentation_saltpeppernoise": SaltPepperNoise,
    "augmentation_sepiafilter": SepiaFilter,
    "augmentation_vignette": VignetteFilter,
    "filtering_gaborfilter": GaborFilter,
    "filtering_contourdetection": ContourDetection,
    # Detection
    "detection_blobdetection": BlobDetection,
    "detection_cornerdetection": CornerDetection,
    "detection_eyedetection": EyeDetection,
    "detection_facedetection": FaceDetection,
    "detection_orb": OrbDetection,
    "detection_qrcodedetection": QRCodeDetection,
    "detection_smiledetection": SmileDetection,
    "detection_templatematch": TemplateMatching,
    # Thresholding
    "thresholding_applythreshold": ApplyThreshold,
    "thresholding_adaptivethreshold": AdaptiveThreshold,
    "thresholding_applyborders": ApplyBorders,
    "thresholding_inrange": InRangeThreshold,
    "thresholding_otsuthreshold": OtsuThreshold,
    "thresholding_percentile": PercentileThreshold,
    # Sobel Derivatives
    "sobelderivatives_soblederivate": SobelDerivative,
    "sobelderivatives_scharrderivate": ScharrDerivative,
    "sobelderivatives_prewittoperator": PrewittOperator,
    "sobelderivatives_robertsoperator": RobertsOperator,
    # Transformation
    "transformation_convexhull": ConvexHull,
    "transformation_distance": DistanceTransform,
    "transformation_laplacian": TransformationLaplacian,
    "transformation_minenclosing": MinEnclosing,
    "transformation_skeletonization": Skeletonization,
    # Segmentation
    "segmentation_connectedcomponents": ConnectedComponents,
    "segmentation_grabcut": GrabCutSegmentation,
    "segmentation_watershed": Watershed,
    "segmentation_kmeans": KMeansSegmentation,
    "segmentation_meanshift": MeanShiftSegmentation,
    # Frequency Domain
    "frequency_dftspectrum": DftSpectrum,
    "frequency_filter": FrequencyFilter,
    "laplacian": FilteringLaplacian,
    "arithmetic_addweighted": ArithmeticAddWeighted,
    "arithmetic_difference": ArithmeticDifference,
    # Restoration
    "restoration_dehaze": Dehaze,
    "restoration_shadowhighlight": ShadowHighlight,
}

# Deliberate legacy alias table for backward compatibility with saved pipelines
LEGACY_OPERATOR_ALIASES: dict[str, str] = {
    f"imageconvertions_{name}": f"imageconversions_{name}"
    for name in [
        "clahe",
        "grayimage",
        "channelsplit",
        "graytobinary",
        "colormaps",
        "colortobinary",
        "histogramequalization",
        "bgrtohsv",
        "hsvtobgr",
        "bgrtolab",
        "labtobgr",
        "bgrtoycrcb",
        "ycrcbtobgr",
        "invertimage",
        "brightnessandcontrast",
    ]
}


def resolve_operator_name(block_type: str) -> str:
    """Resolve legacy operator key typos to their canonical names."""
    return LEGACY_OPERATOR_ALIASES.get(block_type, block_type)


def get_operator(block_type: str) -> type[BaseOperator] | None:
    return OPERATOR_REGISTRY.get(resolve_operator_name(block_type))
