import { useEffect, useRef, useState } from "react";
import { Loader2, Play, Square, Video, X } from "lucide-react";
import { useLiveStreamPipeline } from "../../hooks/useLiveStreamPipeline";
import type { PipelineGraph } from "../../types/macro";
import { getCameraErrorMessage, stopStream } from "../../utils/camera";

interface LiveVideoModalProps {
  getGraph: () => PipelineGraph;
  onClose: () => void;
}

function isCameraSupported(): boolean {
  return (
    typeof navigator !== "undefined" && typeof navigator.mediaDevices?.getUserMedia === "function"
  );
}

export default function LiveVideoModal({ getGraph, onClose }: LiveVideoModalProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [cameraSupported] = useState(isCameraSupported);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [isCameraReady, setIsCameraReady] = useState(false);
  const { start, stop, status, error, processedImage, frameError, latencyMs, fps } =
    useLiveStreamPipeline({ videoRef, getGraph });

  // Escape closes the modal
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  // Open the camera while the modal is shown, and always turn it off again
  useEffect(() => {
    if (!cameraSupported) return undefined;

    let disposed = false;
    let stream: MediaStream | null = null;
    const video = videoRef.current;

    const startCamera = async () => {
      try {
        const opened = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
        if (disposed) {
          stopStream(opened);
          return;
        }
        stream = opened;
        if (video) {
          video.srcObject = opened;
          await video.play();
        }
        setIsCameraReady(true);
      } catch (cameraFailure) {
        if (!disposed) setCameraError(getCameraErrorMessage(cameraFailure));
      }
    };

    void startCamera();

    return () => {
      disposed = true;
      stopStream(stream);
      if (video) video.srcObject = null;
    };
  }, [cameraSupported]);

  const cameraProblem = cameraSupported
    ? cameraError
    : "This browser does not support camera capture.";
  const isStreaming = status === "connecting" || status === "live";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 px-4"
      onClick={onClose}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Live video"
        className="w-full max-w-5xl overflow-hidden rounded-2xl bg-white shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-gray-200 px-5 py-4">
          <div className="flex items-center gap-2">
            <Video size={18} className="text-emerald-600" />
            <h2 className="text-sm font-semibold text-gray-800">Live Video</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-600"
            aria-label="Close live video"
          >
            <X size={16} />
          </button>
        </div>

        <div className="space-y-4 p-5">
          <div className="grid gap-4 md:grid-cols-2">
            <div className="relative overflow-hidden rounded-xl bg-gray-950">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                aria-label="Camera"
                className="aspect-video w-full bg-gray-950 object-contain"
              />
              {!isCameraReady && !cameraProblem && (
                <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-gray-950/75 text-white">
                  <Loader2 size={22} className="animate-spin" />
                  <p className="text-sm">Starting camera…</p>
                </div>
              )}
            </div>

            <div className="relative overflow-hidden rounded-xl bg-gray-950">
              {processedImage ? (
                <img
                  src={processedImage}
                  alt="Processed frame"
                  className="aspect-video w-full object-contain"
                />
              ) : (
                <div className="flex aspect-video w-full items-center justify-center px-4 text-center text-sm text-gray-400">
                  {status === "connecting"
                    ? "Connecting…"
                    : "Press Start to run your pipeline on the camera."}
                </div>
              )}
              {status === "live" && (
                <span className="absolute right-2 top-2 rounded-md bg-black/60 px-2 py-1 text-xs font-medium text-white">
                  {fps} FPS{latencyMs !== null && ` · ${Math.round(latencyMs)} ms`}
                </span>
              )}
            </div>
          </div>

          {(cameraProblem ?? error) && (
            <div
              role="alert"
              className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {cameraProblem ?? error}
            </div>
          )}
          {frameError && (
            <div
              role="alert"
              className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800"
            >
              A block failed on this frame: {frameError}
            </div>
          )}

          <div className="flex justify-end">
            {isStreaming ? (
              <button
                type="button"
                onClick={stop}
                className="inline-flex items-center justify-center gap-2 rounded-lg border border-gray-200 px-4 py-2 text-sm font-medium text-gray-600 transition-colors hover:bg-gray-50"
              >
                <Square size={14} />
                Stop
              </button>
            ) : (
              <button
                type="button"
                onClick={start}
                disabled={!isCameraReady || !!cameraProblem}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Play size={14} />
                Start
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
