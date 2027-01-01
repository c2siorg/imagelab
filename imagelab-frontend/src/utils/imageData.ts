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

/**
 * Channel count the backend gets when it decodes this base64 image: 1 for grayscale, 3 for
 * color, 4 with alpha. Reads the PNG, JPEG or WebP header. Anything else counts as color.
 */
export function getImageChannels(base64: string): number {
  let data: string;
  try {
    data = atob(base64);
  } catch {
    return 3;
  }
  const uint16 = (offset: number) => data.charCodeAt(offset) * 256 + data.charCodeAt(offset + 1);
  const uint32 = (offset: number) => uint16(offset) * 65536 + uint16(offset + 2);

  if (data.startsWith("\x89PNG\r\n\x1a\n")) {
    const colorType = data.charCodeAt(25);
    if (colorType === 0) return 1;
    // The backend expands gray with alpha (4) to BGRA, the same as RGBA (6)
    if (colorType === 4 || colorType === 6) return 4;
    // RGB and palette images store transparency in a tRNS chunk before the pixel data
    for (let offset = 8; offset < data.length; offset += 12 + uint32(offset)) {
      const chunk = data.slice(offset + 4, offset + 8);
      if (chunk === "tRNS") return 4;
      if (chunk === "IDAT") break;
    }
  } else if (data.startsWith("\xff\xd8")) {
    for (let offset = 2; offset < data.length; offset += 2 + uint16(offset + 2)) {
      const marker = data.charCodeAt(offset + 1);
      // Frame headers are C0-CF, except C4, C8 and CC
      if (marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker)) {
        return data.charCodeAt(offset + 9) === 1 ? 1 : 3;
      }
    }
  } else if (data.startsWith("RIFF") && data.startsWith("WEBP", 8)) {
    // Both headers keep the alpha flag in bit 4, at different offsets
    const chunk = data.slice(12, 16);
    const flags =
      chunk === "VP8X" ? data.charCodeAt(20) : chunk === "VP8L" ? data.charCodeAt(24) : 0;
    if (flags & 0x10) return 4;
  }
  return 3;
}
