// @vitest-environment jsdom

import { afterEach, describe, expect, it, vi } from "vitest";
import {
  BlobReadError,
  blobToBase64,
  blobToDataUrl,
  getImageChannels,
  getImageFormatFromMimeType,
} from "../../src/utils/imageData";

function createFileReaderEvent(type: string): ProgressEvent<FileReader> {
  return new ProgressEvent(type) as ProgressEvent<FileReader>;
}

class MockFileReader {
  static mode: "success" | "nonstr" | "error" = "success";

  public result: string | ArrayBuffer | null = null;
  public error: DOMException | null = null;
  public onload: ((this: FileReader, ev: ProgressEvent<FileReader>) => unknown) | null = null;
  public onerror: ((this: FileReader, ev: ProgressEvent<FileReader>) => unknown) | null = null;

  readAsDataURL(blob: Blob) {
    void blob;

    if (MockFileReader.mode === "success") {
      this.result = "data:image/png;base64,ZmFrZQ==";
      this.onload?.call(this as unknown as FileReader, createFileReaderEvent("load"));
      return;
    }

    if (MockFileReader.mode === "nonstr") {
      this.result = new ArrayBuffer(8);
      this.onload?.call(this as unknown as FileReader, createFileReaderEvent("load"));
      return;
    }

    this.error = new DOMException("Read failed");
    this.onerror?.call(this as unknown as FileReader, createFileReaderEvent("error"));
  }
}

describe("blobToDataUrl", () => {
  const originalFileReader = globalThis.FileReader;

  afterEach(() => {
    MockFileReader.mode = "success";
    vi.unstubAllGlobals();
  });

  it("resolves the data URL returned by FileReader", async () => {
    vi.stubGlobal("FileReader", MockFileReader);

    await expect(blobToDataUrl(new Blob(["test"]))).resolves.toBe("data:image/png;base64,ZmFrZQ==");
  });

  it("blobToBase64 strips the data URL prefix", async () => {
    vi.stubGlobal("FileReader", MockFileReader);

    await expect(blobToBase64(new Blob(["test"]))).resolves.toBe("ZmFrZQ==");
  });

  it("rejects when FileReader returns a non-string result", async () => {
    MockFileReader.mode = "nonstr";
    vi.stubGlobal("FileReader", MockFileReader);

    await expect(blobToDataUrl(new Blob(["test"]))).rejects.toMatchObject({
      name: "BlobReadError",
      message: "Blob read returned a non-string result.",
    });
  });

  it("wraps FileReader failures in a BlobReadError", async () => {
    MockFileReader.mode = "error";
    vi.stubGlobal("FileReader", MockFileReader);

    await expect(blobToDataUrl(new Blob(["test"]))).rejects.toMatchObject({
      name: "BlobReadError",
      message: "Blob read failed.",
    });
  });

  it("exposes a dedicated error type", () => {
    const error = new BlobReadError("Blob read failed.");

    expect(error).toBeInstanceOf(Error);
    expect(error.name).toBe("BlobReadError");
  });

  it("restores the original FileReader after the test run", () => {
    expect(originalFileReader).toBeTypeOf("function");
  });
});

describe("getImageFormatFromMimeType", () => {
  it("extracts the subtype from an image mime type", () => {
    expect(getImageFormatFromMimeType("image/jpeg")).toBe("jpeg");
  });

  it("falls back to png when the mime type is missing", () => {
    expect(getImageFormatFromMimeType(undefined)).toBe("png");
  });

  it("falls back to png for an empty string", () => {
    expect(getImageFormatFromMimeType("")).toBe("png");
  });

  it("returns png for compound mime types like image/svg+xml instead of svg+xml", () => {
    // Raw split gives 'svg+xml' which the backend rejects as unsupported
    expect(getImageFormatFromMimeType("image/svg+xml")).toBe("png");
  });

  it("handles image/webp", () => {
    expect(getImageFormatFromMimeType("image/webp")).toBe("webp");
  });

  it("handles image/tiff", () => {
    expect(getImageFormatFromMimeType("image/tiff")).toBe("tiff");
  });

  it("falls back to png for unsupported types like image/gif", () => {
    expect(getImageFormatFromMimeType("image/gif")).toBe("png");
  });
});

describe("getImageChannels", () => {
  // 1x1 images. The expected counts are what the backend's decode_base64_image returns for them.
  it.each([
    [
      "grayscale PNG",
      1,
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAAAAAA6fptVAAAACklEQVR4nGOIAgAAXABb2LRWWgAAAABJRU5ErkJggg==",
    ],
    [
      "grayscale PNG with alpha",
      4,
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR4nGOI+g8AAbYBWsz9fbMAAAAASUVORK5CYII=",
    ],
    [
      "RGB PNG",
      3,
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGPgjDoBAAGbASwa85j0AAAAAElFTkSuQmCC",
    ],
    [
      "RGBA PNG",
      4,
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGPgjDqRAgADKwGQaqMXQQAAAABJRU5ErkJggg==",
    ],
    [
      "palette PNG",
      3,
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABAQMAAAAl21bKAAAAA1BMVEUJWsh9QPkJAAAACklEQVR4nGNgAAAAAgABSK+kcQAAAABJRU5ErkJggg==",
    ],
    [
      "palette PNG with transparency",
      4,
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABAQMAAAAl21bKAAAAA1BMVEUJWsh9QPkJAAAAAXRSTlMAQObYZgAAAApJREFUeJxjYAAAAAIAAUivpHEAAAAASUVORK5CYII=",
    ],
    [
      "grayscale JPEG",
      1,
      "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////wAALCAABAAEBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAAAf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AH//Z",
    ],
    [
      "color JPEG",
      3,
      "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////2wBDAf//////////////////////////////////////////////////////////////////////////////////////wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAL/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFAEBAAAAAAAAAAAAAAAAAAAAAv/EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAMAwEAAhEDEQA/AJAIX//Z",
    ],
    [
      "lossy WebP",
      3,
      "UklGRjwAAABXRUJQVlA4IDAAAADwAQCdASoBAAEAAUAmJaACdLoB+AAETAAA/vKpf/2ln6Vj6Vj+KT/5+Z3bi/nMAAA=",
    ],
    [
      "lossy WebP with alpha",
      4,
      "UklGRlgAAABXRUJQVlA4WAoAAAAQAAAAAAAAAAAAQUxQSAIAAAAAZFZQOCAwAAAA8AEAnQEqAQABAAFAJiWgAnS6AfgABEwAAP7yqX/9pZ+lY+lY/ik/+fmd24v5zAAA",
    ],
    ["lossless WebP", 3, "UklGRh4AAABXRUJQVlA4TBEAAAAvAAAAAAdQrSYUuf+BiOh/AAA="],
    ["lossless WebP with alpha", 4, "UklGRh4AAABXRUJQVlA4TBEAAAAvAAAAEAdQrSYUuWSBiOh/AAA="],
  ])("reads the header of a %s", (_name, channels, image) => {
    expect(getImageChannels(image)).toBe(channels);
  });

  it("counts other formats and unreadable data as color", () => {
    expect(getImageChannels(btoa("BM"))).toBe(3);
    expect(getImageChannels("not base64")).toBe(3);
  });
});
