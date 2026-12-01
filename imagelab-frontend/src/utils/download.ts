/** Saves `url` (a data: or blob: URL) as `filename` through a temporary link click. */
export function downloadHref(url: string, filename: string): void {
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
}
