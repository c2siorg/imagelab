/**
 * @vitest-environment jsdom
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { exportImageWithFormat, getExportFilename } from "../../src/utils/download";

describe("download format helpers", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ blob: () => Promise.resolve(new Blob(["in"])) }),
    );
    vi.stubGlobal(
      "createImageBitmap",
      vi.fn().mockResolvedValue({ width: 10, height: 10, close: vi.fn() }),
    );
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn().mockReturnValue("blob:mock"),
      revokeObjectURL: vi.fn(),
    });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("generates matching extensions for png, jpeg, and webp", () => {
    expect(getExportFilename("photo.png", "png")).toBe("photo.png");
    expect(getExportFilename("photo.png", "jpeg")).toBe("photo.jpg");
    expect(getExportFilename("photo", "webp")).toBe("photo.webp");
  });

  it("exports JPEG with white background fill and upper quality clamped to 1", async () => {
    const fillRectMock = vi.fn();
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({
      fillStyle: "",
      fillRect: fillRectMock,
      drawImage: vi.fn(),
    } as unknown as CanvasRenderingContext2D);
    const toBlobSpy = vi
      .spyOn(HTMLCanvasElement.prototype, "toBlob")
      .mockImplementation((cb) => cb(new Blob(["out"], { type: "image/jpeg" })));

    await exportImageWithFormat("data:image/png;base64,AA==", "jpeg", 150, "result");

    expect(fillRectMock).toHaveBeenCalledWith(0, 0, 10, 10);
    expect(toBlobSpy).toHaveBeenCalledWith(expect.any(Function), "image/jpeg", 1);
  });

  it("exports PNG with undefined quality and WebP with lower quality clamped to 0.1", async () => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({
      drawImage: vi.fn(),
    } as unknown as CanvasRenderingContext2D);
    const toBlobSpy = vi
      .spyOn(HTMLCanvasElement.prototype, "toBlob")
      .mockImplementationOnce((cb) => cb(new Blob(["out"], { type: "image/png" })))
      .mockImplementationOnce((cb) => cb(new Blob(["out"], { type: "image/webp" })));

    await exportImageWithFormat("data:image/png;base64,AA==", "png", 50, "result");
    expect(toBlobSpy).toHaveBeenNthCalledWith(1, expect.any(Function), "image/png", undefined);

    await exportImageWithFormat("data:image/png;base64,AA==", "webp", 0, "result");
    expect(toBlobSpy).toHaveBeenNthCalledWith(2, expect.any(Function), "image/webp", 0.1);
  });

  it("throws when browser falls back to a different MIME type", async () => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({
      drawImage: vi.fn(),
    } as unknown as CanvasRenderingContext2D);
    vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation((cb) =>
      cb(new Blob(["out"], { type: "image/png" })),
    );

    await expect(
      exportImageWithFormat("data:image/png;base64,AA==", "webp", 80, "result"),
    ).rejects.toThrow("WEBP export is not supported in this browser");
  });
});
