export const thresholdingBlocks = [
  {
    type: "thresholding_applythreshold",
    message0: "Apply simple threshold with max value %1 and threshold value %2",
    args0: [
      { type: "field_number", name: "maxValue", value: 255, min: 0, max: 255 },
      { type: "field_number", name: "thresholdValue", value: 127, min: 0, max: 255 },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "thresholding_style",
    tooltip: "Applies simple binary thresholding",
  },
  {
    type: "thresholding_adaptivethreshold",
    message0: "Apply adaptive threshold method %1 block size %2 C %3 max value %4",
    args0: [
      {
        type: "field_dropdown",
        name: "adaptiveMethod",
        options: [
          ["GAUSSIAN", "GAUSSIAN"],
          ["MEAN", "MEAN"],
        ],
      },
      { type: "field_number", name: "blockSize", value: 3, min: 3, precision: 1 },
      { type: "field_number", name: "cValue", value: 2 },
      { type: "field_number", name: "maxValue", value: 255, min: 0, max: 255 },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "thresholding_style",
    tooltip:
      "Applies adaptive Gaussian or Mean thresholding - This method calculates the threshold for a pixel based on a small region around it, allowing for varying lighting conditions across the image. The 'maxValue' parameter sets the value to assign to pixels that exceed the threshold. This is particularly useful for images with uneven illumination.",
  },
  {
    type: "thresholding_otsuthreshold",
    message0: "Apply Otsu threshold with max value %1",
    args0: [{ type: "field_number", name: "maxValue", value: 255, min: 0, max: 255 }],
    previousStatement: null,
    nextStatement: null,
    style: "thresholding_style",
    tooltip: "Automatically calculates optimal threshold using Otsu's method",
  },
  {
    type: "thresholding_inrange",
    message0: "In-Range mask Lower: [%1, %2, %3] Upper: [%4, %5, %6] Output: %7",
    args0: [
      { type: "field_number", name: "lower1", value: 0, min: 0, max: 255 },
      { type: "field_number", name: "lower2", value: 0, min: 0, max: 255 },
      { type: "field_number", name: "lower3", value: 0, min: 0, max: 255 },
      { type: "field_number", name: "upper1", value: 255, min: 0, max: 255 },
      { type: "field_number", name: "upper2", value: 255, min: 0, max: 255 },
      { type: "field_number", name: "upper3", value: 255, min: 0, max: 255 },
      {
        type: "field_dropdown",
        name: "outputMode",
        options: [
          ["Binary Mask", "mask"],
          ["Masked Image", "masked_image"],
        ],
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "thresholding_style",
    tooltip:
      "Performs multi-channel range thresholding using cv2.inRange. Pixels falling between lower and upper channel boundaries become 255 (active), while other pixels become 0. In 'Binary Mask' mode, outputs a 1-channel binary mask. In 'Masked Image' mode, applies the mask to the input image, preserving matching color regions and blacking out non-matching background.",
  },
  {
    type: "thresholding_applyborders",
    message0: "Apply borders %1",
    args0: [
      {
        type: "input_value",
        name: "border",
        check: ["border_for_all", "border_each_side"],
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "thresholding_style",
    tooltip:
      "Add a border around the image. Connect a border specification block. Choose border type: Constant (solid black), Reflect (mirror), Replicate (edge pixels repeated), or Wrap (tiled).",
  },
  {
    type: "border_for_all",
    message0: "with thickness %1, border type %2",
    args0: [
      { type: "field_number", name: "border_all_sides", value: 2, min: 0 },
      {
        type: "field_dropdown",
        name: "border_type",
        options: [
          ["Constant", "CONSTANT"],
          ["Reflect", "REFLECT"],
          ["Replicate", "REPLICATE"],
          ["Wrap", "WRAP"],
        ],
      },
    ],
    output: "border_for_all",
    style: "thresholding_style",
    tooltip:
      "Same border thickness on all sides - Sets a uniform border thickness for all sides of the image. Choose border type: Constant (solid black), Reflect (mirror edges without edge duplication), Replicate (repeat edge pixels), or Wrap (tile the image).",
  },
  {
    type: "border_each_side",
    lastDummyAlign: "CENTRE",
    message0: "with thickness %1 %2 %3 %4 %5 %6 %7, border type %8",
    args0: [
      { type: "input_dummy", align: "CENTRE" },
      { type: "field_number", name: "borderTop", value: 2, min: 0 },
      { type: "input_dummy", align: "CENTRE" },
      { type: "field_number", name: "borderLeft", value: 2, min: 0 },
      { type: "field_number", name: "borderRight", value: 2, min: 0 },
      { type: "input_dummy", align: "CENTRE" },
      { type: "field_number", name: "borderBottom", value: 2, min: 0 },
      {
        type: "field_dropdown",
        name: "border_type",
        options: [
          ["Constant", "CONSTANT"],
          ["Reflect", "REFLECT"],
          ["Replicate", "REPLICATE"],
          ["Wrap", "WRAP"],
        ],
      },
    ],
    inputsInline: false,
    output: "border_each_side",
    style: "thresholding_style",
    tooltip:
      "Set border thickness for each side individually - Allows you to specify different border thicknesses for the top, left, right, and bottom sides. Choose border type: Constant (solid black), Reflect (mirror edges without edge duplication), Replicate (repeat edge pixels), or Wrap (tile the image).",
  },
  {
    type: "thresholding_percentile",
    message0: "Percentile Threshold %1 Percentile %2 %3 Type %4 %5 Max value %6",
    args0: [
      { type: "input_dummy" },
      { type: "field_number", name: "percentile", value: 50, min: 1, max: 99, precision: 1 },
      { type: "input_dummy" },
      {
        type: "field_dropdown",
        name: "threshold_type",
        options: [
          ["Binary", "BINARY"],
          ["Binary Inverted", "BINARY_INV"],
          ["To Zero", "TOZERO"],
        ],
      },
      { type: "input_dummy" },
      { type: "field_number", name: "max_value", value: 255, min: 1, max: 255, precision: 1 },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "thresholding_style",
    tooltip:
      "Dynamically computes the threshold at the p-th intensity percentile (1 to 99%) of the image, useful when foreground area fraction is approximately known.",
  },
];
