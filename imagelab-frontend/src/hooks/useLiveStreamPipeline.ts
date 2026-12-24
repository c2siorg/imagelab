import { useCallback, useEffect, useRef, useState, type RefObject } from "react";
import { API_URL } from "../api/client";
import type { PipelineGraph } from "../types/macro";

/** Frames are scaled down to this width before sending, to keep each message small. */
export const MAX_FRAME_WIDTH = 640;
const JPEG_QUALITY = 0.75;
/** How long to wait before trying again when the video has no picture yet. */
export const FRAME_RETRY_MS = 100;
/** Webcams give about 30 new pictures a second, so sending more often only repeats frames. */
const MAX_FPS = 30;
/** The shortest gap between two frames, rounded up to whole milliseconds (34 ms). */
export const MIN_FRAME_INTERVAL_MS = Math.ceil(1000 / MAX_FPS);

/**
 * Draws the video's current picture onto the canvas (at most MAX_FRAME_WIDTH wide)
 * and returns it as base64 JPEG without the "data:image/jpeg;base64," prefix.
 * Returns null when the video has no picture yet.
 */
export function captureFrame(video: HTMLVideoElement, canvas: HTMLCanvasElement): string | null {
  if (!video.videoWidth || !video.videoHeight) return null;

  const scale = Math.min(1, MAX_FRAME_WIDTH / video.videoWidth);
  canvas.width = Math.round(video.videoWidth * scale);
  canvas.height = Math.round(video.videoHeight * scale);

  const context = canvas.getContext("2d");
  if (!context) return null;
  context.drawImage(video, 0, 0, canvas.width, canvas.height);

  return canvas.toDataURL("image/jpeg", JPEG_QUALITY).split(",")[1] ?? null;
}

/** Where the backend streams processed frames (see #775). */
export function getStreamUrl(apiUrl: string = API_URL): string {
  return `${apiUrl.replace(/^http/, "ws")}/api/v1/pipeline/stream`;
}

export type LiveStreamStatus = "idle" | "connecting" | "live" | "error";

/** One reply from the backend, as defined in the #775 contract. */
interface StreamFrameReply {
  success: boolean;
  image: string | null;
  image_format: string;
  latency_ms: number;
  error: string | null;
  error_block_id: string | null;
}

interface LiveStreamOptions {
  videoRef: RefObject<HTMLVideoElement | null>;
  getGraph: () => PipelineGraph;
}

export function useLiveStreamPipeline({ videoRef, getGraph }: LiveStreamOptions) {
  const socketRef = useRef<WebSocket | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const retryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastSentAtRef = useRef(Number.NEGATIVE_INFINITY);
  const replyTimesRef = useRef<number[]>([]);
  const getGraphRef = useRef(getGraph);

  const [status, setStatus] = useState<LiveStreamStatus>("idle");
  const [error, setError] = useState<string | null>(null);
  const [processedImage, setProcessedImage] = useState<string | null>(null);
  const [frameError, setFrameError] = useState<string | null>(null);
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const [fps, setFps] = useState(0);

  // Always use the latest pipeline, so editing blocks while streaming takes effect
  useEffect(() => {
    getGraphRef.current = getGraph;
  }, [getGraph]);

  const clearRetry = () => {
    if (retryTimerRef.current) clearTimeout(retryTimerRef.current);
    retryTimerRef.current = null;
  };

  const stop = useCallback(() => {
    clearRetry();

    replyTimesRef.current = [];
    const socket = socketRef.current;
    socketRef.current = null;
    socket?.close();
    setFps(0);
    setStatus("idle");
  }, []);

  const start = useCallback(() => {
    if (socketRef.current) return; // already connected or connecting
    setError(null);
    setFrameError(null);
    setProcessedImage(null);
    setStatus("connecting");
    lastSentAtRef.current = Number.NEGATIVE_INFINITY; // the first frame goes out at once
    const socket = new WebSocket(getStreamUrl());
    socketRef.current = socket;

    // Sends one frame. It is only called when the socket opens and after each reply,
    // so there is never more than one frame waiting at the server.
    const sendFrame = () => {
      if (socketRef.current !== socket) return;
      const wait = lastSentAtRef.current + MIN_FRAME_INTERVAL_MS - performance.now();
      if (wait > 0) {
        // Too soon after the last frame: wait so we send at most MAX_FPS frames a second
        retryTimerRef.current = setTimeout(sendFrame, wait);
        return;
      }
      canvasRef.current ??= document.createElement("canvas");
      const video = videoRef.current;
      const image = video ? captureFrame(video, canvasRef.current) : null;
      if (!image) {
        // No picture yet (the camera is still starting): try again shortly
        retryTimerRef.current = setTimeout(sendFrame, FRAME_RETRY_MS);
        return;
      }

      lastSentAtRef.current = performance.now();
      socket.send(
        JSON.stringify({ image, image_format: "jpeg", quality: 75, graph: getGraphRef.current() }),
      );
    };

    socket.onopen = () => {
      setStatus("live");
      sendFrame();
    };

    socket.onmessage = (event: MessageEvent<string>) => {
      try {
        const reply = JSON.parse(event.data) as StreamFrameReply;
        if (reply.success && reply.image) {
          setProcessedImage(`data:image/${reply.image_format};base64,${reply.image}`);
          setFrameError(null);
        } else {
          setFrameError(reply.error ?? "The pipeline failed on this frame.");
        }
        setLatencyMs(reply.latency_ms);
      } catch {
        setFrameError("The server sent a reply that could not be read.");
      }

      // FPS = how many replies arrived during the last second
      const now = performance.now();
      const recent = replyTimesRef.current.filter((time) => now - time < 1000);
      recent.push(now);
      replyTimesRef.current = recent;
      setFps(recent.length);

      sendFrame();
    };

    socket.onerror = () => {
      // Closing a socket that is still connecting (Stop, or a new Start) also fires error
      if (socketRef.current !== socket) return;
      setError("Could not connect to the live stream server.");
      setStatus("error");
    };

    socket.onclose = () => {
      if (socketRef.current !== socket) return; // closed by stop(), already handled
      clearRetry();
      socketRef.current = null;
      // stop() was not called, so the server or a proxy ended the stream
      setError((current) => current ?? "The live stream server closed the connection.");
      setStatus("error");
    };
  }, [videoRef]);

  // Close the connection when the component using this hook goes away
  useEffect(() => stop, [stop]);

  return { start, stop, status, error, processedImage, frameError, latencyMs, fps };
}
