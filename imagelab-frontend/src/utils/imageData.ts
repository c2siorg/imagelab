import { executePipeline } from "../api/pipeline";
import { getCurrentImageSeq, startImageRead } from "./pipelineCancellation";

export class BlobReadError extends Error {
  constructor(message: string, options?: { cause?: unknown }) {
    super(message, options);
    this.name = "BlobReadError";
  }
}

export function blobToDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();

    reader.onload = () => {
      if (typeof reader.result === "string") {
        resolve(reader.result);
        return;
      }

      reject(new BlobReadError("Blob read returned a non-string result."));
    };

    reader.onerror = () => {
      reject(new BlobReadError("Blob read failed.", { cause: reader.error }));
    };

    reader.readAsDataURL(blob);
  });
}

/** Reads a blob as bare base64 (the data URL without its `data:...;base64,` prefix). */
export async function blobToBase64(blob: Blob): Promise<string> {
  const [, base64 = ""] = (await blobToDataUrl(blob)).split(",", 2);
  return base64;
}

const SUPPORTED_IMAGE_FORMATS = new Set(["png", "jpg", "jpeg", "webp", "bmp", "tiff", "tif"]);

export function getImageFormatFromMimeType(type: string | undefined): string {
  if (!type) return "png";

  const [, subtype = ""] = type.split("/");
  const format = subtype.toLowerCase();

  // Reject compound subtypes (e.g. "svg+xml") and unsupported formats like "gif"
  if (!format || !SUPPORTED_IMAGE_FORMATS.has(format)) return "png";

  return format;
}

// Chrome and Firefox cannot show these formats in an <img>.
const NON_DISPLAYABLE_FORMATS = new Set(["tiff", "tif"]);

async function convertToPng(image: string): Promise<string | null> {
  try {
    const response = await executePipeline({ image, image_format: "png", pipeline: [] });
    return (response.success && response.image) || null;
  } catch {
    return null;
  }
}

/**
 * Reads an uploaded image as bare base64 with its format. A TIFF is converted to
 * PNG by the backend so every preview can show it; the pipeline decodes the same
 * pixels from the PNG. If the conversion fails, the TIFF is kept as it is.
 *
 * `image` is empty when another image was set, cleared or picked in the meantime.
 */
export async function readImageBlob(blob: Blob): Promise<{ image: string; format: string }> {
  const seq = startImageRead();
  const format = getImageFormatFromMimeType(blob.type);
  const image = await blobToBase64(blob);
  const png = image && NON_DISPLAYABLE_FORMATS.has(format) ? await convertToPng(image) : null;

  if (seq !== getCurrentImageSeq()) return { image: "", format };
  return png ? { image: png, format: "png" } : { image, format };
}
