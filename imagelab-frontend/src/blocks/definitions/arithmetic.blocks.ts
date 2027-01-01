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
];
