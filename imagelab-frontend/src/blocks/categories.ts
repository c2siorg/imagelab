export interface BlockInfo {
  type: string;
  label: string;
}

export interface CategoryInfo {
  name: string;
  icon: string;
  colour: string;
  blocks: BlockInfo[];
}

export const categories: CategoryInfo[] = [
  {
    name: "Basic",
    icon: "Image",
    colour: "#81C784",
    blocks: [
      { type: "basic_readimage", label: "Read Image" },
      { type: "basic_writeimage", label: "Write Image" },
    ],
  },
  {
    name: "Geometric",
    icon: "Move",
    colour: "#64B5F6",
    blocks: [
      { type: "geometric_reflectimage", label: "Reflect Image" },
      { type: "geometric_cropimage", label: "Crop Image" },
      { type: "geometric_rotateimage", label: "Rotate Image" },
      { type: "geometric_affineimage", label: "Affine Transform" },
      { type: "geometric_perspectivetransform", label: "Perspective Transform" },
      { type: "geometric_shear", label: "Shear Transform" },
      { type: "geometric_scaleimage", label: "Scale Image" },
      { type: "geometric_resizeimage", label: "Resize Image (Pixels)" },
    ],
  },
  {
    name: "Conversions",
    icon: "Palette",
    colour: "#FF8A65",
    blocks: [
      { type: "imageconversions_grayimage", label: "Gray Image" },
      { type: "imageconversions_clahe", label: "CLAHE" },
      { type: "imageconversions_channelsplit", label: "Channel Split" },
      { type: "imageconversions_graytobinary", label: "Gray to Binary" },
      { type: "imageconversions_colormaps", label: "Color Maps" },
      { type: "imageconversions_colortobinary", label: "Color to Binary" },
      { type: "imageconversions_histogramequalization", label: "Histogram Equalization" },
      { type: "imageconversions_bgrtohsv", label: "BGR to HSV" },
      { type: "imageconversions_hsvtobgr", label: "HSV to BGR" },
      { type: "imageconversions_bgrtolab", label: "BGR to LAB" },
      { type: "imageconversions_labtobgr", label: "LAB to BGR" },
      { type: "imageconversions_bgrtoycrcb", label: "BGR to YCrCb" },
      { type: "imageconversions_ycrcbtobgr", label: "YCrCb to BGR" },
      { type: "imageconversions_invertimage", label: "Invert Image" },
      { type: "imageconversions_brightnessandcontrast", label: "Brightness and Contrast" },
      { type: "imageconversions_gammacorrection", label: "Gamma Correction" },
      { type: "imageconversions_bitplaneslicing", label: "Bit-Plane Slicing" },
      { type: "imageconversions_whitebalance", label: "White Balance" },
    ],
  },
  {
    name: "Augmentation",
    icon: "Zap",
    colour: "#F48FB1",
    blocks: [
      { type: "augmentation_gaussiannoise", label: "Gaussian Noise" },
      { type: "augmentation_saltpeppernoise", label: "Salt & Pepper Noise" },
      { type: "augmentation_sepiafilter", label: "Sepia Filter" },
      { type: "augmentation_vignette", label: "Vignette Filter" },
      { type: "augmentation_motionblur", label: "Motion Blur" },
      { type: "augmentation_cutout", label: "Cutout" },
      { type: "augmentation_lensdistortion", label: "Lens Distortion" },
      { type: "augmentation_posterize", label: "Posterize & Solarize" },
      { type: "augmentation_pixelate", label: "Pixelate" },
    ],
  },
  {
    name: "Drawing",
    icon: "Pencil",
    colour: "#BA68C8",
    blocks: [
      { type: "drawingoperations_drawline", label: "Draw Line" },
      { type: "drawingoperations_drawellipse", label: "Draw Ellipse" },
      { type: "drawingoperations_drawarrowline", label: "Draw Arrow Line" },
      { type: "drawingoperations_drawtext", label: "Draw Text" },
      { type: "drawingoperations_drawcircle", label: "Draw Circle" },
      { type: "drawingoperations_drawrectangle", label: "Draw Rectangle" },
      { type: "drawingoperations_gridoverlay", label: "Grid Overlay" },
    ],
  },
  {
    name: "Blurring",
    icon: "Droplets",
    colour: "#FFB74D",
    blocks: [
      { type: "blurring_applyblur", label: "Apply Blur" },
      { type: "blurring_applygaussianblur", label: "Gaussian Blur" },
      { type: "blurring_applymedianblur", label: "Median Blur" },
      { type: "blurring_stackblur", label: "Stack Blur" },
    ],
  },
  {
    name: "Filtering",
    icon: "Filter",
    colour: "#F06292",
    blocks: [
      { type: "filtering_bilateral", label: "Bilateral Filter" },
      { type: "filtering_sharpen", label: "Sharpen" },
      { type: "filtering_unsharpmask", label: "Unsharp Masking" },
      { type: "filtering_pyramidup", label: "Pyramid Up" },
      { type: "filtering_boxfilter", label: "Box Filter" },
      { type: "filtering_pyramiddown", label: "Pyramid Down" },
      { type: "filtering_erosion", label: "Erosion" },
      { type: "filtering_dilation", label: "Dilation" },
      { type: "filtering_morphological", label: "Morphological" },
      { type: "filtering_gaborfilter", label: "Gabor Filter" },
      { type: "filtering_contourdetection", label: "Contour Detection" },
      { type: "filtering_cannyedge", label: "Canny Edge Detection" },
      { type: "filtering_houghlines", label: "Hough Line Detection" },
      { type: "filtering_houghcircles", label: "Hough Circle Detection" },
      { type: "filtering_nlmdenoising", label: "NLM Denoising" },
      { type: "filtering_stylization", label: "Stylization" },
      { type: "filtering_edgepreserving", label: "Edge-Preserving Filter" },
      { type: "filtering_emboss", label: "Emboss Filter" },
      { type: "filtering_highpass", label: "High-Pass Filter" },
      { type: "filtering_lsd", label: "Line Segment Detector" },
    ],
  },
  {
    name: "Thresholding",
    icon: "SlidersHorizontal",
    colour: "#A1887F",
    blocks: [
      { type: "thresholding_adaptivethreshold", label: "Adaptive Threshold" },
      { type: "thresholding_applythreshold", label: "Apply Threshold" },
      { type: "thresholding_applyborders", label: "Apply Borders" },
      { type: "border_for_all", label: "Border (All Sides)" },
      { type: "border_each_side", label: "Border (Each Side)" },
      { type: "thresholding_otsuthreshold", label: "Otsu Threshold" },
      { type: "thresholding_inrange", label: "In-Range Mask" },
      { type: "thresholding_percentile", label: "Percentile Threshold" },
    ],
  },
  {
    name: "Segmentation",
    icon: "Layers",
    colour: "#26A69A",
    blocks: [
      { type: "segmentation_watershed", label: "Watershed" },
      { type: "segmentation_kmeans", label: "K-Means" },
      { type: "segmentation_meanshift", label: "Mean Shift" },
      { type: "segmentation_connectedcomponents", label: "Connected Components" },
      { type: "segmentation_grabcut", label: "GrabCut Foreground" },
    ],
  },
  {
    name: "Detection",
    icon: "ScanFace",
    colour: "#9575CD",
    blocks: [
      { type: "detection_facedetection", label: "Face Detection" },
      { type: "detection_eyedetection", label: "Eye Detection" },
      { type: "detection_smiledetection", label: "Smile Detection" },
      { type: "detection_cornerdetection", label: "Corner Detection" },
      { type: "detection_orb", label: "ORB Feature Detection" },
      { type: "detection_qrcodedetection", label: "QR Code Detection" },
      { type: "detection_blobdetection", label: "Simple Blob Detection" },
    ],
  },
  {
    name: "Sobel Derivatives",
    icon: "Scan",
    colour: "#E57373",
    blocks: [
      { type: "sobelderivatives_soblederivate", label: "Sobel Derivative" },
      { type: "sobelderivatives_scharrderivate", label: "Scharr Derivative" },
      { type: "sobelderivatives_prewittoperator", label: "Prewitt Operator" },
      { type: "sobelderivatives_robertsoperator", label: "Roberts Cross" },
    ],
  },
  {
    name: "Transformation",
    icon: "Shuffle",
    colour: "#4DB6AC",
    blocks: [
      { type: "transformation_convexhull", label: "Convex Hull" },
      { type: "transformation_distance", label: "Distance Transform" },
      { type: "transformation_laplacian", label: "Laplacian" },
      { type: "transformation_minenclosing", label: "Minimum Enclosing Geometries" },
      { type: "transformation_skeletonization", label: "Skeletonization" },
    ],
  },
  {
    name: "Frequency Domain",
    icon: "AudioWaveform",
    colour: "#7986CB",
    blocks: [
      { type: "frequency_dftspectrum", label: "DFT Magnitude Spectrum" },
      { type: "frequency_filter", label: "Frequency Filter" },
    ],
  },
  {
    name: "Advanced control flow macros",
    icon: "Workflow",
    colour: "#7058a3",
    blocks: [
      { type: "macro_blend", label: "Parallel Blend" },
      { type: "macro_if_else", label: "Conditional (If/Else)" },
    ],
  },
  {
    name: "Restoration",
    icon: "Sparkles",
    colour: "#0ea5e9",
    blocks: [
      { type: "restoration_dehaze", label: "Dehaze" },
      { type: "restoration_shadowhighlight", label: "Shadow / Highlight" },
    ],
  },
  {
    name: "Two Images",
    icon: "Images",
    colour: "#81C784",
    blocks: [
      { type: "arithmetic_difference", label: "Difference with Second Image" },
      { type: "detection_templatematch", label: "Template Matching" },
    ],
  },
];
