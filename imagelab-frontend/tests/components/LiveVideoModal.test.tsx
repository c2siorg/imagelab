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

// The recorder is tested on its own too
const recorder = vi.hoisted(() => ({ value: {} as Record<string, unknown> }));
vi.mock("../../src/hooks/useFrameRecorder", () => ({
  isRecordingSupported: () => true,
  useFrameRecorder: () => recorder.value,
}));

function recorderState(overrides: Record<string, unknown> = {}) {
  return { isRecording: false, start: vi.fn(), stop: vi.fn(), drawFrame: vi.fn(), ...overrides };
}

function hookState(overrides: Record<string, unknown> = {}) {
  return {
    start: vi.fn(),
    stop: vi.fn(),
    pause: vi.fn(),
    resume: vi.fn(),
    status: "idle",
    error: null,
    processedImage: null,
    frameError: null,
    latencyMs: null,
    averageLatencyMs: null,
    framesProcessed: 0,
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
  recorder.value = recorderState();
  URL.createObjectURL = vi.fn((file: Blob) => `blob:${(file as File).name}`);
  URL.revokeObjectURL = vi.fn();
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

  it("pauses and resumes the webcam stream", async () => {
    stubCamera();
    hook.value = hookState({ status: "live" });
    const { rerender } = await renderModal();
    fireEvent.click(screen.getByRole("button", { name: "Pause" }));
    expect(hook.value.pause).toHaveBeenCalled();

    hook.value = hookState({ status: "paused" });
    rerender(<LiveVideoModal getGraph={() => ({}) as PipelineGraph} onClose={vi.fn()} />);
    expect(screen.getByText("Paused")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Resume" }));
    expect(hook.value.resume).toHaveBeenCalled();
  });

  it("shows the processed frame count and the average latency", async () => {
    stubCamera();
    hook.value = hookState({
      status: "live",
      fps: 12,
      latencyMs: 18,
      framesProcessed: 340,
      averageLatencyMs: 21.6,
    });
    await renderModal();

    expect(screen.getByText("340 frames · avg 22 ms")).toBeTruthy();
  });
});

describe("LiveVideoModal video file", () => {
  async function chooseFile(name = "street.mp4") {
    fireEvent.click(screen.getByRole("button", { name: "Video file" }));
    const file = new File(["video"], name, { type: "video/mp4" });
    await act(async () => {
      fireEvent.change(screen.getByLabelText("Video file"), { target: { files: [file] } });
    });
    return screen.getByLabelText(name) as HTMLVideoElement;
  }

  it("turns the camera off when switching to a video file", async () => {
    const getUserMedia = stubCamera();
    await renderModal();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Video file" }));
    });

    expect(track.stop).toHaveBeenCalled();
    expect(getUserMedia).toHaveBeenCalledTimes(1);
    expect(screen.getByText(/Choose an \.mp4, \.webm or \.mov video/)).toBeTruthy();
    expect((screen.getByRole("button", { name: "Start" }) as HTMLButtonElement).disabled).toBe(
      true,
    );
  });

  it("plays the chosen file and enables Start once it has loaded", async () => {
    stubCamera();
    await renderModal();
    const video = await chooseFile();

    expect(video.getAttribute("src")).toBe("blob:street.mp4");
    fireEvent.loadedData(video);
    expect((screen.getByRole("button", { name: "Start" }) as HTMLButtonElement).disabled).toBe(
      false,
    );
  });

  it("works without camera support", async () => {
    await renderModal();
    const video = await chooseFile();
    fireEvent.loadedData(video);

    expect(screen.queryByRole("alert")).toBeNull();
    expect((screen.getByRole("button", { name: "Start" }) as HTMLButtonElement).disabled).toBe(
      false,
    );
  });

  it("loops the video until the loop box is unticked", async () => {
    stubCamera();
    await renderModal();
    const video = await chooseFile();
    expect(video.loop).toBe(true);

    fireEvent.click(screen.getByRole("checkbox", { name: "Loop video" }));
    expect(video.loop).toBe(false);
  });

  it("pauses and resumes the stream with the video's own controls", async () => {
    stubCamera();
    await renderModal();
    const video = await chooseFile();

    fireEvent.pause(video);
    expect(hook.value.pause).toHaveBeenCalled();
    fireEvent.play(video);
    expect(hook.value.resume).toHaveBeenCalled();
  });

  it("unloads the uploaded video when switching back to the webcam", async () => {
    stubCamera();
    await renderModal();
    const fileVideo = await chooseFile();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Webcam" }));
    });

    expect(fileVideo.isConnected).toBe(false);
    expect(screen.getByLabelText("Camera").getAttribute("src")).toBeNull();
  });

  it("explains when the browser cannot play the chosen video", async () => {
    stubCamera();
    await renderModal();
    const video = await chooseFile();
    fireEvent.error(video);

    expect(screen.getByRole("alert").textContent).toContain("cannot be played in this browser");
    expect((screen.getByRole("button", { name: "Start" }) as HTMLButtonElement).disabled).toBe(
      true,
    );
  });

  it("frees the old video when another is chosen, and the last one on close", async () => {
    stubCamera();
    const { unmount } = await renderModal();
    await chooseFile("first.mp4");
    await chooseFile("second.mp4");
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:first.mp4");

    unmount();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:second.mp4");
  });
});

describe("LiveVideoModal recording", () => {
  it("can only record once processed frames arrive", async () => {
    stubCamera();
    await renderModal();
    expect((screen.getByRole("button", { name: "Record" }) as HTMLButtonElement).disabled).toBe(
      true,
    );
  });

  it("records from the processed frame", async () => {
    stubCamera();
    hook.value = hookState({ status: "live", processedImage: "data:image/jpeg;base64,T1VU" });
    await renderModal();
    fireEvent.click(screen.getByRole("button", { name: "Record" }));

    expect(recorder.value.start).toHaveBeenCalledWith(
      screen.getByRole("img", { name: "Processed frame" }),
    );
  });

  it("stops recording when the stream ends without Stop", async () => {
    stubCamera();
    hook.value = hookState({
      status: "error",
      error: "The live stream server closed the connection.",
    });
    recorder.value = recorderState({ isRecording: true });
    await renderModal();

    expect(recorder.value.stop).toHaveBeenCalled();
  });

  it("stops recording, and stops it before the stream when Stop is clicked", async () => {
    stubCamera();
    hook.value = hookState({ status: "live", processedImage: "data:image/jpeg;base64,T1VU" });
    recorder.value = recorderState({ isRecording: true });
    await renderModal();
    expect(screen.getByText("REC")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Stop recording" }));
    expect(recorder.value.stop).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Stop" }));
    expect(recorder.value.stop).toHaveBeenCalledTimes(2);
    expect(hook.value.stop).toHaveBeenCalled();
  });
});
