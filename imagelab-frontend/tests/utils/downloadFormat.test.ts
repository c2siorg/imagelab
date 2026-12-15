/**
 * @vitest-environment jsdom
 */

import { afterEach, describe, expect, it, vi } from "vitest";
import { exportImageWithFormat, getExportFilename } from "../../src/utils/download";

describe("download format helpers", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("generates matching extensions for png, jpeg, and webp", () => {
    expect(getExportFilename("photo.png", "png")).toBe("photo.png");
    expect(getExportFilename("photo.png", "jpeg")).toBe("photo.jpg");
    expect(getExportFilename("photo", "webp")).toBe("photo.webp");
  });

  it("exports image using canvas.toBlob with clamped quality", async () => {
    const outBlob = new Blob(["out"], { type: "image/jpeg" });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ blob: () => Promise.resolve(new Blob(["in"])) }),
    );
    const closeMock = vi.fn();
    vi.stubGlobal(
      "createImageBitmap",
      vi.fn().mockResolvedValue({ width: 10, height: 10, close: closeMock }),
    );
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({
      drawImage: vi.fn(),
    } as unknown as CanvasRenderingContext2D);
    const toBlobSpy = vi
      .spyOn(HTMLCanvasElement.prototype, "toBlob")
      .mockImplementation((cb) => cb(outBlob));

    vi.stubGlobal("URL", {
      createObjectURL: vi.fn().mockReturnValue("blob:mock"),
      revokeObjectURL: vi.fn(),
    });
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

    await exportImageWithFormat("data:image/png;base64,AA==", "jpeg", 150, "result");

    expect(toBlobSpy).toHaveBeenCalledWith(expect.any(Function), "image/jpeg", 1);
    expect(clickSpy).toHaveBeenCalledTimes(1);
    expect(closeMock).toHaveBeenCalledTimes(1);
  });
});
