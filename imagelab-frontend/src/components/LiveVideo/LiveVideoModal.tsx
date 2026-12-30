import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { Camera, Circle, Film, Loader2, Pause, Play, Square, Upload, Video, X } from "lucide-react";
import { isRecordingSupported, useFrameRecorder } from "../../hooks/useFrameRecorder";
import { useLiveStreamPipeline } from "../../hooks/useLiveStreamPipeline";
import type { PipelineGraph } from "../../types/macro";
import { getCameraErrorMessage, stopStream } from "../../utils/camera";

interface LiveVideoModalProps {
  getGraph: () => PipelineGraph;
  onClose: () => void;
}

type VideoSource = "webcam" | "file";

/** Video files the browser can usually play. */
const VIDEO_FILE_TYPES = "video/mp4,video/webm,video/quicktime,.mp4,.webm,.mov";

function isCameraSupported(): boolean {
  return (
    typeof navigator !== "undefined" && typeof navigator.mediaDevices?.getUserMedia === "function"
  );
}

const sourceButton = (active: boolean) =>
  `inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
    active ? "bg-white text-gray-800 shadow-sm" : "text-gray-500 hover:text-gray-700"
  }`;

const outlineButton =
  "inline-flex items-center justify-center gap-2 rounded-lg border border-gray-200 px-4 py-2 text-sm font-medium text-gray-600 transition-colors hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50";

export default function LiveVideoModal({ getGraph, onClose }: LiveVideoModalProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const processedRef = useRef<HTMLImageElement | null>(null);
  const [cameraSupported] = useState(isCameraSupported);
  const [recordingSupported] = useState(isRecordingSupported);
  const [source, setSource] = useState<VideoSource>("webcam");
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [isCameraReady, setIsCameraReady] = useState(false);
  const [file, setFile] = useState<{ name: string; url: string } | null>(null);
  const [isFileReady, setIsFileReady] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const [loop, setLoop] = useState(true);
  const {
    start,
    stop,
    pause,
    resume,
    status,
    error,
    processedImage,
    frameError,
    latencyMs,
    averageLatencyMs,
    framesProcessed,
    fps,
  } = useLiveStreamPipeline({ videoRef, getGraph });
  const recorder = useFrameRecorder();
  const { isRecording, stop: stopRecording } = recorder;

  // A stream that ends without Stop (the server closed it, the connection was lost) ends the recording too
  useEffect(() => {
    if (isRecording && (status === "idle" || status === "error")) stopRecording();
  }, [isRecording, status, stopRecording]);

  // Escape closes the modal
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  // Open the camera while the webcam is the source, and always turn it off again
  useEffect(() => {
    if (!cameraSupported || source !== "webcam") return undefined;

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
  }, [cameraSupported, source]);

  // Free the uploaded video's memory when it is replaced or the modal closes
  useEffect(() => {
    if (!file) return undefined;
    return () => URL.revokeObjectURL(file.url);
  }, [file]);

  const stopStreaming = () => {
    if (recorder.isRecording) recorder.stop();
    stop();
  };

  const chooseSource = (next: VideoSource) => {
    if (next === source) return;
    stopStreaming();
    setIsCameraReady(false);
    setCameraError(null);
    setFileError(null);
    setSource(next);
  };

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const chosen = event.target.files?.[0];
    // Clear the input so choosing the same file again still fires a change event
    event.target.value = "";
    if (!chosen) return;
    stopStreaming();
    setIsFileReady(false);
    setFileError(null);
    setFile({ name: chosen.name, url: URL.createObjectURL(chosen) });
  };

  const handleStart = () => {
    start();
    if (source === "file") void videoRef.current?.play().catch(() => undefined);
  };

  // For an uploaded video, Pause and Resume also pause and play the video itself,
  // and its own controls pause and resume the stream through onPause / onPlay
  const handlePause = () => (source === "file" ? videoRef.current?.pause() : pause());
  const handleResume = () =>
    source === "file" ? void videoRef.current?.play().catch(() => undefined) : resume();

  const toggleRecording = () => {
    if (recorder.isRecording) recorder.stop();
    else if (processedRef.current) recorder.start(processedRef.current);
  };

  const cameraProblem =
    source !== "webcam"
      ? null
      : cameraSupported
        ? cameraError
        : "This browser does not support camera capture.";
  const isSourceReady = source === "webcam" ? isCameraReady : isFileReady;
  const isActive = status === "connecting" || status === "live" || status === "paused";
  const canRecord = (status === "live" || status === "paused") && !!processedImage;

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
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div
              className="inline-flex rounded-lg bg-gray-100 p-1"
              role="group"
              aria-label="Source"
            >
              <button
                type="button"
                aria-pressed={source === "webcam"}
                onClick={() => chooseSource("webcam")}
                className={sourceButton(source === "webcam")}
              >
                <Camera size={14} />
                Webcam
              </button>
              <button
                type="button"
                aria-pressed={source === "file"}
                onClick={() => chooseSource("file")}
                className={sourceButton(source === "file")}
              >
                <Film size={14} />
                Video file
              </button>
            </div>

            {source === "file" && (
              <div className="flex items-center gap-4">
                {file && (
                  <label className="flex items-center gap-2 text-sm text-gray-600">
                    <input
                      type="checkbox"
                      checked={loop}
                      onChange={(event) => setLoop(event.target.checked)}
                    />
                    Loop video
                  </label>
                )}
                <label className={`${outlineButton} cursor-pointer`}>
                  <Upload size={14} />
                  {file ? "Change video" : "Choose video"}
                  <input
                    type="file"
                    accept={VIDEO_FILE_TYPES}
                    onChange={handleFileChange}
                    className="hidden"
                    aria-label="Video file"
                  />
                </label>
              </div>
            )}
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div className="relative overflow-hidden rounded-xl bg-gray-950">
              {/* A new element per source, so switching to the webcam really unloads the file */}
              <video
                key={source}
                ref={videoRef}
                autoPlay
                playsInline
                muted
                loop={source === "file" && loop}
                controls={source === "file" && !!file}
                src={source === "file" ? file?.url : undefined}
                onLoadedData={source === "file" ? () => setIsFileReady(true) : undefined}
                onError={
                  source === "file"
                    ? () =>
                        setFileError(
                          "This video cannot be played in this browser. Try an .mp4 (H.264) or .webm file.",
                        )
                    : undefined
                }
                onPause={source === "file" ? pause : undefined}
                onPlay={source === "file" ? resume : undefined}
                aria-label={source === "file" ? (file?.name ?? "Video") : "Camera"}
                className="aspect-video w-full bg-gray-950 object-contain"
              />
              {source === "webcam" && !isCameraReady && !cameraProblem && (
                <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-gray-950/75 text-white">
                  <Loader2 size={22} className="animate-spin" />
                  <p className="text-sm">Starting camera…</p>
                </div>
              )}
              {source === "file" && !file && (
                <div className="absolute inset-0 flex items-center justify-center px-4 text-center text-sm text-gray-400">
                  Choose an .mp4, .webm or .mov video to run your pipeline on.
                </div>
              )}
            </div>

            <div className="relative overflow-hidden rounded-xl bg-gray-950">
              {processedImage ? (
                <img
                  ref={processedRef}
                  src={processedImage}
                  alt="Processed frame"
                  onLoad={(event) => recorder.drawFrame(event.currentTarget)}
                  className="aspect-video w-full object-contain"
                />
              ) : (
                <div className="flex aspect-video w-full items-center justify-center px-4 text-center text-sm text-gray-400">
                  {status === "connecting"
                    ? "Connecting…"
                    : "Press Start to run your pipeline on the video."}
                </div>
              )}
              {(status === "live" || status === "paused") && (
                <span className="absolute right-2 top-2 rounded-md bg-black/60 px-2 py-1 text-right text-xs font-medium text-white">
                  {status === "paused"
                    ? "Paused"
                    : `${fps} FPS${latencyMs !== null ? ` · ${Math.round(latencyMs)} ms` : ""}`}
                  <span className="block font-normal text-white/70">
                    {framesProcessed} frames
                    {averageLatencyMs !== null && ` · avg ${Math.round(averageLatencyMs)} ms`}
                  </span>
                </span>
              )}
              {recorder.isRecording && (
                <span className="absolute left-2 top-2 inline-flex items-center gap-1 rounded-md bg-red-600 px-2 py-1 text-xs font-semibold text-white">
                  <Circle size={8} className="fill-current" />
                  REC
                </span>
              )}
            </div>
          </div>

          {(cameraProblem ?? fileError ?? error) && (
            <div
              role="alert"
              className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {cameraProblem ?? fileError ?? error}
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

          <div className="flex items-center justify-between gap-2">
            <div>
              {recordingSupported && (
                <button
                  type="button"
                  onClick={toggleRecording}
                  disabled={!canRecord && !recorder.isRecording}
                  className={outlineButton}
                >
                  <Circle size={12} className="fill-red-500 text-red-500" />
                  {recorder.isRecording ? "Stop recording" : "Record"}
                </button>
              )}
            </div>

            <div className="flex gap-2">
              {status === "live" && (
                <button type="button" onClick={handlePause} className={outlineButton}>
                  <Pause size={14} />
                  Pause
                </button>
              )}
              {status === "paused" && (
                <button type="button" onClick={handleResume} className={outlineButton}>
                  <Play size={14} />
                  Resume
                </button>
              )}
              {isActive ? (
                <button type="button" onClick={stopStreaming} className={outlineButton}>
                  <Square size={14} />
                  Stop
                </button>
              ) : (
                <button
                  type="button"
                  onClick={handleStart}
                  disabled={!isSourceReady || !!cameraProblem || !!fileError}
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
    </div>
  );
}
