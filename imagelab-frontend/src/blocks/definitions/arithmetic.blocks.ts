/* 20×20 upload-cloud icon (Lucide-style) as an inline SVG data URI */
const UPLOAD_ICON =
  "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='20' height='20' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4'/%3E%3Cpolyline points='17 8 12 3 7 8'/%3E%3Cline x1='12' y1='3' x2='12' y2='15'/%3E%3C/svg%3E";

export const arithmeticBlocks = [
  {
    type: "arithmetic_difference",
    message0: "Difference with image %1 %2",
    args0: [
      {
        type: "field_label",
        name: "second_filename_label",
        text: "No image",
      },
      {
        type: "field_image",
        name: "second_upload_button",
        src: UPLOAD_ICON,
        width: 20,
        height: 20,
        alt: "Upload second image",
      },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "basic_style",
    tooltip:
      "Shows what changed between two images - Click the upload icon to choose a second image. Pixels that are the same in both images become black, and the differences light up. The second image is resized to the size of the first.",
    extensions: ["second_image_upload"],
  },
  {
    type: "detection_templatematch",
    message0: "Find template %1 %2 %3 Threshold %4 %5 Box color %6 %7 Thickness %8",
    args0: [
      { type: "field_label", name: "second_filename_label", text: "No image" },
      {
        type: "field_image",
        name: "second_upload_button",
        src: UPLOAD_ICON,
        width: 20,
        height: 20,
        alt: "Upload template image",
      },
      { type: "input_dummy" },
      { type: "field_number", name: "threshold", value: 0.8, min: 0, max: 1, precision: 0.01 },
      { type: "input_dummy" },
      { type: "field_colour", name: "rgbcolors_input", colour: "#00ff00" },
      { type: "input_dummy" },
      { type: "field_number", name: "thickness", value: 2, min: 1, max: 10 },
    ],
    previousStatement: null,
    nextStatement: null,
    style: "basic_style",
    tooltip:
      "Finds where a small image (the template) appears in the image and draws a box around it - Click the upload icon to choose the template, for example a piece cut out of the photo. Threshold is how alike they must be (1 = identical); if no place is alike enough, the image is left unchanged.",
    extensions: ["second_image_upload"],
  },
];
