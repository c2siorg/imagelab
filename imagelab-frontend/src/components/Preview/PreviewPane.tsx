import { useEffect, useRef, useState } from "react";
import type * as Blockly from "blockly";
import {
  Camera,
  Check,
  Copy,
  Crop,
  Crosshair,
  Download,
  Image,
  ImageDown,
  SplitSquareHorizontal,
  Timer,
  Trash2,
  Upload,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { usePipelineStore } from "../../store/pipelineStore";
import { blobToBase64, getImageFormatFromMimeType } from "../../utils/imageData";
import { exportImageWithFormat, type ExportImageFormat } from "../../utils/download";
import CanvasRoiAnnotator from "./CanvasRoiAnnotator";
import ImageComparisonModal from "./ImageComparisonModal";
import ImageComparisonSlider from "./ImageComparisonSlider";
import ImageDisplay from "./ImageDisplay";
import PixelInspectorOverlay from "./PixelInspectorOverlay";

function ZoomControls({
  disabled,
  onZoomIn,
  onZoomOut,
}: {
  disabled: boolean;
  onZoomIn: () => void;
  onZoomOut: () => void;
}) {
  return (
    <div className="flex justify-center gap-1 p-1.5 border-t border-gray-200 dark:border-gray-700">
      <button
        onClick={onZoomIn}
        disabled={disabled}
        className="flex items-center justify-center p-1.5 border border-gray-300 dark:border-gray-600 rounded-md text-gray-600 dark:text-gray-300 cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        title="Zoom In"
      >
        <ZoomIn size={14} />
      </button>
      <button
        onClick={onZoomOut}
        disabled={disabled}
        className="flex items-center justify-center p-1.5 border border-gray-300 dark:border-gray-600 rounded-md text-gray-600 dark:text-gray-300 cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        title="Zoom Out"
      >
        <ZoomOut size={14} />
      </button>
    </div>
  );
}

function getStepLabel(operatorType: string): string {
  const underscoreIndex = operatorType.indexOf("_");
  return underscoreIndex !== -1 ? operatorType.slice(underscoreIndex + 1) : operatorType;
}

export interface PreviewPaneProps {
  workspace?: Blockly.WorkspaceSvg | null;
}

export default function PreviewPane({ workspace = null }: PreviewPaneProps) {
  const {
    originalImage,
    imageFormat,
    processedImage,
    activeStepImage,
    activeStepImageFormat,
    activeStepIndex,
    isInspectingStep,
    error,
    errorStep,
    clearImage,
    timings,
    isReadOnly,
    setOriginalImage,
    openCameraModal,
  } = usePipelineStore();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [isRoiActive, setIsRoiActive] = useState<boolean>(false);
  const [isCompareActive, setIsCompareActive] = useState<boolean>(false);
  const [isComparisonModalOpen, setIsComparisonModalOpen] = useState<boolean>(false);
  const [isInspectorActive, setIsInspectorActive] = useState<boolean>(false);
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "error">("idle");
  const copyTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const isClipboardSupported =
    typeof navigator !== "undefined" &&
    Boolean(navigator.clipboard?.write) &&
    typeof ClipboardItem !== "undefined";

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) {
        clearTimeout(copyTimerRef.current);
      }
    };
  }, []);

  const [isExportMenuOpen, setIsExportMenuOpen] = useState<boolean>(false);
  const [exportFormat, setExportFormat] = useState<ExportImageFormat>("png");
  const [exportQuality, setExportQuality] = useState<number>(90);
  const [exportError, setExportError] = useState<string | null>(null);
  const exportMenuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!isExportMenuOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setIsExportMenuOpen(false);
        setExportError(null);
      }
    };
    const handlePointerDown = (e: MouseEvent) => {
      if (exportMenuRef.current && !exportMenuRef.current.contains(e.target as Node)) {
        setIsExportMenuOpen(false);
        setExportError(null);
      }
    };
    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("mousedown", handlePointerDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handlePointerDown);
    };
  }, [isExportMenuOpen]);

  const [originalZoom, setOriginalZoom] = useState<number | null>(null);
  const [processedZoom, setProcessedZoom] = useState<number | null>(null);

  const originalContainerRef = useRef<HTMLDivElement | null>(null);
  const originalImageRef = useRef<HTMLImageElement | null>(null);
  const processedContainerRef = useRef<HTMLDivElement | null>(null);
  const processedImageRef = useRef<HTMLImageElement | null>(null);

  const zoomIn = (setter: React.Dispatch<React.SetStateAction<number | null>>) => () =>
    setter((prev) => Math.min((prev ?? 300) + 100, 2500));
  const zoomOut = (setter: React.Dispatch<React.SetStateAction<number | null>>) => () =>
    setter((prev) => Math.max((prev ?? 300) - 100, 100));

  const scheduleCopyReset = () => {
    if (copyTimerRef.current) {
      clearTimeout(copyTimerRef.current);
    }
    copyTimerRef.current = setTimeout(() => {
      setCopyStatus("idle");
      copyTimerRef.current = null;
    }, 2000);
  };

  const makePngBlob = async (): Promise<Blob> => {
    const response = await fetch(processedSrc);
    const blob = await response.blob();
    if (blob.type === "image/png") {
      return blob;
    }
    const bitmap = await createImageBitmap(blob);
    try {
      const canvas = document.createElement("canvas");
      canvas.width = bitmap.width;
      canvas.height = bitmap.height;
      const ctx = canvas.getContext("2d");
      if (!ctx) {
        throw new Error("2D canvas context unavailable");
      }
      ctx.drawImage(bitmap, 0, 0);
      const pngBlob = await new Promise<Blob | null>((resolve) =>
        canvas.toBlob(resolve, "image/png"),
      );
      if (!pngBlob) {
        throw new Error("Failed to encode image as PNG");
      }
      return pngBlob;
    } finally {
      bitmap.close();
    }
  };

  const handleCopyProcessed = async () => {
    if (!targetImage || !isClipboardSupported) {
      setCopyStatus("error");
      scheduleCopyReset();
      return;
    }
    try {
      await navigator.clipboard.write([new ClipboardItem({ "image/png": makePngBlob() })]);
      setCopyStatus("copied");
      scheduleCopyReset();
    } catch (err) {
      console.error("Failed to copy processed image to clipboard", err);
      setCopyStatus("error");
      scheduleCopyReset();
    }
  };

  const handleFileUpload: React.ChangeEventHandler<HTMLInputElement> = (event) => {
    const file = event.target.files?.[0];
    if (!file) return;

    blobToBase64(file)
      .then((base64) => {
        if (base64) setOriginalImage(base64, getImageFormatFromMimeType(file.type), file.name);
      })
      .catch(() => console.error("Failed to read image file"));
    event.target.value = "";
  };

  const handleCameraOpen = () => {
    openCameraModal(({ image, format, label }) => {
      setOriginalImage(image, format, label);
    });
  };

  const originalSrc = originalImage ? `data:image/${imageFormat};base64,${originalImage}` : "";
  const targetImage = isInspectingStep && activeStepImage ? activeStepImage : processedImage;
  const targetFormat =
    (isInspectingStep && activeStepImage ? activeStepImageFormat : imageFormat) || imageFormat;
  const processedSrc = targetImage ? `data:image/${targetFormat};base64,${targetImage}` : "";
  const processedLabel =
    isInspectingStep && activeStepIndex !== null ? `Step ${activeStepIndex}` : "Processed";

  return (
    <div className="w-80 h-full flex flex-col gap-2 flex-shrink-0">
      {/* Original Image Card — Top Half */}
      <div className="flex-1 flex flex-col min-h-0 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xs overflow-hidden">
        <div className="px-3 py-2 bg-slate-50/80 dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-slate-400 dark:bg-slate-500" />
          <Image size={13} className="text-slate-500 dark:text-slate-400" />
          <h2 className="text-[11px] font-bold text-slate-600 dark:text-slate-300 uppercase tracking-wider">
            Original
          </h2>
          <div className="ml-auto flex items-center gap-1">
            <button
              type="button"
              onClick={() => setIsRoiActive((prev) => !prev)}
              disabled={!originalImage}
              className={`p-1 rounded cursor-pointer transition-colors ${
                isRoiActive
                  ? "bg-indigo-50 dark:bg-indigo-900/40 text-indigo-600 dark:text-indigo-400 ring-1 ring-indigo-500/30"
                  : "hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
              } disabled:opacity-40 disabled:cursor-not-allowed`}
              title="Interactive Canvas ROI Selection"
              aria-label="Interactive Canvas ROI Selection"
            >
              <Crop size={14} />
            </button>
            {isReadOnly && (
              <>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={handleFileUpload}
                  aria-label="Upload image file"
                />
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="p-1 rounded hover:bg-indigo-50 dark:hover:bg-indigo-900/30 text-gray-400 hover:text-indigo-500 transition-colors"
                  title="Upload image"
                  aria-label="Upload image"
                >
                  <Upload size={14} />
                </button>
                <button
                  type="button"
                  onClick={handleCameraOpen}
                  className="p-1 rounded hover:bg-indigo-50 dark:hover:bg-indigo-900/30 text-gray-400 hover:text-indigo-500 transition-colors"
                  title="Capture image"
                  aria-label="Capture image"
                >
                  <Camera size={14} />
                </button>
              </>
            )}
            {originalImage && (
              <button
                type="button"
                onClick={clearImage}
                className="p-1 rounded cursor-pointer hover:bg-red-50 dark:hover:bg-red-900/30 text-gray-400 hover:text-red-500 transition-colors"
                title="Remove image"
                aria-label="Remove image"
              >
                <Trash2 size={14} />
              </button>
            )}
          </div>
        </div>

        <div
          ref={originalContainerRef}
          className="flex-1 relative flex items-center justify-center p-4 bg-[radial-gradient(#cbd5e1_1px,transparent_1px)] dark:bg-[radial-gradient(#334155_1px,transparent_1px)] [background-size:16px_16px] bg-slate-50 dark:bg-slate-950 overflow-hidden"
        >
          {originalImage ? (
            isRoiActive ? (
              <CanvasRoiAnnotator
                imageSrc={originalSrc}
                workspace={workspace}
                readOnly={isReadOnly}
                onClose={() => setIsRoiActive(false)}
              />
            ) : (
              <ImageDisplay
                imageRef={originalImageRef}
                image={originalImage}
                format={imageFormat}
                zoomWidth={originalZoom}
                alt="Original"
              >
                <PixelInspectorOverlay
                  imageRef={originalImageRef}
                  containerRef={originalContainerRef}
                  active={isInspectorActive}
                  imageSrc={originalSrc}
                />
              </ImageDisplay>
            )
          ) : (
            <div className="flex max-w-[230px] flex-col items-center rounded-xl border border-dashed border-slate-300 dark:border-slate-700 bg-white/80 dark:bg-slate-900/70 px-4 py-5 text-center backdrop-blur-xs">
              <div className="mb-2.5 flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
                <Upload size={18} />
              </div>
              <p className="mb-1 text-xs font-semibold text-slate-700 dark:text-slate-200">
                No input image loaded
              </p>
              <p className="text-[11px] leading-relaxed text-slate-500 dark:text-slate-400">
                Use the <span className="font-medium">Read image</span> block to upload a file or
                capture from camera.
              </p>
            </div>
          )}
        </div>

        <ZoomControls
          disabled={!originalImage}
          onZoomIn={zoomIn(setOriginalZoom)}
          onZoomOut={zoomOut(setOriginalZoom)}
        />
      </div>

      {/* Processed Image Card — Bottom Half */}
      <div className="flex-1 flex flex-col min-h-0 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xs overflow-hidden">
        <div className="flex items-center justify-between px-3 py-2 bg-slate-50/80 dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-indigo-500" />
            <ImageDown size={13} className="text-indigo-500 dark:text-indigo-400" />
            <h2 className="text-[11px] font-bold text-slate-600 dark:text-slate-300 uppercase tracking-wider">
              {processedLabel}
            </h2>
            {timings && !error && (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-green-50 dark:bg-green-900/30 border border-green-200 dark:border-green-800 text-[11px] font-medium text-green-700 dark:text-green-400 ml-1 mt-[-1px]">
                <Timer size={10} className="text-green-600 dark:text-green-400" />
                {timings.total_ms.toFixed(1)} ms
              </span>
            )}
            {timings && error && (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-50 dark:bg-amber-900/30 border border-amber-200 dark:border-amber-800 text-[11px] font-medium text-amber-700 dark:text-amber-400 ml-1 mt-[-1px]">
                <Timer size={10} className="text-amber-600 dark:text-amber-400" />
                {timings.total_ms.toFixed(1)} ms (partial)
              </span>
            )}
          </div>

          <div ref={exportMenuRef} className="relative flex items-center gap-1">
            <button
              type="button"
              onClick={() => {
                setExportError(null);
                setIsExportMenuOpen((prev) => !prev);
              }}
              disabled={!targetImage}
              aria-expanded={isExportMenuOpen}
              className={`p-1 rounded cursor-pointer transition-colors ${
                isExportMenuOpen
                  ? "bg-indigo-50 dark:bg-indigo-900/40 text-indigo-600 dark:text-indigo-400 ring-1 ring-indigo-500/30"
                  : "hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
              } disabled:opacity-40 disabled:cursor-not-allowed`}
              title="Download Processed Image (PNG / JPEG / WebP)"
              aria-label="Download Processed Image (PNG / JPEG / WebP)"
            >
              <Download size={14} />
            </button>
            {isExportMenuOpen && targetImage && (
              <div className="absolute right-0 top-full mt-1 z-30 w-52 rounded-lg border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 shadow-lg p-2.5 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-gray-700 dark:text-gray-200">
                    Export Format
                  </span>
                  <select
                    value={exportFormat}
                    onChange={(e) => {
                      setExportError(null);
                      setExportFormat(e.target.value as ExportImageFormat);
                    }}
                    aria-label="Export format"
                    className="rounded border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 px-1.5 py-0.5 text-xs text-gray-800 dark:text-gray-100"
                  >
                    <option value="png">PNG</option>
                    <option value="jpeg">JPEG</option>
                    <option value="webp">WebP</option>
                  </select>
                </div>
                {exportFormat !== "png" && (
                  <div className="space-y-1">
                    <div className="flex justify-between text-gray-600 dark:text-gray-300">
                      <span>Quality</span>
                      <span className="font-mono">{exportQuality}%</span>
                    </div>
                    <input
                      type="range"
                      min={10}
                      max={100}
                      step={5}
                      value={exportQuality}
                      onChange={(e) => setExportQuality(Number(e.target.value))}
                      aria-label="Export quality"
                      className="w-full accent-indigo-600"
                    />
                  </div>
                )}
                {exportError && (
                  <p className="text-[11px] text-red-600 dark:text-red-400">{exportError}</p>
                )}
                <button
                  type="button"
                  onClick={async () => {
                    setExportError(null);
                    try {
                      await exportImageWithFormat(processedSrc, exportFormat, exportQuality);
                      setIsExportMenuOpen(false);
                    } catch (err) {
                      setExportError(err instanceof Error ? err.message : "Export failed");
                    }
                  }}
                  className="w-full py-1 rounded bg-indigo-600 hover:bg-indigo-700 text-white font-medium cursor-pointer transition-colors"
                >
                  Download .{exportFormat === "jpeg" ? "jpg" : exportFormat}
                </button>
              </div>
            )}
            <button
              type="button"
              onClick={() => setIsCompareActive((prev) => !prev)}
              disabled={!originalImage || !targetImage}
              className={`p-1 rounded cursor-pointer transition-colors ${
                isCompareActive
                  ? "bg-indigo-50 dark:bg-indigo-900/40 text-indigo-600 dark:text-indigo-400 ring-1 ring-indigo-500/30"
                  : "hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
              } disabled:opacity-40 disabled:cursor-not-allowed`}
              title="Inline Before/After Split Comparison & Difference Heatmap"
              aria-label="Inline Before/After Split Comparison & Difference Heatmap"
            >
              <SplitSquareHorizontal size={14} />
            </button>
            <button
              type="button"
              onClick={handleCopyProcessed}
              disabled={!targetImage || !isClipboardSupported}
              className={`p-1 rounded cursor-pointer transition-colors ${
                copyStatus === "copied"
                  ? "bg-green-50 dark:bg-green-900/40 text-green-600 dark:text-green-400"
                  : copyStatus === "error"
                    ? "bg-red-50 dark:bg-red-900/40 text-red-600 dark:text-red-400"
                    : "hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
              } disabled:opacity-40 disabled:cursor-not-allowed`}
              title={
                !isClipboardSupported
                  ? "Clipboard image copy is not supported in this browser"
                  : copyStatus === "copied"
                    ? "Copied!"
                    : copyStatus === "error"
                      ? "Copy failed"
                      : "Copy Processed Image to Clipboard"
              }
              aria-label={
                copyStatus === "copied"
                  ? "Copied!"
                  : copyStatus === "error"
                    ? "Copy failed"
                    : "Copy Processed Image to Clipboard"
              }
            >
              {copyStatus === "copied" ? <Check size={14} /> : <Copy size={14} />}
            </button>
            <button
              type="button"
              onClick={() => setIsInspectorActive((prev) => !prev)}
              disabled={!targetImage}
              className={`p-1 rounded cursor-pointer transition-colors ${
                isInspectorActive
                  ? "bg-indigo-50 dark:bg-indigo-900/40 text-indigo-600 dark:text-indigo-400 ring-1 ring-indigo-500/30"
                  : "hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
              } disabled:opacity-40 disabled:cursor-not-allowed`}
              title="Pixel Inspector & 5x5 Neighborhood Grid"
              aria-label="Pixel Inspector & 5x5 Neighborhood Grid"
            >
              <Crosshair size={14} />
            </button>
          </div>
        </div>

        <div
          ref={processedContainerRef}
          className="flex-1 relative flex items-center justify-center p-4 bg-[radial-gradient(#cbd5e1_1px,transparent_1px)] dark:bg-[radial-gradient(#334155_1px,transparent_1px)] [background-size:16px_16px] bg-slate-50 dark:bg-slate-950 overflow-hidden"
        >
          {targetImage ? (
            isCompareActive && originalSrc ? (
              <ImageComparisonSlider
                originalSrc={originalSrc}
                processedSrc={processedSrc}
                originalLabel="Original"
                processedLabel={processedLabel}
                onExpand={() => setIsComparisonModalOpen(true)}
                onClose={() => setIsCompareActive(false)}
              />
            ) : (
              <ImageDisplay
                imageRef={processedImageRef}
                image={targetImage}
                format={targetFormat}
                zoomWidth={processedZoom}
                alt={processedLabel}
              >
                <PixelInspectorOverlay
                  imageRef={processedImageRef}
                  containerRef={processedContainerRef}
                  active={isInspectorActive}
                  imageSrc={processedSrc}
                />
              </ImageDisplay>
            )
          ) : (
            <div className="flex max-w-[230px] flex-col items-center rounded-xl border border-dashed border-slate-300 dark:border-slate-700 bg-white/80 dark:bg-slate-900/70 px-4 py-5 text-center backdrop-blur-xs">
              <div className="mb-2.5 flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">
                <ImageDown size={18} />
              </div>
              <p className="mb-1 text-xs font-semibold text-slate-700 dark:text-slate-200">
                Waiting for output
              </p>
              <p className="text-[11px] leading-relaxed text-slate-500 dark:text-slate-400">
                {originalImage
                  ? "Click Run Pipeline to preview the processed image."
                  : "Load an image and click Run Pipeline to see results."}
              </p>
            </div>
          )}
        </div>

        {error && (
          <div className="px-3 py-2 bg-red-50 dark:bg-red-900/30 border-t border-red-200 dark:border-red-800">
            <p className="text-xs text-red-600 dark:text-red-400 font-semibold mb-0.5">
              {errorStep !== null ? `Error in Step ${errorStep}` : "Pipeline Error"}
            </p>
            <p className="text-xs text-red-600 dark:text-red-400">{error}</p>
          </div>
        )}

        {timings && timings.steps.length > 0 && (
          <div className="px-3 py-2 bg-white dark:bg-gray-800 border-t border-gray-200 dark:border-gray-700">
            <details className="group">
              <summary className="text-[10px] uppercase font-semibold text-gray-500 dark:text-gray-400 hover:text-indigo-600 dark:hover:text-indigo-400 cursor-pointer select-none">
                Step Timings
              </summary>
              <div className="mt-1.5 space-y-1">
                {(() => {
                  const maxMs = timings.steps.reduce((max, s) => Math.max(max, s.duration_ms), 0);
                  return timings.steps.map((t) => {
                    const label = getStepLabel(t.operator_type);
                    const barWidth = maxMs > 0 ? (t.duration_ms / maxMs) * 100 : 0;
                    return (
                      <div
                        key={t.step}
                        className="flex items-center gap-2 text-[11px] text-gray-500 dark:text-gray-400"
                      >
                        <span className="w-4 text-right text-gray-400 dark:text-gray-500 flex-shrink-0">
                          {t.step}.
                        </span>
                        <span className="truncate flex-1 pr-1" title={t.operator_type}>
                          {label}
                        </span>
                        <div className="w-16 h-1.5 bg-gray-100 dark:bg-gray-700 rounded-full flex-shrink-0">
                          <div
                            className="h-full bg-indigo-400 rounded-full"
                            style={{ width: `${barWidth}%` }}
                          />
                        </div>
                        <span className="flex-shrink-0 text-gray-600 dark:text-gray-300 w-14 text-right">
                          {t.duration_ms.toFixed(1)} ms
                        </span>
                      </div>
                    );
                  });
                })()}
              </div>
            </details>
          </div>
        )}

        <ZoomControls
          disabled={!targetImage}
          onZoomIn={zoomIn(setProcessedZoom)}
          onZoomOut={zoomOut(setProcessedZoom)}
        />
      </div>

      {isComparisonModalOpen && originalSrc && processedSrc && (
        <ImageComparisonModal
          isOpen={isComparisonModalOpen}
          onClose={() => setIsComparisonModalOpen(false)}
          originalSrc={originalSrc}
          processedSrc={processedSrc}
          originalLabel="Original"
          processedLabel={processedLabel}
        />
      )}
    </div>
  );
}
