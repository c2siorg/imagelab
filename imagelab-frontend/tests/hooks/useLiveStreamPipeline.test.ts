/**
 * @vitest-environment jsdom
 */
import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  captureFrame,
  FRAME_RETRY_MS,
  getStreamUrl,
  MAX_FRAME_WIDTH,
  MIN_FRAME_INTERVAL_MS,
  useLiveStreamPipeline,
} from "../../src/hooks/useLiveStreamPipeline";
import type { PipelineGraph } from "../../src/types/macro";

// A stand-in for the browser WebSocket, so tests never open a real connection
class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSED = 3;
  url: string;
  private openHandler: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  sent: string[] = [];
  closed = false;
  opened = false;

  constructor(url: string) {
    this.url = url;
    FakeWebSocket.instances.push(this);
  }

  // Running onopen means the server accepted the connection, like a browser's open event
  get onopen() {
    const handler = this.openHandler;
    return handler
      ? () => {
          this.opened = true;
          handler();
        }
      : null;
  }

  set onopen(handler: (() => void) | null) {
    this.openHandler = handler;
  }

  get readyState() {
    if (this.closed) return FakeWebSocket.CLOSED;
    return this.opened ? FakeWebSocket.OPEN : FakeWebSocket.CONNECTING;
  }

  send(data: string) {
    // Like a browser, sending before the connection is open throws
    if (!this.opened) throw new DOMException("Still in CONNECTING state.", "InvalidStateError");
    this.sent.push(data);
  }

  close() {
    this.closed = true;
    // Like a browser, closing a socket that has not opened yet also fires error
    if (!this.opened) this.onerror?.();
    this.onclose?.();
  }

  // The server accepted the connection
  open() {
    this.onopen?.();
  }
}

const GRAPH = { nodes: [], edges: [] } as unknown as PipelineGraph;
const lastSocket = () => FakeWebSocket.instances[FakeWebSocket.instances.length - 1]!;

function fakeVideo(width: number, height: number) {
  return { videoWidth: width, videoHeight: height } as HTMLVideoElement;
}

function setup(video = fakeVideo(320, 240)) {
  return renderHook(() =>
    useLiveStreamPipeline({ videoRef: { current: video }, getGraph: () => GRAPH }),
  );
}

// Pretends the server answered the last frame
function reply(body: Record<string, unknown>) {
  act(() =>
    lastSocket().onmessage?.({
      data: JSON.stringify({
        success: true,
        image: "T1VU",
        image_format: "jpeg",
        latency_ms: 12.5,
        error: null,
        error_block_id: null,
        ...body,
      }),
    }),
  );
}

beforeEach(() => {
  FakeWebSocket.instances = [];
  vi.stubGlobal("WebSocket", FakeWebSocket);
  // jsdom has no real drawing, so every canvas gets a fake drawing tool and JPEG output
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({
    drawImage: vi.fn(),
  } as never);
  vi.spyOn(HTMLCanvasElement.prototype, "toDataURL").mockReturnValue(
    "data:image/jpeg;base64,RlJBTUU=",
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe("getStreamUrl", () => {
  it.each([
    ["http://localhost:4100", "ws://localhost:4100/api/v1/pipeline/stream"],
    ["https://imagelab.example", "wss://imagelab.example/api/v1/pipeline/stream"],
  ])("turns %s into %s", (apiUrl, expected) => {
    expect(getStreamUrl(apiUrl)).toBe(expected);
  });
});

describe("useLiveStreamPipeline connection", () => {
  it("is idle and does not connect until started", () => {
    const { result } = setup();
    expect(result.current.status).toBe("idle");
    expect(FakeWebSocket.instances).toHaveLength(0);
  });

  it("connects, then goes live when the socket opens", () => {
    const { result } = setup();
    act(() => result.current.start());
    expect(result.current.status).toBe("connecting");
    expect(lastSocket().url).toBe(getStreamUrl());

    act(() => lastSocket().open());
    expect(result.current.status).toBe("live");
  });

  it("keeps the error when the connection fails and then closes", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => {
      lastSocket().onerror?.();
      lastSocket().onclose?.();
    });
    expect(result.current.status).toBe("error");
    expect(result.current.error).toBe("Could not connect to the live stream server.");
  });

  it("ignores the error of a socket closed by Stop while connecting", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => result.current.stop());
    expect(result.current.status).toBe("idle");
    expect(result.current.error).toBeNull();
  });

  it("does not let a late error from an old socket fail the new one", () => {
    const { result } = setup();
    act(() => result.current.start());
    const old = lastSocket();
    old.opened = true; // so its error does not come during stop(), but later
    act(() => result.current.stop());
    act(() => result.current.start());
    act(() => old.onerror?.());
    expect(result.current.status).toBe("connecting");
    expect(result.current.error).toBeNull();
  });

  it("shows a message when the server closes the stream", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().open());
    act(() => lastSocket().onclose?.());
    expect(result.current.status).toBe("error");
    expect(result.current.error).toBe("The live stream server closed the connection.");
  });

  it("does not open a second connection when started twice", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => result.current.start());
    expect(FakeWebSocket.instances).toHaveLength(1);
  });

  it("closes the connection on stop", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => result.current.stop());
    expect(lastSocket().closed).toBe(true);
    expect(result.current.status).toBe("idle");
  });

  it("clears the processed frame on stop, so an old frame never shows for a new source", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().onopen?.());
    reply({ image: "T1VU" });
    act(() => result.current.stop());
    expect(result.current.processedImage).toBeNull();
  });

  it("clears an old connection error and block error on stop", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().onerror?.());
    expect(result.current.error).toBe("Could not connect to the live stream server.");
    act(() => result.current.stop());
    expect(result.current.error).toBeNull();

    act(() => result.current.start());
    act(() => lastSocket().open());
    reply({ success: false, image: null, error: "Kernel size must be odd" });
    expect(result.current.frameError).toBe("Kernel size must be odd");
    act(() => result.current.stop());
    expect(result.current.frameError).toBeNull();
  });

  it("closes the connection when the component unmounts", () => {
    const { result, unmount } = setup();
    act(() => result.current.start());
    unmount();
    expect(lastSocket().closed).toBe(true);
  });
});

describe("useLiveStreamPipeline frames", () => {
  it("sends the first frame with the current pipeline as soon as it is live", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().open());

    expect(lastSocket().sent).toHaveLength(1);
    expect(JSON.parse(lastSocket().sent[0]!)).toEqual({
      image: "RlJBTUU=",
      image_format: "jpeg",
      quality: 75,
      graph: GRAPH,
    });
  });

  it("waits for the reply before sending the next frame", () => {
    vi.useFakeTimers();
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().open());

    act(() => vi.advanceTimersByTime(1000));
    expect(lastSocket().sent).toHaveLength(1);

    reply({});
    expect(lastSocket().sent).toHaveLength(2);
  });

  it("shows the processed frame and the latency", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().open());
    reply({ image: "T1VU", latency_ms: 12.5 });

    expect(result.current.processedImage).toBe("data:image/jpeg;base64,T1VU");
    expect(result.current.latencyMs).toBe(12.5);
    expect(result.current.frameError).toBeNull();
  });

  it("shows a block error and keeps streaming", () => {
    vi.useFakeTimers();
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().open());
    reply({
      success: false,
      image: null,
      error: "Kernel size must be odd",
      error_block_id: "blur-1",
    });

    expect(result.current.frameError).toBe("Kernel size must be odd");
    act(() => vi.advanceTimersByTime(MIN_FRAME_INTERVAL_MS));
    expect(lastSocket().sent).toHaveLength(2);
  });

  it("waits at least MIN_FRAME_INTERVAL_MS between frames, even when replies are instant", () => {
    vi.useFakeTimers();
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().open());
    reply({
      success: false,
      image: null,
      error: "Kernel size must be odd",
      error_block_id: "blur-1",
    });

    act(() => vi.advanceTimersByTime(MIN_FRAME_INTERVAL_MS - 1));
    expect(lastSocket().sent).toHaveLength(1);
    act(() => vi.advanceTimersByTime(1));
    expect(lastSocket().sent).toHaveLength(2);
  });

  it("retries when the video has no picture yet", () => {
    vi.useFakeTimers();
    const video = fakeVideo(0, 0);
    const { result } = setup(video);
    act(() => result.current.start());
    act(() => lastSocket().open());
    expect(lastSocket().sent).toHaveLength(0);

    Object.assign(video, { videoWidth: 320, videoHeight: 240 });
    act(() => vi.advanceTimersByTime(FRAME_RETRY_MS));
    expect(lastSocket().sent).toHaveLength(1);
  });

  it("counts the replies of the last second as FPS", () => {
    const now = vi.spyOn(performance, "now");
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().open());

    for (const time of [0, 100, 200]) {
      now.mockReturnValue(time);
      reply({});
    }
    expect(result.current.fps).toBe(3);

    now.mockReturnValue(1500);
    reply({});
    expect(result.current.fps).toBe(1);
  });
});

describe("useLiveStreamPipeline pause and stats", () => {
  it("stops sending frames while paused and sends again on resume", () => {
    vi.useFakeTimers();
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().onopen?.());
    act(() => result.current.pause());
    expect(result.current.status).toBe("paused");

    reply({});
    act(() => vi.advanceTimersByTime(1000));
    expect(lastSocket().sent).toHaveLength(1);

    act(() => result.current.resume());
    expect(result.current.status).toBe("live");
    expect(lastSocket().sent).toHaveLength(2);
  });

  it("does not send a second frame on resume while the first is still waiting", () => {
    vi.useFakeTimers();
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().onopen?.());
    act(() => result.current.pause());
    act(() => result.current.resume());
    act(() => vi.advanceTimersByTime(1000));
    expect(lastSocket().sent).toHaveLength(1);

    reply({});
    act(() => vi.advanceTimersByTime(MIN_FRAME_INTERVAL_MS));
    expect(lastSocket().sent).toHaveLength(2);
  });

  it("stays paused when paused before the connection opens", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => result.current.pause());
    act(() => lastSocket().onopen?.());

    expect(result.current.status).toBe("paused");
    expect(lastSocket().sent).toHaveLength(0);
  });

  it("does not send on resume before the connection opens, and sends once it opens", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => result.current.pause());
    act(() => result.current.resume());
    expect(lastSocket().sent).toHaveLength(0);

    act(() => lastSocket().open());
    expect(result.current.status).toBe("live");
    expect(lastSocket().sent).toHaveLength(1);
  });

  it("keeps the connection open while paused", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().onopen?.());
    act(() => result.current.pause());
    expect(lastSocket().closed).toBe(false);
  });

  it("counts processed frames and averages their latency", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().onopen?.());
    reply({ latency_ms: 10 });
    reply({ latency_ms: 20 });

    expect(result.current.framesProcessed).toBe(2);
    expect(result.current.averageLatencyMs).toBe(15);
  });

  it("resets the stats when started again", () => {
    const { result } = setup();
    act(() => result.current.start());
    act(() => lastSocket().onopen?.());
    reply({ latency_ms: 10 });
    act(() => result.current.stop());
    act(() => result.current.start());

    expect(result.current.framesProcessed).toBe(0);
    expect(result.current.averageLatencyMs).toBeNull();
  });
});

describe("captureFrame", () => {
  function fakeCanvas() {
    const canvas = document.createElement("canvas");
    const drawImage = vi.fn();
    vi.spyOn(canvas, "getContext").mockReturnValue({ drawImage } as never);
    vi.spyOn(canvas, "toDataURL").mockReturnValue("data:image/jpeg;base64,RlJBTUU=");
    return { canvas, drawImage };
  }

  it("returns null while the video has no picture yet", () => {
    const { canvas, drawImage } = fakeCanvas();
    expect(captureFrame(fakeVideo(0, 0), canvas)).toBeNull();
    expect(drawImage).not.toHaveBeenCalled();
  });

  it("scales a large frame down to MAX_FRAME_WIDTH, keeping its shape", () => {
    const { canvas } = fakeCanvas();
    captureFrame(fakeVideo(1280, 720), canvas);
    expect(canvas.width).toBe(MAX_FRAME_WIDTH);
    expect(canvas.height).toBe(360);
  });

  it("keeps a small frame at its own size", () => {
    const { canvas } = fakeCanvas();
    captureFrame(fakeVideo(320, 240), canvas);
    expect(canvas.width).toBe(320);
    expect(canvas.height).toBe(240);
  });

  it("returns the JPEG as base64 without the data URL prefix", () => {
    const { canvas } = fakeCanvas();
    expect(captureFrame(fakeVideo(320, 240), canvas)).toBe("RlJBTUU=");
    expect(canvas.toDataURL).toHaveBeenCalledWith("image/jpeg", 0.75);
  });
});
