export const frequencyBlocks = [
  {
    type: "frequency_dftspectrum",
    message0: "DFT Magnitude Spectrum %1 Log scale %2",
    args0: [{ type: "input_dummy" }, { type: "field_checkbox", name: "log_scale", checked: true }],
    previousStatement: null,
    nextStatement: null,
    style: "frequency_style",
    tooltip:
      "Shows the Fourier spectrum of the image - The image is converted to grayscale and transformed with the 2D DFT, with the zero frequency moved to the centre. Smooth areas show up near the centre and edges and fine detail towards the borders. Log scale makes the weaker frequencies visible. The output is a single-channel grayscale image.",
  },
  {
    type: "frequency_filter",
    message0: "Frequency Filter %1 Type %2 Shape %3 Cutoff radius %4 Order %5",
    args0: [
      { type: "input_dummy" },
      {
        type: "field_dropdown",
        name: "filter_type",
        options: [
          ["Low-pass", "LOW_PASS"],
          ["High-pass", "HIGH_PASS"],
        ],
      },
      {
        type: "field_dropdown",
        name: "shape",
        options: [
          ["Gaussian", "GAUSSIAN"],
          ["Ideal", "IDEAL"],
          ["Butterworth", "BUTTERWORTH"],
        ],
      },
      { type: "field_number", name: "cutoff", value: 30, min: 1, max: 500, precision: 1 },
      { type: "field_number", name: "order", value: 2, min: 1, max: 10, precision: 1 },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "frequency_style",
    tooltip:
      "Filters the image in the frequency domain - Each channel is transformed with the 2D DFT, multiplied by a circular mask around the centre and transformed back. Low-pass keeps frequencies inside the cutoff radius (in pixels, 1-500) and blurs the image; high-pass keeps the ones outside it and shows edges. Ideal is a hard circle and causes ringing; Gaussian falls off smoothly; Butterworth transitions smoothly with steepness set by Order (1-10).",
  },
];
