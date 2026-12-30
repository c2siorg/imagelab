import { useCallback, useEffect, useRef, useState } from "react";
import { downloadHref } from "../utils/download";

export const RECORDING_MIME_TYPE = "video/webm";
const RECORDING_FPS = 30;

/** True when this browser can record a canvas as a WebM video. */
export function isRecordingSupported(): boolean {
  return (
    typeof MediaRecorder !== "undefined" &&
    typeof HTMLCanvasElement !== "undefined" &&
    typeof HTMLCanvasElement.prototype.captureStream === "function" &&
    MediaRecorder.isTypeSupported(RECORDING_MIME_TYPE)
  );
}

export function recordingFileName(date = new Date()): string {
  return `imagelab-live-${date.toISOString().replace(/[:.]/g, "-")}.webm`;
}

/**
 * Records the processed frames into a WebM video. Each frame is drawn onto a canvas
 * whose stream feeds a MediaRecorder; stopping the recording downloads the video.
 */
export function useFrameRecorder() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const [isRecording, setIsRecording] = useState(false);

  /** Copies one processed frame (an <img> that has loaded) onto the recording canvas. */
  const drawFrame = useCallback((image: HTMLImageElement) => {
    const canvas = canvasRef.current;
    if (!recorderRef.current || !canvas) return;
    if (canvas.width !== image.naturalWidth) canvas.width = image.naturalWidth;
    if (canvas.height !== image.naturalHeight) canvas.height = image.naturalHeight;
    canvas.getContext("2d")?.drawImage(image, 0, 0);
  }, []);

  /** Starts recording, sized to the frame that is shown right now. */
  const start = useCallback(
    (firstFrame: HTMLImageElement) => {
      if (recorderRef.current) return;
      const canvas = document.createElement("canvas");
      canvasRef.current = canvas;

      const chunks: Blob[] = [];
      const recorder = new MediaRecorder(canvas.captureStream(RECORDING_FPS), {
        mimeType: RECORDING_MIME_TYPE,
      });
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunks.push(event.data);
      };
      recorder.onstop = () => {
        const url = URL.createObjectURL(new Blob(chunks, { type: RECORDING_MIME_TYPE }));
        downloadHref(url, recordingFileName());
        URL.revokeObjectURL(url);
      };
      recorderRef.current = recorder;
      drawFrame(firstFrame);
      recorder.start();
      setIsRecording(true);
    },
    [drawFrame],
  );

  /** Stops recording and downloads the video. */
  const stop = useCallback(() => {
    const recorder = recorderRef.current;
    if (!recorder) return;
    recorderRef.current = null;
    recorder.stop();
    setIsRecording(false);
  }, []);

  // Closing the modal while recording throws the recording away instead of downloading it
  useEffect(
    () => () => {
      const recorder = recorderRef.current;
      if (!recorder) return;
      recorderRef.current = null;
      recorder.onstop = null;
      recorder.stop();
    },
    [],
  );

  return { isRecording, start, stop, drawFrame };
}
