/**
 * @vitest-environment jsdom
 */
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import LiveVideoModal from "../../src/components/LiveVideo/LiveVideoModal";
import type { PipelineGraph } from "../../src/types/macro";

// The hook is tested on its own, so here it is replaced by values each test chooses
const hook = vi.hoisted(() => ({ value: {} as Record<string, unknown> }));
vi.mock("../../src/hooks/useLiveStreamPipeline", () => ({
  useLiveStreamPipeline: () => hook.value,
}));

function hookState(overrides: Record<string, unknown> = {}) {
  return {
    start: vi.fn(),
    stop: vi.fn(),
    status: "idle",
    error: null,
    processedImage: null,
    frameError: null,
    errorBlockId: null,
    latencyMs: null,
    fps: 0,
    ...overrides,
  };
}

const track = { stop: vi.fn() };
const stream = { getTracks: () => [track] } as unknown as MediaStream;

function stubCamera(getUserMedia = vi.fn().mockResolvedValue(stream)) {
  Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: { getUserMedia } });
  return getUserMedia;
}

async function renderModal(onClose = vi.fn()) {
  const view = render(<LiveVideoModal getGraph={() => ({}) as PipelineGraph} onClose={onClose} />);
  await act(async () => {}); // let the camera finish starting
  return { ...view, onClose };
}

beforeEach(() => {
  hook.value = hookState();
  track.stop.mockClear();
  vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue(undefined);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  Reflect.deleteProperty(navigator, "mediaDevices");
});

describe("LiveVideoModal", () => {
  it("opens the camera and enables Start once it is ready", async () => {
    const getUserMedia = stubCamera();
    await renderModal();

    expect(getUserMedia).toHaveBeenCalledWith({ video: true, audio: false });
    expect((screen.getByRole("button", { name: "Start" }) as HTMLButtonElement).disabled).toBe(
      false,
    );
  });

  it("explains when the browser has no camera support", async () => {
    await renderModal();

    expect(screen.getByRole("alert").textContent).toContain(
      "This browser does not support camera capture.",
    );
    expect((screen.getByRole("button", { name: "Start" }) as HTMLButtonElement).disabled).toBe(
      true,
    );
  });

  it("shows a friendly message when camera permission is denied", async () => {
    const denied = Object.assign(new Error("denied"), { name: "NotAllowedError" });
    stubCamera(vi.fn().mockRejectedValue(denied));
    await renderModal();

    expect(screen.getByRole("alert").textContent).toContain("Camera permission was denied");
  });

  it("starts streaming when Start is clicked", async () => {
    stubCamera();
    await renderModal();
    fireEvent.click(screen.getByRole("button", { name: "Start" }));

    expect(hook.value.start).toHaveBeenCalled();
  });

  it("shows Stop while live, with the processed frame, FPS and latency", async () => {
    stubCamera();
    hook.value = hookState({
      status: "live",
      processedImage: "data:image/jpeg;base64,T1VU",
      fps: 12,
      latencyMs: 18.4,
    });
    await renderModal();

    expect(screen.getByRole("img", { name: "Processed frame" }).getAttribute("src")).toBe(
      "data:image/jpeg;base64,T1VU",
    );
    expect(screen.getByText("12 FPS · 18 ms")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Stop" }));
    expect(hook.value.stop).toHaveBeenCalled();
  });

  it("shows connection and block errors", async () => {
    stubCamera();
    hook.value = hookState({
      error: "Could not connect to the live stream server.",
      frameError: "Kernel size must be odd",
    });
    await renderModal();

    const alerts = screen.getAllByRole("alert");
    expect(alerts[0].textContent).toContain("Could not connect to the live stream server.");
    expect(alerts[1].textContent).toContain(
      "A block failed on this frame: Kernel size must be odd",
    );
  });

  it("turns the camera off when the modal closes", async () => {
    stubCamera();
    const { unmount } = await renderModal();
    unmount();

    expect(track.stop).toHaveBeenCalled();
  });

  it("closes on Escape and on the close button", async () => {
    stubCamera();
    const { onClose } = await renderModal();

    fireEvent.keyDown(document, { key: "Escape" });
    fireEvent.click(screen.getByRole("button", { name: "Close live video" }));
    expect(onClose).toHaveBeenCalledTimes(2);
  });
});
