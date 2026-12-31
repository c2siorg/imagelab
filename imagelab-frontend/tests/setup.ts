// Keep the test suite hermetic: libraries such as Blockly default to fetching
// media/sounds from https://blockly-demo.appspot.com, which produces unhandled
// rejections and CI flakiness when the network is unavailable. Fail fast on any
// external request; tests that intentionally exercise fetch should stub it.
const realFetch = globalThis.fetch;

function isLocalUrl(url: URL): boolean {
  return (
    url.protocol === "data:" ||
    url.protocol === "blob:" ||
    url.hostname === "localhost" ||
    url.hostname === "127.0.0.1" ||
    url.hostname === "::1" ||
    url.hostname === "[::1]"
  );
}

if (typeof realFetch === "function") {
  globalThis.fetch = ((input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const raw = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    let url: URL;
    try {
      url = new URL(raw, globalThis.location?.href ?? "http://localhost/");
    } catch {
      throw new Error(`Blocked external network request in tests: ${raw}`);
    }
    if (!isLocalUrl(url)) {
      throw new Error(
        `Blocked external network request in tests: ${url.href}. ` +
          "Stub fetch or configure local media (e.g. sounds: false for Blockly.inject).",
      );
    }
    return realFetch(input, init);
  }) as typeof fetch;
}
