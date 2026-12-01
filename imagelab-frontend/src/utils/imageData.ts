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
