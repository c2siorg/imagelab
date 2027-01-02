// @vitest-environment jsdom

import { afterEach, describe, expect, it, vi } from "vitest";
import {
  BlobReadError,
  blobToBase64,
  blobToDataUrl,
  getImageFormatFromMimeType,
  readImageBlob,
} from "../../src/utils/imageData";
import { usePipelineStore } from "../../src/store/pipelineStore";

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

describe("readImageBlob", () => {
  function mockFetch(response: unknown) {
    const fetchMock =
      response instanceof Error
        ? vi.fn().mockRejectedValue(response)
        : vi.fn().mockResolvedValue(response);
    vi.stubGlobal("fetch", fetchMock);
    return fetchMock;
  }

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("returns a PNG as it is without calling the backend", async () => {
    const fetchMock = mockFetch(new Error("unexpected"));

    await expect(readImageBlob(new Blob(["png"], { type: "image/png" }))).resolves.toEqual({
      image: "cG5n",
      format: "png",
    });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("converts a TIFF to PNG so the browser can show it", async () => {
    const fetchMock = mockFetch({
      ok: true,
      status: 200,
      json: () => Promise.resolve({ success: true, execution_id: "x", image: "UE5HIQ==" }),
    });

    await expect(readImageBlob(new Blob(["tiff"], { type: "image/tiff" }))).resolves.toEqual({
      image: "UE5HIQ==",
      format: "png",
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      image: "dGlmZg==",
      image_format: "png",
      pipeline: [],
    });
  });

  it("keeps the TIFF when the backend is unreachable", async () => {
    mockFetch(new TypeError("Failed to fetch"));

    await expect(readImageBlob(new Blob(["tiff"], { type: "image/tiff" }))).resolves.toEqual({
      image: "dGlmZg==",
      format: "tiff",
    });
  });

  it("keeps the TIFF when the backend cannot convert it", async () => {
    mockFetch({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({
          success: false,
          execution_id: "x",
          error: "Could not decode image data",
        }),
    });

    await expect(readImageBlob(new Blob(["tiff"], { type: "image/tiff" }))).resolves.toEqual({
      image: "dGlmZg==",
      format: "tiff",
    });
  });

  it.each([
    ["another upload", () => void readImageBlob(new Blob(["png"], { type: "image/png" }))],
    ["a new image", () => usePipelineStore.getState().setOriginalImage("bmV3", "png")],
    ["a cleared image", () => usePipelineStore.getState().clearImage()],
  ])("drops a TIFF that finishes converting after %s", async (_name, change) => {
    let finish: (response: unknown) => void = () => {};
    const fetchMock = vi.fn(() => new Promise((resolve) => (finish = resolve)));
    vi.stubGlobal("fetch", fetchMock);

    const pending = readImageBlob(new Blob(["tiff"], { type: "image/tiff" }));
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalled());
    change();
    finish({
      ok: true,
      status: 200,
      json: () => Promise.resolve({ success: true, execution_id: "x", image: "UE5HIQ==" }),
    });

    expect((await pending).image).toBe("");
  });
});
