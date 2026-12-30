export interface OperatorParameter {
  name: string;
  description: string;
  type?: string;
  default?: string;
}

export interface OperatorDoc {
  name: string;
  description: string;
  parameters: OperatorParameter[];
  formula?: string;
  useCases: string[];
}

export const operatorDocs: Record<string, OperatorDoc> = {
  // --- Basic ---
  basic_readimage: {
    name: "Read Image",
    description: "Loads an image from a specified file path into the memory grid.",
    parameters: [
      { name: "Image Path", description: "Absolute or relative path to the image file." },
    ],
    useCases: [
      "Starting point for any image processing pipeline.",
      "Loading a reference image for comparison or background subtraction.",
    ],
  },
  basic_writeimage: {
    name: "Write Image",
    description: "Saves the processed image matrix back to the disk.",
    parameters: [
      { name: "Output Path", description: "Path where the output image should be saved." },
    ],
    useCases: [
      "Finalizing a pipeline to export the processed result.",
      "Saving intermediate processing stages for debugging or inspection.",
    ],
  },

  // --- Geometric ---
  geometric_reflectimage: {
    name: "Reflect Image",
    description: "Flips a 2D array around vertical, horizontal, or both axes.",
    parameters: [
      { name: "Flip Code", description: "0 for X-axis, >0 for Y-axis, <0 for both axes." },
    ],
    useCases: [
      "Data augmentation, correcting upside-down images.",
      "Creating mirror effects for symmetric analysis.",
    ],
  },
  geometric_cropimage: {
    name: "Crop Image",
    description:
      "Extracts a rectangular region of interest (ROI) from the image. You can also select and adjust the bounding box interactively on the preview canvas using the ROI tool in the preview toolbar, then click 'Apply to Block' to automatically populate these coordinate fields.",
    parameters: [
      { name: "X, Y", description: "Top-left coordinates for the crop area." },
      { name: "Width, Height", description: "Dimensions of the cropped bounding box." },
    ],
    useCases: [
      "Isolating specific objects, removing image borders.",
      "Visually drafting and refining bounding boxes with the interactive ROI preview tool.",
    ],
  },
  geometric_rotateimage: {
    name: "Rotate Image",
    description:
      "Rotates the image by a specified angle around a chosen center point using an affine transformation.",
    parameters: [
      { name: "Angle", description: "Rotation angle in degrees." },
      { name: "Scale", description: "Isotropic scale factor applied during rotation." },
    ],
    useCases: ["Correcting skew, data augmentation."],
  },
  geometric_perspectivetransform: {
    name: "Perspective Transformation",
    description:
      "Applies a 4-point perspective warp (homography) mapping planar surfaces onto an arbitrary quadrilateral. Commonly used for document scanning and deskewing, keystone correction, bird's-eye ground projection, and camera rectification.",
    parameters: [
      {
        name: "src_x1, src_y1 to src_x4, src_y4",
        type: "number",
        default: "0 to 200",
        description:
          "Pixel coordinates of the 4 source quadrilateral corners (top-left, top-right, bottom-right, bottom-left) in the input image.",
      },
      {
        name: "dst_x1, dst_y1 to dst_x4, dst_y4",
        type: "number",
        default: "0 to 200",
        description:
          "Pixel coordinates where the four corners should be mapped in the transformed output image.",
      },
      {
        name: "output_width",
        type: "number",
        default: "0",
        description:
          "Width of the output warped canvas in pixels. When set to 0, preserves the input image width.",
      },
      {
        name: "output_height",
        type: "number",
        default: "0",
        description:
          "Height of the output warped canvas in pixels. When set to 0, preserves the input image height.",
      },
    ],
    useCases: [
      "Rectifying angled smartphone photos of documents into flat, top-down scans",
      "Bird's-eye perspective projection for autonomous driving and road lane analysis",
      "Correcting projector or architectural keystone distortion",
    ],
  },
  geometric_affineimage: {
    name: "Affine Transform",
    description:
      "Warps the image with the affine matrix that maps three source points onto three destination points (cv2.getAffineTransform). Covers translation, rotation, scaling and shear.",
    parameters: [
      {
        name: "Source points",
        description:
          "Three (x, y) pixel positions in the input image. They must not lie on a single line.",
      },
      {
        name: "Destination points",
        description:
          "Where each source point lands in the output. Equal to the source points for an identity mapping.",
      },
    ],
    useCases: [
      "Correcting skew, aligning images, generating training data with shear or rotation jitter.",
    ],
  },
  geometric_shear: {
    name: "Shear Transform",
    description:
      "Applies a centered 2D affine shear along the X and/or Y axes using cv2.warpAffine, slanting the image horizontally or vertically while keeping the center stationary.",
    parameters: [
      {
        name: "Horizontal (X)",
        description: "Horizontal shear factor (-1.0 to 1.0). Default: 0.2.",
      },
      {
        name: "Vertical (Y)",
        description: "Vertical shear factor (-1.0 to 1.0). Default: 0.0.",
      },
      {
        name: "Border Mode",
        description:
          "Extrapolation mode for exposed borders (Constant, Replicate, or Reflect 101).",
      },
    ],
    formula: "M = \\begin{bmatrix} 1 & s_x & -s_x c_y \\\\ s_y & 1 & -s_y c_x \\end{bmatrix}",
    useCases: [
      "Correcting italic slant or camera skew in OCR and document pipelines.",
      "Geometric shear augmentation for vision training datasets.",
    ],
  },
  geometric_scaleimage: {
    name: "Scale Image",
    description: "Resizes the image to specified dimensions or scale factors using interpolation.",
    parameters: [
      {
        name: "Scale X, Scale Y",
        description:
          "Scaling factors along the horizontal and vertical axes. Values greater than 1 enlarge the image; values between 0 and 1 shrink it.",
      },
      {
        name: "Interpolation",
        description:
          "Resampling method used when resizing. Default: LINEAR (good general-purpose choice). Use AREA when shrinking, CUBIC or LANCZOS4 for highest quality when enlarging, or NEAREST for maximum speed.",
      },
    ],
    useCases: [
      "Making images uniform for neural networks (AREA for downscaling).",
      "Creating thumbnails from large images (AREA).",
      "Upscaling for display or printing (CUBIC or LANCZOS4).",
    ],
  },

  geometric_resizeimage: {
    name: "Resize Image",
    description:
      "Resizes the image to fixed pixel dimensions. Unlike Scale Image, which uses multiplicative factors, this block takes an explicit target width and height.",
    parameters: [
      {
        name: "Width",
        description:
          "Target width in pixels. Values below 1 fall back to the current image width. Default: 640.",
      },
      {
        name: "Height",
        description:
          "Target height in pixels. Values below 1 fall back to the current image height. Default: 480.",
      },
      {
        name: "Interpolation",
        description:
          "Resampling method. LINEAR is a good default; use AREA when shrinking, CUBIC or LANCZOS4 for high-quality enlargement, and NEAREST for speed.",
      },
    ],
    useCases: [
      "Standardizing differently sized images before comparison or analysis.",
      "Creating thumbnails and fixed-size inputs for a model.",
      "Enlarging a small crop for closer inspection.",
    ],
  },

  // --- Conversions ---
  imageconversions_grayimage: {
    name: "Color to Grayscale",
    description:
      "Converts a multi-channel RGB/BGR image into a single-channel grayscale image. Uses the standard weighted luminosity method.",
    parameters: [],
    formula: "Y = 0.299*R + 0.587*G + 0.114*B",
    useCases: [
      "Removing color noise, decreasing computational load, preparing for edge detection.",
    ],
  },
  imageconversions_channelsplit: {
    name: "Channel Split",
    description: "Splits a multi-channel image into several single-channel image layers.",
    parameters: [],
    useCases: ["Analyzing individual R, G, B channels, applying filters to specific color bands."],
  },
  imageconversions_graytobinary: {
    name: "Gray to Binary",
    description:
      "Applies a threshold to turn a grayscale image into a pure black and white (binary) image.",
    parameters: [
      {
        name: "Threshold Value",
        description: "Pixel values above this threshold become maximal (255), otherwise 0.",
      },
    ],
    formula: "dst(x,y) = maxVal if src(x,y) > thresh else 0",
    useCases: ["Creating masks, separating foreground objects from background."],
  },
  imageconversions_bitplaneslicing: {
    name: "Bit-Plane Slicing",
    description:
      "Shows a single bit of every pixel as a black and white image, revealing how much each bit contributes to the picture.",
    parameters: [
      {
        name: "Bit",
        description:
          "Which bit plane to show (0 to 7). Bit 7 is the most significant and looks like a rough version of the image; bit 0 is the least significant and looks like noise.",
      },
    ],
    formula: "output = ((gray >> bit) & 1) × 255",
    useCases: [
      "Seeing that the high-order bits carry most of the visual information.",
      "Understanding the idea behind bit-depth reduction, compression and simple steganography.",
    ],
  },
  imageconversions_whitebalance: {
    name: "White Balance",
    description:
      "Balances color channels to remove warm or cool color casts using automatic Gray-World / White-Patch estimation or manual Temperature and Tint controls.",
    parameters: [
      {
        name: "Mode",
        description:
          "White balance strategy: Gray World (equalizes channel means), White Patch (scales 99th-percentile highlights to 255), or Manual (uses Temperature and Tint).",
      },
      {
        name: "Temperature",
        description:
          "Manual warm/cool shift (-100 = cooler blue, +100 = warmer amber). Used in Manual mode.",
      },
      {
        name: "Tint",
        description:
          "Manual green/magenta shift (-100 = magenta, +100 = green). Used in Manual mode.",
      },
    ],
    formula:
      "C'_{i} = \\text{clip}\\left(C_i \\cdot \\frac{\\mu_{\\text{gray}}}{\\mu_i},\\; 0,\\; 255\\right)",
    useCases: [
      "Removing tungsten, fluorescent, or underwater color casts from photos.",
      "Normalizing lighting color temperature across multi-camera datasets.",
      "Warming or cooling photographic mood in post-processing pipelines.",
    ],
  },
  imageconversions_colormaps: {
    name: "Color Maps",
    description:
      "Applies a pseudo-color map to a grayscale image to enhance visual perception of intensity.",
    parameters: [
      { name: "Color Map Type", description: "Select the colormap style (e.g., JET, HOT, BONE)." },
    ],
    useCases: ["Visualizing depth maps, temperature distribution, or heatmaps."],
  },
  imageconversions_colortobinary: {
    name: "Color to Binary",
    description:
      "Directly converts a color image to a binary mask using predefined threshold configurations.",
    parameters: [
      { name: "Threshold Type", description: "Algorithm to isolate background from foreground." },
    ],
    useCases: ["Feature extraction where color is irrelevant."],
  },
  imageconversions_gammacorrection: {
    name: "Gamma Correction",
    description:
      "Brightens or darkens the midtones of an image with a gamma curve, while keeping pure black and pure white unchanged.",
    parameters: [
      {
        name: "Gamma",
        description:
          "Strength of the curve (0.1 to 5.0). Above 1 brightens the midtones, below 1 darkens them, 1.0 makes no change.",
      },
    ],
    formula: "output = 255 × (input / 255) ^ (1 / γ)",
    useCases: [
      "Revealing detail in dark, underexposed photos without blowing out the highlights.",
      "Comparing a non-linear adjustment with the linear Brightness and Contrast block.",
    ],
  },

  imageconversions_clahe: {
    name: "CLAHE",
    description:
      "Applies Contrast Limited Adaptive Histogram Equalization to enhance local contrast. Color images are equalized on the lightness channel (L in LAB) to limit hue shifts, and alpha is preserved for BGRA inputs.",
    parameters: [
      {
        name: "Clip Limit",
        description:
          "Contrast clipping threshold. Higher values allow more local contrast enhancement. Range: 0.1 to 40. Default: 2.0.",
      },
      {
        name: "Tile Grid Size X",
        description:
          "Number of horizontal tiles used for local histograms. Range: 1 to 64. Default: 8.",
      },
      {
        name: "Tile Grid Size Y",
        description:
          "Number of vertical tiles used for local histograms. Range: 1 to 64. Default: 8.",
      },
    ],
    useCases: [
      "Revealing detail in low-contrast, unevenly lit photos or medical images.",
      "Preprocessing images for edge detection and segmentation.",
      "Enhancing local texture without amplifying global noise as strongly as plain histogram equalization.",
    ],
  },
  imageconversions_histogramequalization: {
    name: "Histogram Equalization",
    description:
      "Stretches the image's intensity histogram to use the full 0-255 range, improving global contrast. It subtracts the lowest non-empty cumulative bin (CDF_min) first, matching OpenCV's equalizeHist. Grayscale inputs are equalized directly; color images are equalized on the luminance channel in YCrCb to avoid severe hue shifts. Alpha is preserved for BGRA inputs.",
    parameters: [],
    formula: "output = round((CDF(input) - CDF_min) × 255 / (pixel_count - CDF_min))",
    useCases: [
      "Brightening dark images whose detail is compressed into a narrow intensity range.",
      "Preparing low-contrast images for thresholding or feature detection.",
      "Comparing global equalization with the local, tile-based CLAHE block.",
    ],
  },
  imageconversions_invertimage: {
    name: "Invert Image",
    description:
      "Replaces each pixel value with its complement (255 - value) using a bitwise NOT. Both grayscale and color images are supported, and the alpha channel of a BGRA image is preserved.",
    parameters: [],
    formula: "output = 255 - input",
    useCases: [
      "Creating negative-style images for inspection or presentation.",
      "Turning light-on-dark masks or text into the opposite polarity before processing.",
    ],
  },
  imageconversions_bgrtohsv: {
    name: "BGR to HSV",
    description:
      "Converts a BGR image to HSV color space, which separates hue and saturation from brightness. Grayscale inputs are promoted to BGR first, and BGRA inputs lose their alpha channel. Hue is represented in OpenCV's 0-179 range.",
    parameters: [],
    useCases: [
      "Isolating or thresholding colors using hue and saturation.",
      "Adjusting brightness independently through the V channel.",
    ],
  },
  imageconversions_hsvtobgr: {
    name: "HSV to BGR",
    description:
      "Converts an HSV image back to BGR display color. Grayscale inputs are promoted to BGR, and BGRA inputs lose their alpha channel.",
    parameters: [],
    useCases: [
      "Returning to a viewable color image after HSV edits.",
      "Finishing a color-segmentation pipeline before saving or drawing on the result.",
    ],
  },
  imageconversions_bgrtolab: {
    name: "BGR to LAB",
    description:
      "Converts BGR to the LAB color space, which separates lightness (L) from two color-opponent channels (a and b) and approximates human color perception. Grayscale inputs are promoted to BGR first, and BGRA inputs lose their alpha channel.",
    parameters: [],
    useCases: [
      "Adjusting lightness or color without shifting all channels together.",
      "Performing perceptual color comparisons and segmentation.",
    ],
  },
  imageconversions_labtobgr: {
    name: "LAB to BGR",
    description:
      "Converts a LAB image back to BGR display color. Grayscale inputs are promoted to BGR, and BGRA inputs lose their alpha channel.",
    parameters: [],
    useCases: [
      "Returning to a normal color image after processing LAB channels.",
      "Finishing filters that operate on lightness and chroma separately.",
    ],
  },
  imageconversions_bgrtoycrcb: {
    name: "BGR to YCrCb",
    description:
      "Converts BGR to YCrCb, separating luminance (Y) from the red-difference and blue-difference chroma channels. Grayscale inputs are promoted to BGR first, and BGRA inputs lose their alpha channel.",
    parameters: [],
    useCases: [
      "Processing brightness and color independently, for example in histogram equalization.",
      "Color-space analysis and chroma-based segmentation.",
    ],
  },
  imageconversions_ycrcbtobgr: {
    name: "YCrCb to BGR",
    description:
      "Converts a YCrCb image back to BGR display color. Grayscale inputs are promoted to BGR, and BGRA inputs lose their alpha channel.",
    parameters: [],
    useCases: [
      "Returning to a viewable color image after editing luminance or chroma.",
      "Finishing a pipeline that processed YCrCb channels separately.",
    ],
  },
  imageconversions_brightnessandcontrast: {
    name: "Brightness and Contrast",
    description:
      "Adjusts lightness with an additive brightness offset and a multiplicative contrast scale. For BGRA images, only the BGR channels are adjusted and alpha is preserved.",
    parameters: [
      {
        name: "Brightness",
        description: "Additive offset applied to every pixel. Range: -100 to 100. Default: 0.",
      },
      {
        name: "Contrast",
        description:
          "Multiplier around mid-gray. 1.0 leaves contrast unchanged, values below 1 flatten it, and values above 1 increase it. Range: 0.0 to 3.0. Default: 1.0.",
      },
    ],
    formula: "output = clip(contrast × (input - 128) + 128 + brightness, 0, 255)",
    useCases: [
      "Lifting dark photos or reducing harsh contrast in overexposed scenes.",
      "Preparing an image before thresholding by expanding or compressing its intensity range.",
    ],
  },

  // --- Drawing ---
  drawingoperations_drawline: {
    name: "Draw Line",
    description: "Draws a straight line segment connecting two points on the image.",
    parameters: [
      { name: "Start Point", description: "X, Y coordinates for line start." },
      { name: "End Point", description: "X, Y coordinates for line end." },
      { name: "Color", description: "RGB value of the line." },
      { name: "Thickness", description: "Line width in pixels." },
    ],
    useCases: ["Highlighting vectors, drawing bounding box edges."],
  },
  drawingoperations_drawellipse: {
    name: "Draw Ellipse",
    description: "Draws a simple or thick elliptic arc or a solid ellipse section.",
    parameters: [
      { name: "Center", description: "X, Y coordinates of the ellipse center." },
      { name: "Axes", description: "Lengths of the major and minor axes." },
      { name: "Angle", description: "Ellipse rotation angle in degrees." },
    ],
    useCases: ["Highlighting circular or oval objects in an image."],
  },
  drawingoperations_drawarrowline: {
    name: "Draw Arrow Line",
    description: "Draws an arrow segment pointing from the first point to the second point.",
    parameters: [{ name: "Start/End Points", description: "Tail and head of the arrow." }],
    useCases: ["Showing direction of motion, visualizing gradients."],
  },
  drawingoperations_drawtext: {
    name: "Draw Text",
    description: "Renders fixed-size text strings over the image using OpenCV's built-in fonts.",
    parameters: [
      { name: "Text", description: "String to render." },
      { name: "Origin", description: "Bottom-left corner of the text string in the image." },
      { name: "Font Scale", description: "Font size multiplier." },
    ],
    useCases: ["Adding watermarks, labeling objects, overlaying debug data."],
  },
  drawingoperations_drawcircle: {
    name: "Draw Circle",
    description: "Draws a circle with a given center and radius.",
    parameters: [
      { name: "Center", description: "X,Y coordinates." },
      { name: "Radius", description: "Circle radius in pixels." },
      { name: "Thickness", description: "Line thickness. Negative values imply a filled circle." },
    ],
    useCases: ["Highlighting keypoints, drawing masks."],
  },
  drawingoperations_drawrectangle: {
    name: "Draw Rectangle",
    description:
      "Draws a simple, thick, or filled up-right rectangle. You can interactively draft coordinates on the image canvas using the ROI selection tool in the preview toolbar and transfer coordinates directly into the block.",
    parameters: [
      { name: "Top-Left", description: "Starting corner coordinates." },
      { name: "Bottom-Right", description: "Opposite corner coordinates." },
    ],
    useCases: [
      "Creating bounding boxes for detected objects.",
      "Visual annotation and marking target regions using interactive canvas selection.",
    ],
  },
  drawingoperations_gridoverlay: {
    name: "Grid & Crosshair Overlay",
    description:
      "Renders a customizable alignment grid (such as a 3x3 rule-of-thirds composition grid) and optional center crosshair blended over the image.",
    parameters: [
      { name: "Rows", description: "Number of horizontal grid cells (1 to 50). Default: 3." },
      { name: "Columns", description: "Number of vertical grid cells (1 to 50). Default: 3." },
      { name: "Crosshair", description: "Draws a centered alignment crosshair when enabled." },
      {
        name: "Color",
        description: "Hex color of the grid and crosshair lines. Default: #00ff00.",
      },
      { name: "Thickness", description: "Line thickness in pixels (1 to 20). Default: 1." },
      { name: "Opacity", description: "Overlay blending opacity (0.1 to 1.0). Default: 0.7." },
    ],
    useCases: [
      "Photography rule-of-thirds composition guides and horizon alignment.",
      "Calibration reticles and spatial reference grids for microscopy and robotics.",
    ],
  },

  // --- Blurring ---
  blurring_applyblur: {
    name: "Simple Blur",
    description:
      "Smoothes an image using a normalized box filter. Replaces each pixel with the average of its neighbors.",
    parameters: [{ name: "Kernel Size (KSize)", description: "Size of the averaging box." }],
    formula: "K = 1/(width * height) * [1 ... 1] matrix",
    useCases: ["Removing camera noise, softening image features."],
  },
  blurring_applygaussianblur: {
    name: "Gaussian Blur",
    description:
      "Blurs an image using a Gaussian filter. Highly effective at removing Gaussian noise from the image.",
    parameters: [
      { name: "Kernel Size", description: "Dimensions of the kernel. Must be positive and odd." },
      { name: "SigmaX / SigmaY", description: "Gaussian kernel standard deviation in X/Y axes." },
    ],
    formula: "G(x,y) = (1/(2 * π * σ^2)) * e^(-(x^2 + y^2) / (2 * σ^2))",
    useCases: ["Preparing images for edge detection, general noise removal."],
  },
  blurring_applymedianblur: {
    name: "Median Blur",
    description:
      "Replaces each pixel's value with the median of its neighboring pixels. Highly effective against salt-and-pepper noise.",
    parameters: [
      { name: "Kernel Size", description: "Aperture linear size; must be odd and > 1." },
    ],
    useCases: ["Removing salt-and-pepper noise while preserving hard edges."],
  },
  blurring_stackblur: {
    name: "Stack Blur",
    description:
      "Applies a fast O(1)-per-pixel StackBlur approximation of Gaussian smoothing (cv2.stackBlur), providing smooth falloff in constant time even for large kernel sizes.",
    parameters: [
      {
        name: "Kernel Width",
        description: "Horizontal blur kernel width (odd integer, 3 to 51). Default: 5.",
      },
      {
        name: "Kernel Height",
        description: "Vertical blur kernel height (odd integer, 3 to 51). Default: 5.",
      },
    ],
    formula: "O(1)\\text{ per pixel triangular-weighted stack convolution}",
    useCases: [
      "Fast large-radius background bokeh and UI backdrop blurring.",
      "High-throughput smoothing pipelines where Gaussian Blur is too slow.",
    ],
  },

  // --- Filtering ---
  filtering_bilateral: {
    name: "Bilateral Filter",
    description: "A highly effective noise-reducing filter that preserves sharp edges.",
    parameters: [
      {
        name: "Diameter",
        description: "Diameter of each pixel neighborhood. Range: 1 to 31. Default: 5.",
      },
      { name: "Sigma Color", description: "Filter sigma in the color space." },
      { name: "Sigma Space", description: "Filter sigma in the coordinate space." },
    ],
    useCases: ["Smoothing textures while keeping edges crisp (e.g., cartoonizing)."],
  },
  filtering_edgepreserving: {
    name: "Edge-Preserving Filter",
    description:
      "Smooths flat and textured image regions while maintaining sharp edge boundaries using OpenCV domain transform filtering (cv2.edgePreservingFilter). Ideal for tone mapping, photographic stylization, and noise attenuation without edge blurring.",
    parameters: [
      {
        name: "Mode",
        description:
          "Filter algorithm: 'Recursive Filter' executes in O(1) linear time independent of neighborhood radius; 'Normalized Convolution' avoids gradient reversal halos.",
      },
      {
        name: "Spatial Sigma (s)",
        description:
          "Spatial neighborhood smoothing scale in pixels. Higher values smooth over larger spatial structures. Range: 1 to 200. Default: 60.",
      },
      {
        name: "Range Sigma (r)",
        description:
          "Color range sensitivity ratio. Smaller values preserve subtle edge contrasts; larger values merge regions with greater color differences. Range: 0.05 to 1.0. Default: 0.4.",
      },
    ],
    formula:
      "Domain transform edge-preserving filtering with recursive or normalized convolution discretization",
    useCases: [
      "Photographic skin smoothing and portrait enhancement while preserving eyes, hair, and lip edges.",
      "Preprocessing for edge detection and segmentation by eliminating high-frequency surface texture.",
      "Computational photography tone mapping, HDR compression, and painterly non-photorealistic rendering.",
    ],
  },
  filtering_sharpen: {
    name: "Sharpen",
    description:
      "Enhances edges and high-frequency detail in an image using a custom convolution kernel.",
    parameters: [{ name: "Intensity", description: "Strength of the sharpening effect." }],
    formula: "K = [[0, -1, 0], [-1, 5, -1], [0, -1, 0]]",
    useCases: ["Enhancing blurry photos, making text more readable."],
  },
  filtering_unsharpmask: {
    name: "Unsharp Masking",
    description:
      "Selectively sharpens an image by subtracting a Gaussian low-pass blurred version to isolate high-frequency edge details, suppresses minor noise below a threshold, and adds the amplified detail back to the original image.",
    parameters: [
      {
        name: "Kernel Size",
        description:
          "Dimensions of the Gaussian low-pass filter (odd integer from 3 to 31). Controls the spatial width of edge transitions. Default: 5.",
      },
      {
        name: "Sigma",
        description:
          "Standard deviation of the Gaussian low-pass filter (0.1 to 10.0). Controls the blur spread of the unsharp mask. Default: 1.0.",
      },
      {
        name: "Amount",
        description:
          "Edge amplification multiplier (0.1 to 5.0). Higher values produce stronger edge contrast and crisper details. Default: 1.5.",
      },
      {
        name: "Threshold",
        description:
          "Noise gate threshold (0 to 50). Detail differences smaller than this value are ignored, preventing amplification of sensor noise in smooth regions. Default: 0.",
      },
    ],
    formula: "I_sharp = clip(I + amount · (I - Gaussian(I, σ)), 0, 255)",
    useCases: [
      "Photographic print and digital sharpening without amplifying flat-field noise.",
      "Enhancing medical X-ray and CT radiograph diagnostic edge details.",
      "Pre-processing document scans to improve Optical Character Recognition (OCR) accuracy.",
      "Teaching classical edge enhancement and frequency decomposition in computer vision.",
    ],
  },
  filtering_pyramidup: {
    name: "Pyramid Up",
    description:
      "Upsamples an image by injecting even zero rows/cols and applying a Gaussian filter.",
    parameters: [],
    useCases: ["Reconstructing images to double their spatial resolution."],
  },
  filtering_boxfilter: {
    name: "Box Filter",
    description:
      "Blurs an image using a box filter convolution. Similar to normalized blur but can be unnormalized.",
    parameters: [
      { name: "Depth", description: "Output image depth." },
      { name: "Kernel Size", description: "Dimensions of the filter." },
    ],
    useCases: ["Fast integral image calculation, crude smoothing."],
  },
  filtering_pyramiddown: {
    name: "Pyramid Down",
    description: "Blurs an image and downsamples it by rejecting even rows and columns.",
    parameters: [],
    useCases: ["Creating image pyramids for multi-scale feature detection."],
  },
  filtering_erosion: {
    name: "Erosion",
    description:
      "Erodes away the boundaries of foreground object. The pixel in the original image will be considered 1 only if all the pixels under the kernel is 1.",
    parameters: [
      {
        name: "Iterations",
        description: "Number of times erosion is applied. Range: 1 to 100. Default: 1.",
      },
    ],
    useCases: ["Removing small white noises, detaching two connected objects."],
  },
  filtering_dilation: {
    name: "Dilation",
    description:
      "Increases the white region in the image or size of foreground object. Opposite of erosion.",
    parameters: [
      {
        name: "Iterations",
        description: "Number of times dilation is applied. Range: 1 to 100. Default: 1.",
      },
    ],
    useCases: ["Joining broken parts of an object, accentuating features."],
  },
  filtering_morphological: {
    name: "Morphological Ops",
    description:
      "Advanced morphological operations like Opening (erosion followed by dilation) and Closing (dilation followed by erosion).",
    parameters: [
      { name: "Operation Type", description: "Morp API enum (e.g., OPEN, CLOSE, GRADIENT)." },
    ],
    useCases: ["Removing inner object noise, finding outlines."],
  },
  filtering_houghlines: {
    name: "Hough Line Detection",
    description:
      "Detects straight line segments with the probabilistic Hough transform (cv2.HoughLinesP). The image is converted to grayscale and run through Canny edge detection (fixed thresholds 50/150) on a copy; the detected segments are then drawn onto the original colour image. If no segments are found the image is returned unchanged. Grayscale inputs are promoted to BGR so the lines render in colour.",
    parameters: [
      {
        name: "Rho",
        description:
          "Distance resolution of the accumulator in pixels. Range: 0.1 to 10. Default: 1.",
      },
      {
        name: "Theta (deg)",
        description:
          "Angle resolution of the accumulator in degrees, converted to radians internally. Range: 0.1 to 180. Default: 1.",
      },
      {
        name: "Threshold",
        description:
          "Minimum number of accumulator votes a line needs to be returned. Range: 1 to 1000. Default: 50.",
      },
      {
        name: "Min Line Length",
        description:
          "Segments shorter than this many pixels are discarded. Range: 0 to 10000. Default: 50.",
      },
      {
        name: "Max Line Gap",
        description:
          "Maximum gap in pixels between collinear points to link them into one segment. Range: 0 to 10000. Default: 10.",
      },
      {
        name: "Color",
        description: "Colour used to draw the detected segments. Default: green (#00ff00).",
      },
      {
        name: "Thickness",
        description: "Line thickness of the drawn segments in pixels. Range: 1 to 50. Default: 2.",
      },
    ],
    useCases: [
      "Lane detection in road images.",
      "Finding page edges for document scanning and deskewing.",
      "Measuring structural lines in architectural or engineering photos.",
    ],
  },
  filtering_nlmdenoising: {
    name: "Non-Local Means Denoising",
    description:
      "Performs Fast Non-Local Means (NLM) noise reduction. Rather than simply averaging neighboring pixels like Gaussian blur, NLM takes a weighted average of all pixels whose surrounding patch is similar to the target patch. This cleans sensor noise and grain while keeping textures and edges sharp.",
    parameters: [
      {
        name: "h",
        type: "number",
        default: "10.0",
        description:
          "Filter strength regulating luminance noise removal. Higher values eliminate more noise but can slightly soften subtle details.",
      },
      {
        name: "hColor",
        type: "number",
        default: "10.0",
        description:
          "Filter strength regulating color component noise (for multi-channel color images).",
      },
      {
        name: "templateWindowSize",
        type: "number",
        default: "7",
        description:
          "Size in pixels of the template patch used to compare patch similarity. Must be an odd integer (typically 7).",
      },
      {
        name: "searchWindowSize",
        type: "number",
        default: "21",
        description:
          "Size in pixels of the neighborhood window over which similar patches are sought. Must be an odd integer (typically 21).",
      },
    ],
    useCases: [
      "Denoising grainy low-light smartphone photographs without smearing texture",
      "Cleaning sensor noise from digital cameras and medical imaging scans",
      "Restoring noisy digitized film or vintage archival photographs",
    ],
  },
  filtering_stylization: {
    name: "Non-Photorealistic Stylization",
    description:
      "Transforms photographic imagery into artistic renderings (watercolor painting, grayscale or color pencil sketch, and detail enhancement) using recursive domain-transform edge-preserving filters (Gastal & Oliveira, 2011).",
    parameters: [
      {
        name: "Effect Mode",
        description:
          "Artistic rendering algorithm: Watercolor / Painting (cv2.stylization), Pencil Sketch Grayscale (cv2.pencilSketch mono), Pencil Sketch Color (cv2.pencilSketch chromatic), or Detail Enhance (cv2.detailEnhance).",
      },
      {
        name: "Spatial Sigma",
        description:
          "Spatial domain filter standard deviation (1.0 to 200.0). Larger values compute smoothing over broader spatial neighborhoods.",
      },
      {
        name: "Range Sigma",
        description:
          "Range (color intensity) domain standard deviation (0.01 to 1.0). Smaller values preserve sharp intensity edges while larger values blend across edges.",
      },
      {
        name: "Shade Factor",
        description:
          "Shading factor for pencil sketch modes (0.01 to 0.1). Modulates stroke intensity and contrast in sketch rendering.",
      },
    ],
    formula:
      "\\hat{J}_i = \\sum_{k} W(i, k) I_k, \\quad W(i, k) \\propto \\exp\\left(-\\frac{d_{ct}(i, k)}{\\sigma_s}\\right)",
    useCases: [
      "Artistic image transformation and creative non-photorealistic computer graphics rendering.",
      "Photo-to-sketch conversion for forensic sketch matching and contour illustration.",
      "Detail enhancement in aerial, satellite, and microscopic diagnostic imaging without edge blur.",
    ],
  },
  filtering_houghcircles: {
    name: "Hough Circle Detection",
    description:
      "Detects circular objects in an image using the circular Hough transform (cv2.HoughCircles with cv2.HOUGH_GRADIENT). The image is converted to grayscale, smoothed with a median blur to reduce noise, and analyzed for circular edges. Detected circles and centers are drawn onto a copy of the image. Grayscale inputs are promoted to BGR so annotations appear in colour, and BGRA inputs preserve transparency.",
    parameters: [
      {
        name: "dp",
        description:
          "Inverse ratio of accumulator resolution to image resolution. 1 means same resolution, 2 means half resolution. Range: 0.5 to 10. Default: 1.2.",
      },
      {
        name: "Min Distance",
        description:
          "Minimum distance in pixels between the centers of detected circles. Range: 1 to 10000. Default: 20.",
      },
      {
        name: "Canny Threshold (param1)",
        description:
          "Upper threshold passed to the internal Canny edge detector (lower threshold is half this value). Range: 1 to 1000. Default: 100.",
      },
      {
        name: "Accumulator Threshold (param2)",
        description:
          "Accumulator threshold for circle centers at detection stage; smaller values detect more false circles. Range: 1 to 1000. Default: 30.",
      },
      {
        name: "Min Radius",
        description: "Minimum circle radius in pixels to detect. Range: 0 to 10000. Default: 0.",
      },
      {
        name: "Max Radius",
        description:
          "Maximum circle radius in pixels to detect (0 for unbounded). Range: 0 to 10000. Default: 0.",
      },
      {
        name: "Circle Color",
        description: "Colour used to draw the circular outlines. Default: green (#00ff00).",
      },
      {
        name: "Thickness",
        description:
          "Outline thickness of the drawn circles in pixels. Range: 1 to 50. Default: 2.",
      },
      {
        name: "Draw Centers",
        description: "Whether to draw small markers at the detected circle centers. Default: true.",
      },
      {
        name: "Center Color",
        description: "Colour used to draw the center markers. Default: red (#ff0000).",
      },
    ],
    useCases: [
      "Detecting coins, buttons, and circular industrial parts.",
      "Locating pupils and irises in biometric imaging.",
      "Tracking spherical balls or circular targets in robotic applications.",
      "Cell and bubble counting in microscopy and biomedical research.",
    ],
  },
  filtering_lsd: {
    name: "Line Segment Detector (LSD)",
    description:
      "Detects straight line segments with sub-pixel precision using the Line Segment Detector (cv2.createLineSegmentDetector). Operates in linear O(N) time and controls false detections without requiring manual edge threshold tuning.",
    parameters: [
      {
        name: "Refinement",
        description:
          "Refinement algorithm: 'Standard' refines bounds and false detections; 'None' skips refinement; 'Advanced' performs additional alignment verification.",
      },
      {
        name: "Scale",
        description:
          "Gaussian downsampling scale factor for line detection. Range: 0.1 to 2.0. Default: 0.8.",
      },
      {
        name: "Line Color",
        description: "Color of the detected line segment overlays. Default: green (#00ff00).",
      },
      {
        name: "Thickness",
        description: "Line rendering thickness in pixels. Range: 1 to 20. Default: 2.",
      },
    ],
    formula: "A-contrario false detection control (NFA) + Sub-pixel gradient angle alignment",
    useCases: [
      "Building facade, architectural blueprint, and urban wireframe extraction.",
      "Road lane marking, runway line, and linear boundary detection.",
      "Document skew angle and printed table border segment extraction.",
    ],
  },
  filtering_emboss: {
    name: "Emboss Filter",
    description:
      "Applies a directional 3x3 emboss convolution kernel to produce a raised 3D bas-relief effect along intensity gradients, shifting flat areas to a configurable midtone bias.",
    parameters: [
      {
        name: "Direction",
        description:
          "Compass direction of the simulated light source (N, NE, E, SE, S, SW, W, NW). Default: SE.",
      },
      {
        name: "Strength",
        description:
          "Multiplier for directional gradient contrast. Range: 0.1 to 5.0. Default: 1.0.",
      },
      {
        name: "Bias",
        description:
          "Constant offset added to the convolved response so flat regions render at a neutral tone (typically 128). Range: 0 to 255.",
      },
      {
        name: "Grayscale",
        description:
          "Converts color inputs to grayscale before embossing for a classic monochrome stone/metal relief look.",
      },
    ],
    formula:
      "I_{out}(x, y) = \\text{clip}\\big((I * K_{dir, s})(x, y) + \\text{bias},\\; 0,\\; 255\\big)",
    useCases: [
      "Highlighting surface textures, engravings, and directional edges.",
      "Creating stylized bas-relief previews and tactile UI textures.",
      "Accenting subtle intensity transitions in scientific or industrial inspection imagery.",
    ],
  },
  filtering_highpass: {
    name: "High-Pass Filter",
    description:
      "Isolates high-frequency spatial detail by subtracting a Gaussian-blurred low-pass version of the image, either as a neutral-gray High-Pass Layer or added back for Detail Boost.",
    parameters: [
      {
        name: "Mode",
        description:
          "High-Pass Layer outputs (I - G(I)) * strength + bias; Detail Boost outputs I + (I - G(I)) * strength.",
      },
      {
        name: "Kernel Size",
        description:
          "Odd Gaussian blur kernel size (3 to 31). Larger kernels pass broader structural detail. Default: 9.",
      },
      {
        name: "Strength",
        description:
          "Gain multiplier applied to extracted high-frequency detail (0.1 to 4.0). Default: 1.0.",
      },
      {
        name: "Bias",
        description: "Midtone offset added in High-Pass Layer mode (0 to 255). Default: 128.",
      },
    ],
    formula: "I_{hp} = (I - G_k(I)) \\cdot s + \\text{bias}",
    useCases: [
      "Frequency-separation skin/surface retouching and texture isolation.",
      "Crisp local-contrast sharpening without haloing broad lighting gradients.",
      "Removing uneven illumination before OCR or thresholding.",
    ],
  },

  filtering_gaborfilter: {
    name: "Gabor Filter",
    description:
      "Applies a Gabor filter: a Gaussian envelope multiplied by a sinusoidal wave, making it sensitive to texture at a chosen orientation and frequency. The response magnitude is normalized and returned as a BGR visualization. Grayscale inputs are accepted, and BGRA alpha is dropped.",
    parameters: [
      {
        name: "Kernel Size",
        description:
          "Size of the filter window in pixels. Even values are rounded down to an odd size and the value is capped at 31. Default: 21.",
      },
      {
        name: "Sigma",
        description:
          "Width of the Gaussian envelope. Larger values capture broader texture. Default: 5.0.",
      },
      {
        name: "Theta",
        description:
          "Orientation in degrees (0 to 180). 0 responds most strongly to vertical structure (such as vertical stripes or edges), while 90 responds to horizontal structure. Default: 0.",
      },
      {
        name: "Lambda",
        description:
          "Wavelength of the sinusoidal wave. Larger values target coarser texture. Default: 10.0.",
      },
      {
        name: "Gamma",
        description:
          "Aspect ratio of the Gaussian envelope. Values below 1 stretch the filter along its orientation. Default: 0.5.",
      },
    ],
    useCases: [
      "Detecting oriented textures such as wood grain, fabric, and fingerprints.",
      "Finding dominant edge orientations for surface inspection.",
      "Filtering image content by frequency and direction before classification.",
    ],
  },
  filtering_contourdetection: {
    name: "Contour Detection",
    description:
      "Finds contours in a single-channel image and draws them over a copy of the input. Non-zero pixels are treated as foreground, so threshold or edge-detect the image first for predictable results. Grayscale inputs become BGR when rendered, and BGRA alpha is preserved.",
    parameters: [
      {
        name: "Mode",
        description:
          "Contour retrieval mode: External returns only outer contours; Tree also returns nested contours.",
      },
      {
        name: "Method",
        description:
          "Contour approximation: Simple compresses straight segments to save points; None stores every boundary point.",
      },
      {
        name: "Color",
        description: "Hex color used to draw the contours. Default: #00ff00 (green).",
      },
      {
        name: "Thickness",
        description: "Stroke width in pixels. Range: 1 to 50. Default: 2.",
      },
    ],
    useCases: [
      "Measuring and outlining objects in a binary mask.",
      "Visualizing shapes after thresholding, edge detection, or color segmentation.",
      "Extracting object boundaries for shape analysis.",
    ],
  },
  filtering_cannyedge: {
    name: "Canny Edge Detection",
    description:
      "Detects edges with the Canny algorithm: gradient magnitude is thresholded with hysteresis, and the result is returned as a BGR image of white edges on black. Color inputs are converted to grayscale; BGRA alpha is dropped.",
    parameters: [
      {
        name: "Threshold 1",
        description:
          "Lower hysteresis threshold. Any gradient below this is rejected. Default: 100.",
      },
      {
        name: "Threshold 2",
        description:
          "Upper hysteresis threshold. Strong gradients above this start an edge. Default: 200.",
      },
      {
        name: "Aperture Size",
        description:
          "Sobel kernel size used for gradients (3, 5, or 7). Larger apertures respond to stronger gradients, so larger threshold values are usually needed. Default: 3.",
      },
    ],
    useCases: [
      "Extracting object boundaries before contour detection or shape analysis.",
      "Preparing a binary edge map for Hough line or circle detection.",
      "Detecting structural edges for inspection and feature extraction.",
    ],
  },

  // --- Thresholding ---
  thresholding_adaptivethreshold: {
    name: "Adaptive Threshold",
    description:
      "Calculates the threshold for small regions of the image, getting better results for varying lighting conditions.",
    parameters: [
      { name: "Max Value", description: "Value assigned to pixels passing the threshold." },
      { name: "Method", description: "Mean or Gaussian adaptive algorithm." },
      { name: "Block Size", description: "Size of the pixel neighborhood used." },
    ],
    useCases: ["Reading text over shadows, document OCR."],
  },
  thresholding_applythreshold: {
    name: "Apply Threshold",
    description: "Applies a fixed-level threshold to every pixel.",
    parameters: [
      { name: "Threshold Value", description: "Comparison baseline pixel value." },
      { name: "Threshold Type", description: "Truncate, To Zero, Binary, etc." },
    ],
    useCases: ["Creating masks directly from uniform lighting conditions."],
  },
  thresholding_applyborders: {
    name: "Apply Borders",
    description: "Forms a padded image border.",
    parameters: [
      {
        name: "Border Type",
        description:
          "Border extrapolation method: Constant (fixed value), Replicate (edge pixels repeated), Reflect (mirrored), Wrap (tiled).",
      },
    ],
    useCases: ["Padding images before convolution to preserve boundary pixels."],
  },
  border_for_all: {
    name: "Border (All Sides)",
    description: "Applies a uniform border thickness to all four sides of the image.",
    parameters: [
      { name: "Border Width", description: "Thickness of the border in pixels." },
      {
        name: "Border Type",
        description:
          "Border extrapolation method: Constant (fixed value), Replicate (edge pixels repeated), Reflect (mirrored), Wrap (tiled).",
      },
      { name: "Value", description: "Color of the border if constant type." },
    ],
    useCases: [
      "Standardizing input size for ML models.",
      "Creating decorative frames for display.",
      "Padding an image proportionally before applying a large kernel convolution to prevent data loss.",
    ],
  },
  border_each_side: {
    name: "Border (Each Side)",
    description:
      "Applies a configurable border thickness independently to top, bottom, left, and right sides.",
    parameters: [
      { name: "Top", description: "Thickness of the top border." },
      { name: "Bottom", description: "Thickness of the bottom border." },
      { name: "Left", description: "Thickness of the left border." },
      { name: "Right", description: "Thickness of the right border." },
      {
        name: "Border Type",
        description:
          "Border extrapolation method: Constant (fixed value), Replicate (edge pixels repeated), Reflect (mirrored), Wrap (tiled).",
      },
      { name: "Value", description: "Color of the border if constant type." },
    ],
    useCases: [
      "Asymmetric padding to center an off-center subject.",
      "Letterboxing an image to fit a specific aspect ratio without distorting pixels.",
    ],
  },
  thresholding_otsuthreshold: {
    name: "Otsu's Thresholding",
    description:
      "Automatically calculates an optimal threshold value by analyzing the image histogram to minimize intra-class variance.",
    parameters: [],
    useCases: [
      "Bimodal images where foreground and background pixel distributions are well separated.",
    ],
  },
  thresholding_inrange: {
    name: "In-Range Color Mask",
    description:
      "Performs multi-channel range thresholding using cv2.inRange. Evaluates whether pixel channel values fall within user-defined lower and upper boundaries. Pixels inside the boundary range are mapped to 255 (active), while all out-of-range pixels are mapped to 0. Supports extracting a 1-channel binary mask or producing a masked color image directly.",
    parameters: [
      {
        name: "Lower 1, 2, 3",
        description:
          "Lower threshold bounds for channels 1, 2, and 3 (0-255). For grayscale images, only Channel 1 is evaluated. For BGR, corresponds to Blue, Channel 2, and Red; for HSV, corresponds to Hue (0-179), Saturation (0-255), and Value (0-255).",
      },
      {
        name: "Upper 1, 2, 3",
        description:
          "Upper threshold bounds for channels 1, 2, and 3 (0-255). Must be greater than or equal to their respective lower bounds.",
      },
      {
        name: "Output Mode",
        description:
          "Selects output format: 'Binary Mask' (1-channel binary image 0/255 for morphological filtering and contour detection) or 'Masked Image' (multi-channel input image with out-of-range pixels blacked out).",
      },
    ],
    useCases: [
      "Color-based object segmentation and tracking (e.g. isolating specific colored markers, toys, or clothing items in HSV space).",
      "Skin tone segmentation in YCrCb or HSV colorspaces for gesture and feature analysis.",
      "Chroma keying and background isolation prior to contour detection or image blending.",
    ],
  },
  thresholding_percentile: {
    name: "Percentile Threshold",
    description:
      "Computes an adaptive global threshold at the p-th intensity percentile of the grayscale image, guaranteeing a predictable fraction of pixels above or below the cutoff.",
    parameters: [
      {
        name: "Percentile",
        description: "Intensity percentile cutoff (1 to 99). Default: 50 (median).",
      },
      {
        name: "Type",
        description: "Thresholding mode: Binary, Binary Inverted, or To Zero.",
      },
      {
        name: "Max Value",
        description: "Output value assigned to pixels passing Binary / Binary Inverted (1 to 255).",
      },
    ],
    formula: "T = P_p(I_{\\text{gray}})",
    useCases: [
      "Isolating the brightest or darkest top-p% of pixels regardless of global exposure.",
      "Cell and particle segmentation when foreground density is known.",
    ],
  },

  // --- Sobel Derivatives ---
  // NOTE: 'soblederivate' and 'scharrderivate' match the pre-existing block-type naming in categories.ts (intentional misspelling)
  sobelderivatives_soblederivate: {
    name: "Sobel Operator",
    description:
      "Calculates the first, second, third, or mixed image derivatives using an extended Sobel operator.",
    parameters: [
      { name: "DX, DY", description: "Order of the derivative x and y." },
      { name: "KSize", description: "Size of the extended Sobel kernel (must be 1, 3, 5, or 7)." },
    ],
    formula: "G = √(Gx² + Gy²)",
    useCases: [
      "Edge detection, finding intensity gradients.",
      "Feature extraction for object detection pipelines.",
    ],
  },
  sobelderivatives_scharrderivate: {
    name: "Scharr Operator",
    description:
      "Calculates the first spatial image derivative using the Scharr filter instead of Sobel for better rotational symmetry.",
    parameters: [
      {
        name: "DX, DY",
        description: "Order of the derivative in x and y (only one can be 1, the other 0).",
      },
    ],
    formula: "Gx = [[-3,0,3],[-10,0,10],[-3,0,3]], Gy = Gx^T",
    useCases: [
      "Accurate gradient direction computation.",
      "Fine-grained edge detection on medical or scientific images requiring higher rotational symmetry than Sobel.",
    ],
  },
  sobelderivatives_prewittoperator: {
    name: "Prewitt Operator",
    description:
      "Applies the Prewitt operator to detect edges using two 3x3 gradient kernels. Similar to Sobel but uses equal weights, making it a simpler approximation of the image gradient.",
    parameters: [],
    formula: "G = √(Gx² + Gy²), Gx = [[-1,0,1],[-1,0,1],[-1,0,1]], Gy = Gx^T",
    useCases: [
      "Teaching the difference between equally-weighted (Prewitt) and distance-weighted (Sobel) gradient operators.",
      "Fast edge detection where equal directional sensitivity is preferred.",
      "Comparing classical edge detectors side-by-side in an educational pipeline.",
    ],
  },
  sobelderivatives_robertsoperator: {
    name: "Roberts Cross",
    description:
      "Applies the Roberts Cross operator to detect edges using two 2x2 diagonal gradient kernels. It is the smallest and cheapest of the classical edge detectors, but it is also the most directionally biased and the most noise-sensitive, because it only ever compares the two diagonals of a 2x2 window.",
    parameters: [],
    formula: "G = √(Gx² + Gy²), Gx = [[1,0],[0,-1]], Gy = [[0,1],[-1,0]]",
    useCases: [
      "Low-cost edge detection where compute budget matters more than edge completeness.",
      "Finding staircases, roof lines and other diagonal structures — though note these are this operator's weakest case, not its strongest.",
      "Teaching the trade-off between kernel size, noise sensitivity, and directional selectivity across Sobel, Prewitt, and Roberts Cross.",
    ],
  },

  // --- Transformation ---
  transformation_distance: {
    name: "Distance Transform",
    description:
      "Calculates the distance to the closest zero pixel for each pixel of the source image.",
    parameters: [
      { name: "Distance Type", description: "L1, L2 (Euclidean), or C (Chebyshev) metrics." },
      { name: "Mask Size", description: "3x3, 5x5, or precise calculation methods." },
    ],
    useCases: [
      "Watershed segmentation, finding the skeleton of shapes.",
      "Measuring the width of thin structures like veins or road markings.",
    ],
  },
  transformation_laplacian: {
    name: "Laplacian Operator",
    description:
      "Calculates the Laplacian of an image, highlighting regions of rapid intensity change.",
    parameters: [
      {
        name: "Kernel Size",
        description:
          "Aperture size for the Laplacian kernel. Must be a positive odd integer: 1, 3, 5, or 7. Larger values detect broader, smoother edges.",
      },
      {
        name: "Output Depth",
        description:
          "Desired depth of the output image. Use -1 to match the source image depth (note: for 8-bit images, negative responses are clipped — use CV_64F to retain full signed output). Other values correspond to OpenCV depth constants.",
      },
    ],
    formula: "Δf = ∂²f/∂x² + ∂²f/∂y²",
    useCases: ["Blob detection, sharpening edge transitions."],
  },
  transformation_minenclosing: {
    name: "Minimum Enclosing Geometries",
    description:
      "Computes and renders minimal enclosing or fitted bounding geometries (rotated rectangle, circle, and ellipse) for foreground shapes in an image.",
    parameters: [
      {
        name: "Geometry",
        description:
          "Bounding geometry type: Rotated Box (cv2.minAreaRect), Enclosing Circle (cv2.minEnclosingCircle), Fit Ellipse (cv2.fitEllipse), or All Shapes.",
      },
      {
        name: "Min Area",
        description:
          "Minimum contour area threshold. Contours with area smaller than this value are filtered out as noise.",
      },
      {
        name: "Box Color",
        description: "Color used to draw the rotated bounding rectangle.",
      },
      {
        name: "Circle Color",
        description: "Color used to draw the minimum enclosing circle.",
      },
      {
        name: "Ellipse Color",
        description: "Color used to draw the fitted bounding ellipse.",
      },
      {
        name: "Thickness",
        description: "Line thickness for drawing geometric bounds.",
      },
      {
        name: "Show Contours",
        description: "Whether to overlay detected shape contours in gray.",
      },
    ],
    useCases: [
      "Measuring object orientation and minimum bounding box dimensions in industrial sorting.",
      "Estimating particle or cell diameter and sphericity via minimum enclosing circles.",
      "Fitting bounding ellipses to determine aspect ratio and eccentricities of biological specimens.",
    ],
  },
  transformation_skeletonization: {
    name: "Morphological Skeletonization",
    description:
      "Extracts Lantuéjoul's morphological skeleton (medial-axis approximation) of foreground shapes through iterative erosion and morphological opening subtractions. Unlike topological thinning algorithms (such as Zhang-Suen), this morphological formulation may produce disconnected medial-axis fragments or multi-pixel segments depending on the structuring element and shape geometry.",
    parameters: [
      {
        name: "Structuring Element",
        description:
          "Shape of the structuring element used for erosion and opening: Cross (4-neighborhood), Rectangle (8-neighborhood), or Ellipse (approximates an isotropic disk at 5x5 and 7x7; identical to Cross at 3x3).",
      },
      {
        name: "Kernel Size",
        description:
          "Size of the structuring element (3x3, 5x5, or 7x7). Smaller kernels yield finer medial-axis fragments, while larger kernels erode thick structures more rapidly per iteration.",
      },
      {
        name: "Threshold",
        description:
          "Intensity threshold (0 to 255) for binarizing grayscale and color input imagery into foreground and background regions.",
      },
      {
        name: "Invert",
        description:
          "Inverts binary mask polarity before thinning, allowing dark shapes on light backgrounds (e.g. black ink on white paper) to be skeletonized.",
      },
      {
        name: "Max Iterations",
        description:
          "Upper bound on morphological iterations (1 to 500, or 0 to run until the eroded foreground becomes empty up to a 1000-iteration safety cap). Limiting iterations produces partial medial-axis subsets.",
      },
      {
        name: "Output Mode",
        description:
          "Output representation: Binary Mask (single-channel or multi-channel mask where skeleton pixels are white) or Overlay on Source (renders highlighted skeleton curves directly over the original image).",
      },
      {
        name: "Skeleton Color",
        description:
          "Highlight color used when rendering the skeleton in Overlay on Source output mode.",
      },
    ],
    formula:
      "S(A) = \\bigcup_{k=0}^{\\infty} [(A \\ominus k B) \\setminus ((A \\ominus k B) \\circ B)]",
    useCases: [
      "Optical character recognition (OCR) and handwriting analysis by normalizing stroke width to unit thickness.",
      "Fingerprint ridge extraction, minutiae point detection, and biometrics verification.",
      "Biomedical imaging for tracing vascular networks, neuron dendrites, and retinal vessel morphology.",
      "Road network and centerline extraction from aerial and satellite geographic imagery.",
    ],
  },

  // --- Augmentation ---
  augmentation_vignette: {
    name: "Vignette Filter",
    description:
      "Applies a radial optical falloff effect simulating natural camera lens shading by smoothly decreasing peripheral brightness toward image edges using separable 2D Gaussian kernels.",
    parameters: [
      {
        name: "Radius",
        description:
          "Relative radius of the central bright region (0.1 to 2.0). Larger values produce a wider clear center before falloff begins.",
      },
      {
        name: "Intensity",
        description:
          "Darkening strength at the periphery (0.0 for no effect to 1.0 for maximum edge darkening).",
      },
    ],
    useCases: [
      "Simulating camera lens shading and optical falloff in synthetic data augmentation.",
      "Drawing visual focus toward the center of photographs and portraits.",
    ],
  },
  augmentation_cutout: {
    name: "Cutout Augmentation",
    description:
      "Applies Cutout (Random Erasing) data augmentation by masking out random square or rectangular patches of the image. Regularizes deep convolutional networks against localized feature co-adaptation, teaching models to recognize objects even when distinctive parts are occluded.",
    parameters: [
      {
        name: "Number of Holes",
        description: "Number of occlusion patches to randomly cut out across the image (1 to 20).",
      },
      {
        name: "Hole Size",
        description: "Edge dimension in pixels of each square cutout patch (4 to 512).",
      },
      {
        name: "Fill Mode",
        description:
          "Patch filling strategy: Constant Color (fills patch with specified hex color), Random Noise (fills patch with uniform random pixel intensities), or Channel Mean (fills patch with the image's mean channel intensity).",
      },
      {
        name: "Fill Color",
        description:
          "Hex color used when Fill Mode is set to Constant Color (e.g. #000000 for black holes).",
      },
      {
        name: "Seed",
        description:
          "Pseudorandom generator seed for reproducible augmentation placement (0 = non-deterministic).",
      },
    ],
    formula:
      "I_{cutout}(x, y) = \\begin{cases} v_{fill} & \\text{if } (x, y) \\in \\bigcup_{k=1}^N R_k \\\\ I(x, y) & \\text{otherwise} \\end{cases}",
    useCases: [
      "Regularizing image classification, object detection, and segmentation convolutional networks.",
      "Simulating sensor dropouts, dead pixels, and foreground occlusion in computer vision pipelines.",
      "Validating model robustness to partial visual obstruction and feature occlusions.",
    ],
  },
  augmentation_lensdistortion: {
    name: "Lens Distortion",
    description:
      "Simulates radial optical lens distortion (barrel distortion for positive k1, pincushion distortion for negative k1) via Brown-Conrady coordinate remapping.",
    parameters: [
      {
        name: "Radial k1",
        description:
          "Primary radial distortion coefficient (-1.0 to 1.0). Positive values create barrel/fisheye distortion; negative values create pincushion distortion.",
      },
      {
        name: "Radial k2",
        description:
          "Secondary higher-order radial distortion coefficient (-1.0 to 1.0) controlling curvature near image corners.",
      },
      {
        name: "Zoom",
        description:
          "Optical zoom compensation factor (0.5 to 2.0; values > 1.0 crop inward to hide border artifacts).",
      },
      {
        name: "Border Mode",
        description:
          "Pixel extrapolation strategy for coordinates mapped outside the source frame (Constant, Replicate, or Reflect 101).",
      },
    ],
    formula: "r_{src} = r_{dst}\\,\\frac{1 + k_1 r_{dst}^2 + k_2 r_{dst}^4}{\\text{zoom}}",
    useCases: [
      "Training vision models to generalize across wide-angle, action-camera, and fisheye lenses.",
      "Synthesizing realistic optical aberration data augmentation for autonomous driving and robotics.",
      "Simulating pincushion or barrel warping in synthetic benchmark datasets.",
    ],
  },
  augmentation_posterize: {
    name: "Posterize & Solarize",
    description:
      "Reduces per-channel color bit depth (posterization) and/or inverts pixel intensities above a threshold (solarization), matching standard RandAugment / AutoAugment image transformations.",
    parameters: [
      {
        name: "Mode",
        description:
          "Operation mode: Posterize (bit-depth reduction), Solarize (thresholded inversion), or Both.",
      },
      {
        name: "Bits",
        description:
          "Number of high-order bits to retain per channel in Posterize / Both modes (1 to 7). Default: 4.",
      },
      {
        name: "Threshold",
        description:
          "Intensity threshold (0 to 255) above which pixel values are inverted in Solarize / Both modes. Default: 128.",
      },
    ],
    formula:
      "I_{post} = I \\;\\&\\; (\\text{0xFF} \\ll (8 - b)), \\quad I_{sol} = \\begin{cases} 255 - I & I \\ge T \\\\ I & I < T \\end{cases}",
    useCases: [
      "RandAugment and AutoAugment data augmentation pipelines for vision classifiers.",
      "Testing model robustness under quantized color bit depths.",
      "Creating retro posterized or Sabatier-effect solarized visual styles.",
    ],
  },

  augmentation_gaussiannoise: {
    name: "Gaussian Noise",
    description:
      "Adds independent Gaussian noise to each pixel channel, simulating random sensor noise. BGRA alpha is preserved and is not noised. The block's noise generator is unseeded, so repeated runs vary.",
    parameters: [
      {
        name: "Mean",
        description:
          "Average additive offset. 0 adds unbiased noise. Range: -127 to 127. Default: 0.",
      },
      {
        name: "Sigma",
        description:
          "Standard deviation of the noise; higher values produce stronger grain. Range: 1 to 255. Default: 25.",
      },
    ],
    formula: "output = clip(input + N(mean, sigma), 0, 255)",
    useCases: [
      "Teaching and testing denoising filters such as Gaussian and bilateral blur.",
      "Augmenting training data to make models more robust to sensor noise.",
      "Simulating noisy cameras or low-light acquisition.",
    ],
  },
  augmentation_saltpeppernoise: {
    name: "Salt & Pepper Noise",
    description:
      "Randomly replaces a fraction of pixels with white (salt) or black (pepper), split evenly between the two. BGRA alpha is preserved and is not corrupted.",
    parameters: [
      {
        name: "Density",
        description:
          "Fraction of pixels affected, from 0 to 1. For example, 0.05 corrupts about 5% of pixels. Default: 0.05.",
      },
    ],
    useCases: [
      "Demonstrating why a median blur removes impulse noise while an averaging blur spreads it.",
      "Testing robustness of preprocessing pipelines to corrupted pixels.",
      "Simulating transmission errors or defective sensor elements.",
    ],
  },
  augmentation_sepiafilter: {
    name: "Sepia Filter",
    description:
      "Applies a sepia color matrix to produce a warm, brownish tone. Intensity blends between the original image and the full sepia result. Grayscale inputs are promoted to BGR, and BGRA alpha is preserved.",
    parameters: [
      {
        name: "Intensity",
        description:
          "Strength of the sepia effect. 0 leaves the image unchanged and 1 applies the full sepia transformation. Range: 0 to 1. Default: 1.0.",
      },
    ],
    useCases: [
      "Creating a vintage or nostalgic look.",
      "Demonstrating color-matrix transformations and image blending.",
    ],
  },

  // --- Detection ---
  detection_facedetection: {
    name: "Face Detection",
    description:
      "Detects frontal human faces using Haar cascade classifiers. Runs detection on a grayscale, histogram-equalized copy of the input image and draws bounding boxes around detected face regions on a copy of the source image to preserve source colors.",
    parameters: [
      {
        name: "Scale Factor",
        description:
          "Parameter specifying how much the image size is reduced at each image scale. Smaller values (e.g., 1.05 to 1.1) result in a finer multi-scale search, detecting faces more reliably but with slower processing. Typical range: 1.01 to 2.0. Default: 1.1.",
      },
      {
        name: "Min Neighbors",
        description:
          "Number of neighboring candidate rectangles required to retain a detection. Higher values yield fewer false positives, while lower values may detect more faces in challenging lighting or angles. Range: 1 to 20. Default: 5.",
      },
      {
        name: "Min Width / Min Height",
        description:
          "Minimum possible face size in pixels. Faces smaller than this dimension are ignored, filtering out noise and false detections in background textures. Range: 10 to 500. Default: 30.",
      },
      {
        name: "Box Color",
        description:
          "RGB color for the bounding boxes drawn around detected faces. Default: green (#00ff00).",
      },
      {
        name: "Thickness",
        description: "Thickness of the bounding box lines in pixels. Range: 1 to 10. Default: 2.",
      },
    ],
    useCases: [
      "Locating faces in portraits, group photos, and webcam feeds for cropping or avatar creation.",
      "Preprocessing step for downstream facial analysis, emotion recognition, or face recognition tasks.",
      "Privacy redaction pipelines that blur or mask human faces in public photography datasets.",
      "Educational demonstrations of classical Viola-Jones Haar feature-based cascade object detection.",
    ],
  },
  detection_smiledetection: {
    name: "Smile Detection",
    description:
      "Detects smiles in faces using Haar cascade classifiers. First detects faces in the image, then searches for smiles only within the lower 60% of each detected face region to reduce false positives. Draws bounding boxes around detected smiles on the output image.",
    parameters: [
      {
        name: "Scale Factor",
        description:
          "Parameter specifying how much the image size is reduced at each image scale. A value closer to 1.0 means a smaller step and more thorough search (slower but more accurate). Typical range: 1.01 to 2.0. Default: 1.1.",
      },
      {
        name: "Min Neighbors",
        description:
          "Parameter specifying how many neighbors each candidate rectangle should have to retain it. Higher values result in fewer but more confident detections (reduces false positives). Typical range: 1 to 20. Default: 5.",
      },
      {
        name: "Min Width / Min Height",
        description:
          "Minimum possible object size in pixels. Objects smaller than this are ignored. This helps filter out noise and small false detections. Typical range: 10 to 500. Default: 30.",
      },
      {
        name: "Box Color",
        description:
          "RGB color for the bounding boxes drawn around detected smiles. Default: green (#00ff00).",
      },
      {
        name: "Thickness",
        description: "Thickness of the bounding box lines in pixels. Range: 1 to 10. Default: 2.",
      },
      {
        name: "Draw Face Boxes",
        description:
          "When enabled, also draws bounding boxes around the detected faces (not just smiles). Useful for debugging or visualization. Default: false.",
      },
    ],
    useCases: [
      "Building facial expression recognition pipelines for emotion detection.",
      "Creating interactive photo booth applications that detect and highlight smiles.",
      "Analyzing social media images for happiness or engagement metrics.",
      "Educational demonstrations of classical computer vision detection techniques.",
    ],
  },
  detection_eyedetection: {
    name: "Eye Detection",
    description:
      "Detects eyes in an image using Haar cascade classifiers. Runs detection on a grayscale, histogram-equalized copy of the input image and draws bounding boxes around detected eye regions on a copy of the source image to preserve source colors.",
    parameters: [
      {
        name: "Scale Factor",
        description:
          "Parameter specifying how much the image size is reduced at each image scale. Smaller values (e.g., 1.05 to 1.1) result in a finer multi-scale search, detecting eyes more reliably but with slower processing. Typical range: 1.01 to 2.0. Default: 1.1.",
      },
      {
        name: "Min Neighbors",
        description:
          "Number of neighboring candidate rectangles required to confirm a detection. Whole-image eye detection can be noisy on textured or complex backgrounds; increasing this parameter (e.g. 5 to 10) significantly filters out false positives. Range: 1 to 20. Default: 5.",
      },
      {
        name: "Min Width / Min Height",
        description:
          "Minimum expected dimensions of an eye in pixels. Small texture details and background noise can trigger false eye detections; setting appropriate minimum dimensions ensures small false positives are discarded. Range: 10 to 500. Default: 10.",
      },
      {
        name: "Box Color",
        description:
          "RGB color for the bounding boxes drawn around detected eyes. Default: green (#00ff00).",
      },
      {
        name: "Thickness",
        description: "Line thickness of the bounding boxes in pixels. Range: 1 to 10. Default: 2.",
      },
    ],
    useCases: [
      "Locating eye regions for gaze tracking or drowsiness detection pipelines.",
      "Preprocessing facial images prior to red-eye correction or iris recognition.",
      "Facial feature annotation and biometric analysis experiments.",
      "Demonstrating classical Haar feature-based cascade object detection in educational curricula.",
    ],
  },
  detection_cornerdetection: {
    name: "Corner Detection",
    description:
      "Detects salient corner features in an image using the Shi-Tomasi (minimum eigenvalue) or Harris corner detection algorithms. Converts the image to grayscale to find strong feature points (cv2.goodFeaturesToTrack) and marks them on the image with circle indicators.",
    parameters: [
      {
        name: "Method",
        description:
          "Corner scoring metric: 'Shi-Tomasi' computes the minimum eigenvalue min(λ1, λ2), which is robust for tracking; 'Harris' evaluates the corner response R = det(M) - k * trace(M)^2.",
      },
      {
        name: "Max Corners",
        description:
          "Maximum number of corners to return. If more corners are detected, the strongest ones are retained. Range: 1 to 1000. Default: 50.",
      },
      {
        name: "Quality Level",
        description:
          "Minimal accepted quality of image corners, expressed as a fraction of the highest eigenvalue/response in the image. Corners below this threshold are rejected. Range: 0.001 to 1.0. Default: 0.01.",
      },
      {
        name: "Min Distance",
        description:
          "Minimum possible Euclidean distance between returned corners in pixels. Enforces spatial dispersion and prevents clustering. Range: 1 to 500. Default: 10.",
      },
      {
        name: "Marker Color",
        description:
          "RGB color of the circular markers drawn on detected corners. Default: red (#ff0000).",
      },
      {
        name: "Marker Radius",
        description: "Radius of the circular markers in pixels. Range: 1 to 20. Default: 4.",
      },
    ],
    formula: "Shi-Tomasi: R = min(λ1, λ2) | Harris: R = det(M) - k * (trace(M))^2",
    useCases: [
      "Extracting keypoints for motion tracking, optical flow (Lucas-Kanade), and video stabilization.",
      "Detecting structural interest points for image alignment, stitching, and homography estimation.",
      "Feature analysis in calibration targets, checkerboards, and polygonal object inspection.",
      "Teaching fundamental corner and interest point concepts in computer vision courses.",
    ],
  },
  detection_orb: {
    name: "ORB Feature Detection",
    description:
      "Detects scale- and rotation-invariant feature keypoints using ORB (Oriented FAST and Rotated BRIEF). Extracts multi-scale corner interest points across an image pyramid, determines dominant orientation angles using intensity centroids, and visualizes feature markers on the output canvas.",
    parameters: [
      {
        name: "Max Features",
        description:
          "Maximum number of keypoints to retain after ranking by score. Range: 10 to 2000. Default: 500.",
      },
      {
        name: "Scale Factor",
        description:
          "Pyramid decimation ratio between successive levels (> 1.0). A factor of 1.2 means each next level is 1/1.2 of the previous resolution. Range: 1.05 to 2.0. Default: 1.2.",
      },
      {
        name: "Levels",
        description:
          "Number of pyramid levels in the multi-scale pyramid. Range: 1 to 16. Default: 8.",
      },
      {
        name: "Score",
        description:
          "Algorithm used to rank and filter keypoints: 'Harris score' produces higher-quality, repeatable keypoints; 'FAST score' computes slightly faster.",
      },
      {
        name: "Fast Threshold",
        description:
          "Sensitivity threshold for the FAST corner detector applied across pyramid levels. Lower values detect more subtle features; higher values focus on prominent corners. Range: 1 to 100. Default: 20.",
      },
      {
        name: "Draw Rich Keypoints",
        description:
          "When enabled, draws circular markers indicating the scale of each keypoint along with radial lines showing the detected feature orientation vector.",
      },
      {
        name: "Marker Color",
        description:
          "Color of the keypoint markers drawn on the output image. Default: green (#00ff00).",
      },
    ],
    formula: "FAST detector + Intensity Centroid orientation + BRIEF binary descriptor",
    useCases: [
      "Detecting robust, scale- and rotation-invariant feature points for panorama stitching and image registration.",
      "Object recognition, visual odometry, and real-time visual SLAM (Simultaneous Localization and Mapping).",
      "Feature-based image matching and 2D/3D tracking without proprietary/patented algorithms (open-source alternative to SIFT/SURF).",
      "Educational demonstrations of modern local invariant feature extraction and descriptor theory.",
    ],
  },
  detection_qrcodedetection: {
    name: "QR Code Detection",
    description:
      "Detects and decodes 2D QR codes in an image using OpenCV's built-in QRCodeDetector. Automatically localizes multiple QR codes, outlines them with a closed bounding polygon and corner markers, and optionally renders an overlaid label displaying the decoded URL or text payload.",
    parameters: [
      {
        name: "Box Color",
        description:
          "Hex color of the bounding polygon and corner markers. Default: green (#00e676).",
      },
      {
        name: "Thickness",
        description:
          "Border line thickness of the bounding polygon in pixels. Range: 1 to 10. Default: 3.",
      },
      {
        name: "Draw Label",
        description:
          "When enabled, draws a label box above each detected QR code showing the decoded text or URL.",
      },
      {
        name: "Text Color",
        description: "Color of the decoded label text. Default: white (#ffffff).",
      },
    ],
    formula: "cv2.QRCodeDetector.detectAndDecodeMulti(image) -> (points, decoded_text)",
    useCases: [
      "Scanning QR codes in documents, receipts, inventory labels, and packaging.",
      "Extracting URLs, contact vCards, Wi-Fi credentials, or payment payloads from photos.",
      "Localizing fiducial markers for camera calibration, AR tag tracking, and robotics navigation.",
      "Teaching 2D barcode localization and optical recognition in computer vision curricula.",
    ],
  },
  segmentation_connectedcomponents: {
    name: "Connected Components",
    description:
      "Extracts and analyzes distinct connected components in an image using cv2.connectedComponentsWithStats. Note: Evaluates non-zero pixels (gray > 0); for photographic inputs without a zero-valued background, place a Thresholding block (e.g. Otsu Threshold) before this operator. Labels disjoint foreground regions, computes shape statistics (area, bounding box, centroid), filters out components smaller than min_area, and visualizes them via pseudocolor mapping, bounding boxes, or centroid markers.",
    parameters: [
      {
        name: "Connectivity",
        description:
          "Pixel neighborhood connectivity: 8-way includes diagonal neighbors (8-connected); 4-way considers only orthogonal horizontal and vertical neighbors (4-connected). Default: 8-way.",
      },
      {
        name: "Invert Mask",
        description:
          "Inverts the binary mask before labeling so that dark objects on bright backgrounds (e.g. document text, cells) are segmented as foreground components. Default: false.",
      },
      {
        name: "Min Area",
        description:
          "Minimum pixel area threshold. Components smaller than this size are filtered out as speckle noise. Range: 0 to 100000. Default: 50.",
      },
      {
        name: "Output Mode",
        description:
          "Visualization format: 'Color Map' assigns each component a distinct pseudocolor on a black background; 'Bounding Box' draws enclosing rectangles around retained components on the image; 'Centroid' marks component centers of mass with circles. Default: Color Map.",
      },
      {
        name: "Marker Color",
        description:
          "Color for bounding boxes or centroid markers in Bounding Box or Centroid mode. Default: cyan (#00ffff).",
      },
      {
        name: "Thickness",
        description:
          "Line thickness for bounding boxes or marker radius for centroid points. Range: 1 to 20. Default: 2.",
      },
    ],
    formula: "N_8(p) = {q : dist_inf(p, q) = 1} | N_4(p) = {q : dist_1(p, q) = 1}",
    useCases: [
      "Counting and isolating distinct objects or particles after thresholding or binarization.",
      "Filtering out salt-and-pepper speckle noise based on component pixel area.",
      "Extracting bounding boxes and centroids for robotic picking or optical character inspection.",
      "Teaching connected component labeling and morphological region analysis in computer vision courses.",
    ],
  },
  segmentation_grabcut: {
    name: "GrabCut Foreground Extraction",
    description:
      "Separates a centered foreground object from its surrounding background using iterative Gaussian Mixture Model (GMM) graph-cut optimization (cv2.grabCut).",
    parameters: [
      {
        name: "Margin %",
        description:
          "Percentage of image width and height treated as guaranteed outer background around the initial bounding rectangle (5 to 45). Default: 10.",
      },
      {
        name: "Iterations",
        description: "Number of iterative GMM + min-cut refinement passes (1 to 10). Default: 3.",
      },
      {
        name: "Output Mode",
        description:
          "Output format: Extracted Foreground (background zeroed out), Binary Mask (white foreground / black background), or Tinted Overlay (highlights foreground on source).",
      },
      {
        name: "Overlay Color",
        description:
          "Highlight tint color used when Output Mode is set to Tinted Overlay. Default: #00ff00.",
      },
    ],
    formula: "E(\\alpha, k, \\theta, z) = U(\\alpha, k, \\theta, z) + V(\\alpha, z)",
    useCases: [
      "Automated background removal for product photography and portraits.",
      "Isolating centered foreground subjects prior to contour or shape analysis.",
      "Generating foreground segmentation masks for downstream compositing.",
    ],
  },
  segmentation_watershed: {
    name: "Watershed Segmentation",
    description:
      "Separates touching regions with the watershed algorithm. The image is thresholded with Otsu's method, foreground markers are derived from a distance transform, and watershed boundaries are drawn in red. It assumes darker foreground objects on a lighter background, such as cells or text; color and grayscale inputs are returned as BGR, and BGRA alpha is dropped.",
    parameters: [
      {
        name: "Foreground Threshold",
        description:
          "Fraction of the image's maximum distance-transform value above which pixels seed a watershed marker. Lower values create larger markers that can merge touching objects; higher values create smaller markers, which can split touching objects into more regions and leave small objects without a marker. Range: 0.1 to 0.9. Default: 0.5.",
      },
    ],
    useCases: [
      "Splitting touching cells or particles in microscopy images.",
      "Separating adjacent foreground regions before counting or measurement.",
      "Demonstrating marker-controlled segmentation.",
    ],
  },
  segmentation_kmeans: {
    name: "K-Means Segmentation",
    description:
      "Groups pixels into K color clusters and replaces each pixel with its cluster center, producing a posterized image. The seed fixes OpenCV's random cluster initialization, so the same settings and image give repeatable results. Color images are processed in BGR; grayscale inputs are promoted to BGR, and BGRA alpha is dropped.",
    parameters: [
      {
        name: "Number of Clusters",
        description: "K, the number of color groups. Range: 2 to 10. Default: 3.",
      },
      {
        name: "Max Iterations",
        description:
          "Maximum number of k-means refinement iterations. Range: 1 to 500. Default: 100.",
      },
      {
        name: "Epsilon",
        description:
          "Convergence tolerance: stop when cluster centers move less than this value. Range: 0.01 to 10.0. Default: 0.2.",
      },
      {
        name: "Seed",
        description:
          "Seed for deterministic cluster initialization. Range: 0 to 99999. Change it when you want a different starting configuration. Default: 0.",
      },
    ],
    useCases: [
      "Simplifying an image into dominant color regions.",
      "Color quantization and palette reduction.",
      "Segmenting objects by color before further analysis.",
    ],
  },
  segmentation_meanshift: {
    name: "Mean Shift Segmentation",
    description:
      "Groups nearby pixels with similar colors using mean-shift filtering, producing flatter regions while keeping edges. Color images are processed in BGR; grayscale inputs are promoted to BGR and BGRA alpha is dropped. Large images are processed at a reduced size for speed and then resized back.",
    parameters: [
      {
        name: "Spatial Radius",
        description: "Spatial neighborhood radius in pixels. Range: 1 to 200. Default: 21.",
      },
      {
        name: "Color Radius",
        description:
          "Color-distance tolerance. Larger values merge more colors into each region. Range: 1 to 300. Default: 51.",
      },
      {
        name: "Max Level",
        description: "Pyramid depth used for multi-scale processing. Range: 0 to 4. Default: 1.",
      },
    ],
    useCases: [
      "Edge-preserving smoothing and posterization.",
      "Simplifying textured images before segmentation or detection.",
      "Preprocessing for object-counting and region-analysis tasks.",
    ],
  },

  transformation_convexhull: {
    name: "Convex Hull & Defect Analysis",
    description:
      "Computes the minimal enclosing convex hull and detects convexity defects (cavities/indentations) for foreground shapes in an image. Note: Operates on binary, thresholded, or high-contrast edge input (e.g. preceded by a Threshold or Canny Edge block); raw photographic images without zero-background pixels treat the whole frame as one bounding contour. Evaluates external contours using cv2.findContours, constructs the tight convex polygon via cv2.convexHull, and locates maximum depth defect vertices where contours depart from the hull using cv2.convexityDefects.",
    parameters: [
      {
        name: "Mode",
        description:
          "Operation mode: 'Hull and Defects' draws the convex polygon perimeter and highlights defect points; 'Hull Only' draws only the convex bounding boundary.",
      },
      {
        name: "Min Area",
        description:
          "Minimum contour area threshold in pixels. Contours with area smaller than this value are treated as noise and excluded. Range: 0 to 100,000. Default: 50.",
      },
      {
        name: "Min Defect Depth",
        description:
          "Minimum Euclidean distance threshold (in pixels) from the hull edge to the deepest defect point. Smaller values capture subtle surface indentations; larger values isolate major cavities. Range: 0 to 500. Default: 5.",
      },
      {
        name: "Hull Color",
        description: "Color used to draw the convex polygon perimeter. Default: cyan (#00ffff).",
      },
      {
        name: "Defect Color",
        description:
          "Color used to render circles at convexity defect points. Default: red (#ff0000).",
      },
      {
        name: "Thickness",
        description:
          "Line thickness for drawing the convex hull outline. Also scales defect circle indicator radius. Range: 1 to 20. Default: 2.",
      },
      {
        name: "Show Contours",
        description:
          "When enabled, renders the underlying contour boundary beneath the convex hull overlay. Default: false.",
      },
    ],
    formula:
      "Defect Depth d = fix_depth / 256.0, where fix_depth is the fixed-point distance from the farthest contour point to the hull edge",
    useCases: [
      "Hand gesture recognition and finger counting by detecting convexity defects between fingers.",
      "Object shape analysis, convexity classification, and defect detection in manufacturing quality assurance.",
      "Robotic grasp planning by locating natural cavities and outer support perimeters of target parts.",
      "Educational demonstrations of computational geometry algorithms (Sklansky, Graham scan) in image processing.",
    ],
  },
  augmentation_motionblur: {
    name: "Motion Blur",
    description:
      "Simulates apparent motion of the camera or a moving subject by convolving the image with an oriented linear directional kernel. Constructs a line point spread function (PSF) oriented at the specified angle and normalizes it to preserve overall image brightness.",
    parameters: [
      {
        name: "Kernel Size",
        description:
          "Length of the linear motion blur kernel in pixels. Automatically clamped to an odd integer between 3 and 61. Larger values produce stronger, more extended blur trajectories. Default: 15.",
      },
      {
        name: "Angle",
        description:
          "Direction of the motion blur trajectory in degrees (0 to 360). 0 degrees corresponds to horizontal motion, 90 degrees to vertical motion, and 45 degrees to diagonal motion. Default: 0.",
      },
    ],
    formula: "PSF_θ(x, y) = LineKernel_θ(x, y) / ∑ LineKernel_θ",
    useCases: [
      "Data augmentation for robust model training against camera shake and motion artifacts.",
      "Simulating fast-moving vehicles, sports photography, or action cinematography effects.",
      "Testing deconvolution, motion deblurring, and inverse filtering algorithms.",
      "Educational demonstrations of Point Spread Functions (PSF) and directional 2D convolution.",
    ],
  },
  detection_blobdetection: {
    name: "Simple Blob Detection",
    description:
      "Detects blobs (connected regions with homogeneous brightness or geometric properties) using OpenCV's SimpleBlobDetector. Binarizes the grayscale image across multiple threshold levels, groups contours into candidate centroids, and filters candidates based on area, circularity, convexity, and inertia ratio before rendering rich keypoint circles.",
    parameters: [
      {
        name: "Min / Max Threshold",
        description:
          "Intensity threshold interval used to segment candidate blob regions. Range: 0 to 255. Defaults: 10 to 200.",
      },
      {
        name: "Filter by Area",
        description:
          "Enables component size filtering. When active, only blobs with pixel area between min_area and max_area are detected. Default: true.",
      },
      {
        name: "Min / Max Area",
        description:
          "Lower and upper pixel area bounds for candidate blobs. Range: 1 to 100,000. Defaults: 20 to 50,000.",
      },
      {
        name: "Filter by Circularity",
        description:
          "Enables roundness filtering using 4 * pi * Area / (Perimeter^2). A circle has circularity = 1.0. Default: false.",
      },
      {
        name: "Min Circularity",
        description:
          "Minimum circularity required for detected blobs. Range: 0.01 to 1.0. Default: 0.7.",
      },
      {
        name: "Filter by Convexity",
        description: "Enables convexity filtering using Area / ConvexHullArea. Default: false.",
      },
      {
        name: "Min Convexity",
        description:
          "Minimum convexity required for detected blobs. Range: 0.01 to 1.0. Default: 0.8.",
      },
      {
        name: "Filter by Inertia",
        description:
          "Enables elongation filtering using the ratio of minimum to maximum inertia axes. A circle has inertia ratio = 1.0; an elongated ellipse has a small ratio. Default: false.",
      },
      {
        name: "Min Inertia Ratio",
        description:
          "Minimum inertia ratio required for detected blobs. Range: 0.01 to 1.0. Default: 0.1.",
      },
      {
        name: "Marker Color",
        description:
          "Color used to draw rich keypoint circles illustrating blob position, scale, and orientation. Default: cyan (#00ffff).",
      },
    ],
    formula:
      "Circularity = 4π·Area / Perimeter² | Convexity = Area / HullArea | Inertia = I_min / I_max",
    useCases: [
      "Counting and measuring circular cells, colonies, or particles in biological microscopy.",
      "Industrial defect inspection and printed circuit board (PCB) hole verification.",
      "Tracking fiducial dots, markers, or laser spots across video frames.",
      "Detecting round or elongated objects in robotics and automated sorting.",
    ],
  },
  augmentation_pixelate: {
    name: "Pixelate",
    description:
      "Applies a mosaic pixelation effect by downscaling the image by block_size and upscaling with nearest-neighbor interpolation.",
    parameters: [
      { name: "Block Size", description: "Pixel block size in pixels (2 to 64). Default: 12." },
    ],
    useCases: [
      "Privacy anonymization for faces or sensitive regions.",
      "Simulating low-resolution inputs for ML data augmentation.",
    ],
  },
  frequency_dftspectrum: {
    name: "DFT Magnitude Spectrum",
    description:
      "Shows the image's Fourier spectrum: how much of each spatial frequency the image contains. The zero frequency is shifted to the centre, so smooth areas show up near the centre and edges and fine detail towards the borders.",
    parameters: [
      {
        name: "Log scale",
        description:
          "Applies log(1 + magnitude) before stretching to 0-255, so weak frequencies are visible next to the very bright centre. Default: on.",
      },
    ],
    formula: "output = normalize(log(1 + |fftshift(DFT(gray))|))",
    useCases: [
      "Seeing which frequencies make up an image, and how edges and repeating patterns show up as lines and peaks.",
      "Spotting periodic noise (stripes, moiré) as bright isolated dots in the spectrum.",
    ],
  },
  frequency_filter: {
    name: "Frequency Filter",
    description:
      "Filters each channel in the frequency domain: the image is transformed with the DFT, multiplied by a circular mask around the zero frequency and transformed back.",
    parameters: [
      {
        name: "Type",
        description:
          "Low-pass keeps the frequencies inside the cutoff radius (blurs the image); high-pass keeps the ones outside it (keeps edges and fine detail, stretched to 0-255).",
      },
      {
        name: "Shape",
        description:
          "Ideal is a hard circular cutoff and causes ringing near edges; Gaussian falls off smoothly and avoids ringing; Butterworth provides a smooth transition whose steepness is controlled by Order.",
      },
      {
        name: "Cutoff radius",
        description:
          "Radius of the mask in frequency pixels from the centre (1 to 500). Smaller values remove more detail for low-pass. Default: 30.",
      },
      {
        name: "Order",
        description:
          "Filter order (1 to 10) controlling roll-off steepness for the Butterworth shape. Higher values approach an Ideal cutoff. Default: 2.",
      },
    ],
    formula:
      "output = IDFT(DFT(image) × H),  ideal H = 1 if D ≤ D0 else 0,  Gaussian H = e^(−D²/2D0²),  Butterworth H = 1 / (1 + (D/D0)^(2n)),  high-pass H = 1 − low-pass",
    useCases: [
      "Understanding that blurring removes high frequencies and edge detection keeps them.",
      "Comparing the ringing of an ideal filter with a smooth Gaussian filter.",
    ],
  },
  // --- Advanced Control Flow ---
  macro_blend: {
    name: "Parallel Blend",
    description:
      "Runs two nested operator branches on the same input image, then blends their resulting images with a weighted sum. Branch 2 (Op 2) is resized to match Branch 1 (Op 1) when needed, and differing channel counts are promoted to preserve color or alpha information.",
    parameters: [
      {
        name: "Alpha",
        description:
          "Weight applied to Branch 1 (Op 1). The value ranges from 0.0 to 1.0 and defaults to 0.5.",
        type: "number",
        default: "0.5",
      },
      {
        name: "Branch 1 (Op 1)",
        description: "Operator pipeline that produces the first image in the blend.",
      },
      {
        name: "Branch 2 (Op 2)",
        description: "Operator pipeline that produces the second image in the blend.",
      },
    ],
    formula: "output = alpha × Branch 1 (Op 1) + (1 - alpha) × Branch 2 (Op 2)",
    useCases: [
      "Combining a filtered or enhanced image with the original image at adjustable strength.",
      "Producing gradual comparisons or overlays between two alternative processing branches.",
    ],
  },
  macro_if_else: {
    name: "Conditional (If/Else)",
    description:
      "Evaluates a metric of the current image and runs one of two nested operator branches. Mean brightness uses the average grayscale intensity, while width and height use the image dimensions.",
    parameters: [
      {
        name: "Metric",
        description: "Image property to compare: Mean Brightness, Width, or Height.",
      },
      {
        name: "Comparator",
        description: "Comparison operator: greater than (>), less than (<), or equal to (==).",
      },
      {
        name: "Threshold",
        description: "Value against which the selected metric is compared. Default: 128.",
        type: "number",
        default: "128",
      },
      {
        name: "Then (If Branch)",
        description: "Operator pipeline to run when the condition is true.",
      },
      {
        name: "Else (Else Branch)",
        description: "Operator pipeline to run when the condition is false.",
      },
    ],
    useCases: [
      "Routing bright and dark images through different enhancement pipelines.",
      "Applying one processing strategy to wide or tall images and another to the rest.",
    ],
  },
  restoration_dehaze: {
    name: "Dehaze",
    description:
      "Applies fast Dark-Channel Prior dehazing to recover contrast and clarity in hazy photos.",
    parameters: [{ name: "Strength", description: "Dehazing strength from 0.0 to 1.0." }],
    useCases: ["Improving visibility in foggy or atmospheric-haze landscapes."],
  },
  restoration_shadowhighlight: {
    name: "Shadow / Highlight",
    description:
      "Brightens dark shadows and recovers blown-out highlights using adaptive luminance tone mapping.",
    parameters: [
      { name: "Shadows", description: "Shadow lift amount (0 to 100)." },
      { name: "Highlights", description: "Highlight recovery amount (0 to 100)." },
    ],
    useCases: ["Balancing high-contrast backlit photos."],
  },
};
