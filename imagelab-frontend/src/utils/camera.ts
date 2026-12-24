/** Camera helpers shared by the camera capture and live video modals. */

export function getCameraErrorMessage(error: unknown): string {
  if (!(error instanceof Error)) {
    return "Unable to access the camera.";
  }

  switch (error.name) {
    case "NotAllowedError":
    case "PermissionDeniedError":
      return "Camera permission was denied. Allow access and try again.";
    case "NotFoundError":
    case "DevicesNotFoundError":
      return "No camera was found on this device.";
    case "NotReadableError":
    case "TrackStartError":
      return "The camera is already in use by another application.";
    case "OverconstrainedError":
    case "ConstraintNotSatisfiedError":
      return "The requested camera settings are not supported on this device.";
    case "AbortError":
      return "Camera startup was interrupted. Please try again.";
    case "SecurityError":
      return "Camera access is blocked in this context.";
    default:
      return error.message || "Unable to access the camera.";
  }
}

export function stopStream(stream: MediaStream | null) {
  stream?.getTracks().forEach((track) => track.stop());
}
