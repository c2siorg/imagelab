export type ExportImageFormat = "png" | "jpeg" | "webp";

const FORMAT_META: Record<ExportImageFormat, { mime: string; ext: string }> = {
  png: { mime: "image/png", ext: "png" },
  jpeg: { mime: "image/jpeg", ext: "jpg" },
  webp: { mime: "image/webp", ext: "webp" },
};

/** Saves `url` (a data: or blob: URL) as `filename` through a temporary link click. */
export function downloadHref(url: string, filename: string): void {
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
}

export function getExportFilename(baseName: string, format: ExportImageFormat): string {
  const clean = baseName.replace(/\.[^/.]+$/, "").trim() || "processed_image";
  return `${clean}.${FORMAT_META[format].ext}`;
}

export async function exportImageWithFormat(
  dataUrl: string,
  format: ExportImageFormat,
  quality: number = 90,
  baseName: string = "processed_image",
): Promise<void> {
  const { mime } = FORMAT_META[format];
  const clampedQuality = Math.max(10, Math.min(100, quality)) / 100;
  const filename = getExportFilename(baseName, format);

  const response = await fetch(dataUrl);
  const srcBlob = await response.blob();
  const bitmap = await createImageBitmap(srcBlob);
  try {
    const canvas = document.createElement("canvas");
    canvas.width = bitmap.width;
    canvas.height = bitmap.height;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      throw new Error("2D canvas context unavailable");
    }
    if (format === "jpeg") {
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
    }
    ctx.drawImage(bitmap, 0, 0);
    const outBlob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob(resolve, mime, format === "png" ? undefined : clampedQuality),
    );
    if (!outBlob) {
      throw new Error(`Failed to encode image as ${format.toUpperCase()}`);
    }
    if (outBlob.type !== mime) {
      throw new Error(`${format.toUpperCase()} export is not supported in this browser`);
    }
    const url = URL.createObjectURL(outBlob);
    try {
      downloadHref(url, filename);
    } finally {
      URL.revokeObjectURL(url);
    }
  } finally {
    bitmap.close();
  }
}
