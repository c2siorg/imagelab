/**
 * @vitest-environment jsdom
 */
import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  isRecordingSupported,
  RECORDING_MIME_TYPE,
  recordingFileName,
  useFrameRecorder,
} from "../../src/hooks/useFrameRecorder";
import { downloadHref } from "../../src/utils/download";

vi.mock("../../src/utils/download", () => ({ downloadHref: vi.fn() }));

// A stand-in for the browser MediaRecorder: stop() hands over one chunk, like a real recording
class FakeMediaRecorder {
  static instances: FakeMediaRecorder[] = [];
  static isTypeSupported = vi.fn(() => true);
  stream: unknown;
  options: unknown;
  started = false;
  ondataavailable: ((event: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;

  constructor(stream: unknown, options: unknown) {
    this.stream = stream;
    this.options = options;
    FakeMediaRecorder.instances.push(this);
  }

  start() {
    this.started = true;
  }

  stop() {
    this.ondataavailable?.({ data: new Blob(["video"]) });
    this.onstop?.();
  }
}

const drawImage = vi.fn();
const canvasStream = { id: "canvas-stream" };
const lastRecorder = () => FakeMediaRecorder.instances[FakeMediaRecorder.instances.length - 1]!;

function frame(width: number, height: number) {
  return { naturalWidth: width, naturalHeight: height } as HTMLImageElement;
}

beforeEach(() => {
  FakeMediaRecorder.instances = [];
  vi.stubGlobal("MediaRecorder", FakeMediaRecorder);
  HTMLCanvasElement.prototype.captureStream = vi.fn(() => canvasStream as unknown as MediaStream);
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({ drawImage } as never);
  URL.createObjectURL = vi.fn(() => "blob:recording");
  URL.revokeObjectURL = vi.fn();
  drawImage.mockClear();
  vi.mocked(downloadHref).mockClear();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  Reflect.deleteProperty(HTMLCanvasElement.prototype, "captureStream");
});

describe("isRecordingSupported", () => {
  it("is true when the browser can record a canvas as WebM", () => {
    expect(isRecordingSupported()).toBe(true);
    expect(FakeMediaRecorder.isTypeSupported).toHaveBeenCalledWith(RECORDING_MIME_TYPE);
  });

  it("is false without MediaRecorder", () => {
    vi.stubGlobal("MediaRecorder", undefined);
    expect(isRecordingSupported()).toBe(false);
  });
});

describe("recordingFileName", () => {
  it("names the video after the current time", () => {
    expect(recordingFileName(new Date("2026-12-27T10:30:00.000Z"))).toBe(
      "imagelab-live-2026-12-27T10-30-00-000Z.webm",
    );
  });
});

describe("useFrameRecorder", () => {
  it("records the canvas stream as WebM, sized to the first frame", () => {
    const { result } = renderHook(() => useFrameRecorder());
    act(() => result.current.start(frame(640, 360)));

    expect(result.current.isRecording).toBe(true);
    expect(lastRecorder().stream).toBe(canvasStream);
    expect(lastRecorder().options).toEqual({ mimeType: RECORDING_MIME_TYPE });
    expect(lastRecorder().started).toBe(true);
    expect(drawImage).toHaveBeenCalledTimes(1);
  });

  it("draws each new frame while recording, and none before", () => {
    const { result } = renderHook(() => useFrameRecorder());
    act(() => result.current.drawFrame(frame(640, 360)));
    expect(drawImage).not.toHaveBeenCalled();

    act(() => result.current.start(frame(640, 360)));
    act(() => result.current.drawFrame(frame(640, 360)));
    expect(drawImage).toHaveBeenCalledTimes(2);
  });

  it("downloads the recording as a .webm file when stopped", () => {
    const { result } = renderHook(() => useFrameRecorder());
    act(() => result.current.start(frame(640, 360)));
    act(() => result.current.stop());

    expect(result.current.isRecording).toBe(false);
    expect(downloadHref).toHaveBeenCalledWith("blob:recording", expect.stringMatching(/\.webm$/));
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:recording");
  });

  it("throws the recording away when the component unmounts while recording", () => {
    const { result, unmount } = renderHook(() => useFrameRecorder());
    act(() => result.current.start(frame(640, 360)));
    unmount();

    expect(downloadHref).not.toHaveBeenCalled();
  });
});
