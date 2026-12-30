import type { WorkspaceJson } from "../types/blocklyWorkspace";

/** One block of an example, with the field values it starts with. */
export interface ExampleStep {
  type: string;
  fields?: Record<string, string | number>;
}

/** A ready-made pipeline: Read Image, its steps, then Write Image. */
export interface ExamplePipeline {
  id: string;
  title: string;
  /** What the pipeline does and what it teaches, in one or two sentences. */
  description: string;
  steps: ExampleStep[];
}

export const EXAMPLE_PIPELINES: ExamplePipeline[] = [
  {
    id: "scan-document",
    title: "Scan a document",
    description:
      "Turns a photo of a page into clean black-and-white text. The blur removes paper texture, and adaptive threshold handles uneven lighting better than one global threshold.",
    steps: [
      { type: "imageconversions_grayimage" },
      { type: "blurring_applygaussianblur", fields: { widthSize: 5, heightSize: 5 } },
      {
        type: "thresholding_adaptivethreshold",
        fields: { adaptiveMethod: "GAUSSIAN", blockSize: 21, cValue: 10, maxValue: 255 },
      },
    ],
  },
  {
    id: "cartoon",
    title: "Cartoon effect",
    description:
      "Smooths colours while keeping edges sharp, then reduces the number of colour levels so the photo looks painted.",
    steps: [
      { type: "filtering_bilateral", fields: { filterSize: 9, sigmaColor: 75, sigmaSpace: 75 } },
      { type: "augmentation_posterize", fields: { mode: "POSTERIZE", bits: 3, threshold: 128 } },
    ],
  },
  {
    id: "line-drawing",
    title: "Line drawing",
    description:
      "Finds the edges of a photo and draws them as dark lines on white, like a sketch. Median blur first stops noise from becoming edges.",
    steps: [
      { type: "imageconversions_grayimage" },
      { type: "blurring_applymedianblur", fields: { kernelSize: 5 } },
      {
        type: "filtering_cannyedge",
        fields: { threshold1: 50, threshold2: 150, apertureSize: "3" },
      },
      { type: "imageconversions_invertimage" },
    ],
  },
  {
    id: "find-faces",
    title: "Find faces",
    description:
      "Draws a box around each face with a Haar cascade detector. Raise Min neighbors if it finds faces that are not there.",
    steps: [
      {
        type: "detection_facedetection",
        fields: { scaleFactor: 1.1, minNeighbors: 5, minWidth: 30, minHeight: 30, thickness: 2 },
      },
    ],
  },
  {
    id: "brighten-dark-photo",
    title: "Brighten a dark photo",
    description:
      "Lifts the shadows with a gamma curve, then boosts local contrast with CLAHE so details in dark areas show up.",
    steps: [
      { type: "imageconversions_gammacorrection", fields: { gamma: 1.8 } },
      {
        type: "imageconversions_clahe",
        fields: { clipLimit: 2, tileGridSizeX: 8, tileGridSizeY: 8 },
      },
    ],
  },
  {
    id: "vintage-photo",
    title: "Vintage photo",
    description: "Gives a photo warm brown tones and darker corners, like an old print.",
    steps: [
      { type: "augmentation_sepiafilter", fields: { intensity: 0.8 } },
      { type: "augmentation_vignette", fields: { radius: 0.9, intensity: 0.6 } },
    ],
  },
  {
    id: "remove-noise",
    title: "Remove salt-and-pepper noise",
    description:
      "Adds black and white speckles, then removes them with a median blur. Disable the noise block to see the blur alone.",
    steps: [
      { type: "augmentation_saltpeppernoise", fields: { density: 0.05 } },
      { type: "blurring_applymedianblur", fields: { kernelSize: 3 } },
    ],
  },
  {
    id: "frequency-blur",
    title: "Blur in the frequency domain",
    description:
      "Keeps only the low frequencies of the image's Fourier transform, which blurs it. Switch the filter to High pass to keep the edges instead.",
    steps: [
      {
        type: "frequency_filter",
        fields: { filter_type: "LOW_PASS", shape: "GAUSSIAN", cutoff: 30, order: 2 },
      },
    ],
  },
];

const EXAMPLE_POSITION = 40;

/** The example as Blockly workspace JSON: one stack from Read Image to Write Image. */
export function exampleWorkspace(example: ExamplePipeline): WorkspaceJson {
  const types: ExampleStep[] = [
    { type: "basic_readimage" },
    ...example.steps,
    { type: "basic_writeimage" },
  ];
  // Build the stack from the bottom up, so each block holds the one below it as "next"
  let below: Record<string, unknown> | undefined;
  for (let i = types.length - 1; i >= 0; i--) {
    const step = types.at(i)!;
    below = {
      type: step.type,
      id: `${example.id}-${i}`,
      ...(step.fields ? { fields: step.fields } : {}),
      ...(below ? { next: { block: below } } : {}),
    };
  }
  return {
    blocks: {
      languageVersion: 0,
      blocks: [{ ...below, x: EXAMPLE_POSITION, y: EXAMPLE_POSITION }],
    },
  } as WorkspaceJson;
}
