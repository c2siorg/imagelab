export const API_URL = import.meta.env.VITE_API_URL || "http://localhost:4100";

/** Turns a FastAPI `detail` (a string, or a 422's list of errors) into a message. */
export function formatApiError(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail || fallback;
  if (Array.isArray(detail)) {
    return detail
      .map((e) => (typeof e === "object" && e && "msg" in e ? String(e.msg) : String(e)))
      .join("; ");
  }
  return fallback;
}
