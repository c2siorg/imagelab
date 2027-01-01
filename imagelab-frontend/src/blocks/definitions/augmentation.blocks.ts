export const augmentationBlocks = [
  {
    type: "augmentation_gaussiannoise",
    message0: "Add Gaussian Noise %1 Mean %2 %3 Sigma %4",
    args0: [
      { type: "input_dummy" },
      { type: "field_number", name: "mean", value: 0, min: -127, max: 127 },
      { type: "input_dummy" },
      { type: "field_number", name: "sigma", value: 25, min: 1, max: 255 },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "augmentation_style",
    tooltip:
      "Adds Gaussian noise to the image - Simulates random sensor noise by adding values sampled from a Gaussian (normal) distribution to each pixel. The mean controls the average noise offset (0 for no bias) and sigma controls the intensity of the noise — higher sigma means more visible noise. Useful for teaching denoising techniques and understanding how noise affects image processing pipelines.",
  },
  {
    type: "augmentation_saltpeppernoise",
    message0: "Add Salt & Pepper Noise %1 Density %2",
    args0: [
      { type: "input_dummy" },
      {
        type: "field_number",
        name: "density",
        value: 0.05,
        min: 0,
        max: 1,
        precision: 0.01,
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "augmentation_style",
    tooltip:
      "Adds salt and pepper noise to the image - Randomly sets a proportion of pixels to either white (salt) or black (pepper), simulating corrupted pixels from transmission errors or faulty sensors. The density parameter (0–1) controls the fraction of affected pixels — for example, 0.05 means 5% of pixels are corrupted. Useful for teaching median blur as a denoising technique.",
  },
  {
    type: "augmentation_sepiafilter",
    message0: "Apply Sepia Filter %1 Intensity %2",
    args0: [
      { type: "input_dummy" },
      {
        type: "field_number",
        name: "intensity",
        value: 1.0,
        min: 0,
        max: 1,
        precision: 0.1,
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "augmentation_style",
    tooltip:
      "Applies a sepia filter to the image - Transforms the image using a sepia color matrix to produce a warm, brownish vintage tone. The intensity parameter (0–1) controls the strength of the effect — 0 leaves the image unchanged and 1 applies the full sepia transformation. Useful for teaching color matrix transforms and blending operations.",
  },
  {
    type: "augmentation_vignette",
    message0: "Apply Vignette Filter %1 Radius %2 %3 Intensity %4",
    args0: [
      { type: "input_dummy" },
      {
        type: "field_number",
        name: "radius",
        value: 0.8,
        min: 0.1,
        max: 2.0,
        precision: 0.05,
      },
      { type: "input_dummy" },
      {
        type: "field_number",
        name: "intensity",
        value: 0.6,
        min: 0,
        max: 1,
        precision: 0.05,
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "augmentation_style",
    tooltip:
      "Applies a radial vignette optical falloff effect to the image - Simulates natural camera lens shading by smoothly decreasing peripheral brightness toward the image edges using separable 2D Gaussian kernels. The radius controls the relative size of the central unshaded region (0.1 to 2.0), and intensity controls the darkening strength at the periphery (0 for unchanged to 1 for maximum darkening). Useful for photographic styling and simulating optical distortions.",
  },
  {
    type: "augmentation_chromaticaberration",
    message0: "Chromatic Aberration %1 Horizontal shift %2 %3 Vertical shift %4 %5 Border %6",
    args0: [
      { type: "input_dummy" },
      { type: "field_number", name: "shiftX", value: 5, min: -30, max: 30, precision: 1 },
      { type: "input_dummy" },
      { type: "field_number", name: "shiftY", value: 0, min: -30, max: 30, precision: 1 },
      { type: "input_dummy" },
      {
        type: "field_dropdown",
        name: "borderMode",
        options: [
          ["Replicate", "REPLICATE"],
          ["Reflect", "REFLECT"],
          ["Black (Constant)", "CONSTANT"],
        ],
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "augmentation_style",
    tooltip:
      "Simulates optical chromatic aberration by shifting the Red and Blue channels in opposite directions while keeping Green centered.",
  },
  {
    type: "augmentation_motionblur",
    message0: "Apply Motion Blur %1 Kernel size %2 %3 Angle (deg) %4",
    args0: [
      { type: "input_dummy" },
      { type: "field_number", name: "kernel_size", value: 15, min: 3, max: 61 },
      { type: "input_dummy" },
      { type: "field_number", name: "angle", value: 0, min: 0, max: 360 },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "augmentation_style",
    tooltip:
      "Applies directional motion blur to simulate camera movement or subject velocity along a linear path. Kernel size controls blur extent (larger = stronger blur) and angle defines the motion direction in degrees (0 = horizontal, 90 = vertical).",
  },
  {
    type: "augmentation_cutout",
    message0:
      "Cutout %1 Number of holes %2 %3 Hole size %4 %5 Fill mode %6 %7 Fill color %8 %9 Seed %10",
    args0: [
      { type: "input_dummy" },
      {
        type: "field_number",
        name: "num_holes",
        value: 1,
        min: 1,
        max: 20,
        precision: 1,
      },
      { type: "input_dummy" },
      {
        type: "field_number",
        name: "hole_size",
        value: 32,
        min: 4,
        max: 512,
        precision: 1,
      },
      { type: "input_dummy" },
      {
        type: "field_dropdown",
        name: "fill_mode",
        options: [
          ["Constant Color", "CONSTANT"],
          ["Random Noise", "RANDOM_NOISE"],
          ["Channel Mean", "MEAN"],
        ],
      },
      { type: "input_dummy" },
      { type: "field_colour", name: "fill_color", colour: "#000000" },
      { type: "input_dummy" },
      {
        type: "field_number",
        name: "seed",
        value: 0,
        min: 0,
        max: 100000,
        precision: 1,
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "augmentation_style",
    tooltip:
      "Applies Cutout (Random Erasing) data augmentation - Randomly masks out rectangular patches of the image using a constant color, random noise, or channel mean. Prevents convolutional neural networks from overfitting to specific localized visual cues and forces models to consider broader context. The seed parameter enables deterministic reproducible masking.",
  },
  {
    type: "augmentation_lensdistortion",
    message0: "Lens Distortion %1 Radial k1 %2 %3 Radial k2 %4 %5 Zoom %6 %7 Border mode %8",
    args0: [
      { type: "input_dummy" },
      { type: "field_number", name: "k1", value: 0.3, min: -1.0, max: 1.0, precision: 0.05 },
      { type: "input_dummy" },
      { type: "field_number", name: "k2", value: 0.0, min: -1.0, max: 1.0, precision: 0.05 },
      { type: "input_dummy" },
      { type: "field_number", name: "zoom", value: 1.0, min: 0.5, max: 2.0, precision: 0.05 },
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
    style: "augmentation_style",
    tooltip:
      "Applies radial barrel (k1 > 0) or pincushion (k1 < 0) lens distortion using Brown-Conrady coordinate remapping. Use Zoom to crop or expand the field of view and Border Mode to control out-of-frame pixels.",
  },
  {
    type: "augmentation_posterize",
    message0: "Posterize & Solarize %1 Mode %2 %3 Bits %4 %5 Solarize threshold %6",
    args0: [
      { type: "input_dummy" },
      {
        type: "field_dropdown",
        name: "mode",
        options: [
          ["Posterize", "POSTERIZE"],
          ["Solarize", "SOLARIZE"],
          ["Both (Posterize + Solarize)", "BOTH"],
        ],
      },
      { type: "input_dummy" },
      { type: "field_number", name: "bits", value: 4, min: 1, max: 7, precision: 1 },
      { type: "input_dummy" },
      { type: "field_number", name: "threshold", value: 128, min: 0, max: 255, precision: 1 },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "augmentation_style",
    tooltip:
      "Applies bit-depth posterization (1 to 7 bits) and/or thresholded solarization (inverting intensities >= threshold, 0 to 255). Useful for RandAugment/AutoAugment pipelines and stylized quantization.",
  },
  {
    type: "augmentation_pixelate",
    message0: "Pixelate %1 Block size %2",
    args0: [
      { type: "input_dummy" },
      {
        type: "field_number",
        name: "block_size",
        value: 12,
        min: 2,
        max: 64,
        precision: 1,
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "augmentation_style",
    tooltip:
      "Applies a mosaic pixelation effect by downscaling by block_size and upscaling with nearest-neighbor interpolation.",
  },
];
