export const geometricBlocks = [
  {
    type: "geometric_reflectimage",
    message0: "Reflect image in %1 direction",
    args0: [
      {
        type: "field_dropdown",
        name: "type",
        options: [
          ["X", "X"],
          ["Y", "Y"],
          ["Both", "Both"],
        ],
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "geometric_style",
    tooltip:
      "Reflects the current image in the specified direction - Flips the image across the chosen axis. 'X' reflects the image vertically, 'Y' reflects it horizontally, and 'Both' reflects it across both axes. This transformation is useful for creating mirror images or correcting orientation.",
  },
  {
    type: "geometric_rotateimage",
    message0: "Rotate image with angle of %1 and rescale by %2",
    args0: [
      { type: "field_angle", name: "angle", value: 90 },
      { type: "field_number", name: "scale", value: 1, min: 0.01 },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "geometric_style",
    tooltip:
      "Rotates the image by the given angle and rescales - Rotates the image by the specified angle in degrees (positive values rotate counter-clockwise) and rescales it by the given factor. This transformation is useful for correcting orientation, creating artistic effects, or preparing images for further analysis.",
  },
  {
    type: "geometric_scaleimage",
    message0: "Scale Image by %1 in X axis and by %2 in Y axis | Interpolation %3",
    args0: [
      { type: "field_number", name: "fx", value: 1, min: 0.01, precision: 0.01 },
      { type: "field_number", name: "fy", value: 1, min: 0.01, precision: 0.01 },
      {
        type: "field_dropdown",
        name: "interpolation",
        options: [
          ["Linear – general use (default)", "LINEAR"],
          ["Area – best for shrinking", "AREA"],
          ["Cubic – high-quality enlarge", "CUBIC"],
          ["Nearest – fastest", "NEAREST"],
          ["Lanczos4 – highest quality", "LANCZOS4"],
        ],
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "geometric_style",
    tooltip:
      "Scales the image by the given factors - Resizes the image by scaling factors along the X and Y axes. A factor greater than 1 enlarges the image, while a factor between 0 and 1 reduces its size. Interpolation controls quality: LINEAR for general use, AREA for shrinking, CUBIC or LANCZOS4 for high-quality enlarging, NEAREST for fastest processing.",
  },
  {
    type: "geometric_resizeimage",
    message0: "Resize Image to width %1 and height %2 | Interpolation %3",
    args0: [
      { type: "field_number", name: "width", value: 640, min: 1 },
      { type: "field_number", name: "height", value: 480, min: 1 },
      {
        type: "field_dropdown",
        name: "interpolation",
        options: [
          ["LINEAR", "LINEAR"],
          ["AREA", "AREA"],
          ["CUBIC", "CUBIC"],
          ["NEAREST", "NEAREST"],
          ["LANCZOS4", "LANCZOS4"],
        ],
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "geometric_style",
    tooltip:
      "Resizes the image to absolute dimensions in pixels. Distinct from Scale which uses a multiplier factor. LINEAR for general use, AREA for shrinking, CUBIC/LANCZOS4 for high-quality enlarging.",
  },
  {
    type: "geometric_cropimage",
    message0: "Crop image to coordinates x1 %1 y1 %2 x2 %3 and y2 %4",
    args0: [
      { type: "field_number", name: "x1", value: 0, min: 0 },
      { type: "field_number", name: "y1", value: 0, min: 0 },
      { type: "field_number", name: "x2", value: 320, min: 0 },
      { type: "field_number", name: "y2", value: 240, min: 0 },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "geometric_style",
    tooltip:
      "Crops the image to the rectangle between two corners - x1/y1 is the top-left corner and x2/y2 the bottom-right corner, in pixels from the top-left of the image. x2 must be greater than x1 and y2 greater than y1; coordinates past the image edge are clamped, and an empty rectangle stops the pipeline with an error.",
  },
  {
    type: "geometric_polarwarp",
    message0:
      "Polar Warp %1 Mode %2 Direction %3 %4 Center X (%) %5 Center Y (%) %6 Max Radius (%) %7",
    args0: [
      { type: "input_dummy" },
      {
        type: "field_dropdown",
        name: "mode",
        options: [
          ["Linear Polar", "LINEAR_POLAR"],
          ["Log Polar", "LOG_POLAR"],
        ],
      },
      {
        type: "field_dropdown",
        name: "direction",
        options: [
          ["Forward (Cartesian → Polar)", "FORWARD"],
          ["Inverse (Polar → Cartesian)", "INVERSE"],
        ],
      },
      { type: "input_dummy" },
      { type: "field_number", name: "center_x_pct", value: 50, min: 0, max: 100, precision: 0.5 },
      { type: "field_number", name: "center_y_pct", value: 50, min: 0, max: 100, precision: 0.5 },
      { type: "field_number", name: "max_radius_pct", value: 50, min: 5, max: 100, precision: 0.5 },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "geometric_style",
    tooltip:
      "Remaps an image between Cartesian (x, y) and polar or log-polar (angle, radius) coordinates around the specified center and max radius.",
  },
  {
    type: "geometric_affineimage",
    message0:
      "Apply affine transformation %1 mapping source points x %2 y %3 , x %4 y %5 , x %6 y %7 %8 onto destination points x %9 y %10 , x %11 y %12 , x %13 y %14",
    args0: [
      { type: "input_dummy" },
      { type: "field_number", name: "src_x1", value: 0 },
      { type: "field_number", name: "src_y1", value: 0 },
      { type: "field_number", name: "src_x2", value: 100 },
      { type: "field_number", name: "src_y2", value: 0 },
      { type: "field_number", name: "src_x3", value: 0 },
      { type: "field_number", name: "src_y3", value: 100 },
      { type: "input_dummy" },
      { type: "field_number", name: "dst_x1", value: 0 },
      { type: "field_number", name: "dst_y1", value: 0 },
      { type: "field_number", name: "dst_x2", value: 100 },
      { type: "field_number", name: "dst_y2", value: 0 },
      { type: "field_number", name: "dst_x3", value: 0 },
      { type: "field_number", name: "dst_y3", value: 100 },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "geometric_style",
    tooltip:
      "Applies an affine transformation defined by three point pairs - Source points are pixel positions in the input image, and destination points are where those same pixels land in the output; the whole image is warped by the matrix that maps one triangle onto the other. Identical source and destination points leave the image unchanged, shifting all three by the same offset translates it, moving a single point shears it, and spreading them apart scales it. Source points must not lie on one line - if they do the image is passed through unchanged. Areas exposed by the warp are filled with black.",
  },
  {
    type: "geometric_perspectivetransform",
    message0:
      "Apply perspective transformation %1 source points: p1 (%2, %3) p2 (%4, %5) p3 (%6, %7) p4 (%8, %9) %10 destination points: p1 (%11, %12) p2 (%13, %14) p3 (%15, %16) p4 (%17, %18) %19 output width %20 height %21",
    args0: [
      { type: "input_dummy" },
      { type: "field_number", name: "src_x1", value: 0 },
      { type: "field_number", name: "src_y1", value: 0 },
      { type: "field_number", name: "src_x2", value: 200 },
      { type: "field_number", name: "src_y2", value: 0 },
      { type: "field_number", name: "src_x3", value: 200 },
      { type: "field_number", name: "src_y3", value: 200 },
      { type: "field_number", name: "src_x4", value: 0 },
      { type: "field_number", name: "src_y4", value: 200 },
      { type: "input_dummy" },
      { type: "field_number", name: "dst_x1", value: 0 },
      { type: "field_number", name: "dst_y1", value: 0 },
      { type: "field_number", name: "dst_x2", value: 200 },
      { type: "field_number", name: "dst_y2", value: 0 },
      { type: "field_number", name: "dst_x3", value: 200 },
      { type: "field_number", name: "dst_y3", value: 200 },
      { type: "field_number", name: "dst_x4", value: 0 },
      { type: "field_number", name: "dst_y4", value: 200 },
      { type: "input_dummy" },
      { type: "field_number", name: "output_width", value: 0, min: 0, max: 10000 },
      { type: "field_number", name: "output_height", value: 0, min: 0, max: 10000 },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "geometric_style",
    tooltip:
      "Applies a 4-point perspective transformation (homography) mapping four source quadrilateral points onto four destination points. Leave output width and height at 0 to maintain original image dimensions.",
  },
  {
    type: "geometric_shear",
    message0: "Shear Transform %1 Horizontal (X) %2 %3 Vertical (Y) %4 %5 Border mode %6",
    args0: [
      { type: "input_dummy" },
      { type: "field_number", name: "shear_x", value: 0.2, min: -1.0, max: 1.0, precision: 0.05 },
      { type: "input_dummy" },
      { type: "field_number", name: "shear_y", value: 0.0, min: -1.0, max: 1.0, precision: 0.05 },
      { type: "input_dummy" },
      {
        type: "field_dropdown",
        name: "border_mode",
        options: [
          ["Constant (Black)", "CONSTANT"],
          ["Replicate", "REPLICATE"],
          ["Reflect 101", "REFLECT_101"],
        ],
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "geometric_style",
    tooltip:
      "Applies a centered horizontal and/or vertical affine shear transformation (-1.0 to 1.0) using cv2.warpAffine while keeping the image center fixed.",
  },
];
