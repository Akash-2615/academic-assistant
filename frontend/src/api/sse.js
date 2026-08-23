/**
 * Streams a pattern run from the backend. The backend responds with
 * Server-Sent Events over a POST request (native EventSource can't send a
 * POST body), so this reads the response stream manually and parses out
 * each `data: {...}\n\n` frame as it arrives.
 */

/** Ensures provider + model are always sent — empty model would silently fall back server-side. */
export function buildRunBody(body) {
  const provider = body?.provider;
  const model = typeof body?.model === "string" ? body.model.trim() : "";
  if (!provider) throw new Error("No provider selected.");
  if (!model) {
    throw new Error("No model selected — pick one from the Model dropdown above.");
  }
  return { ...body, provider, model };
}

export async function streamPattern(path, body, onEvent) {
  const payload = buildRunBody(body);
  const res = await fetch(`/api${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!res.ok || !res.body) {
    const text = await res.text().catch(() => "");
    throw new Error(text || `Request failed with status ${res.status}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let sepIndex;
    while ((sepIndex = buffer.indexOf("\n\n")) !== -1) {
      const rawEvent = buffer.slice(0, sepIndex);
      buffer = buffer.slice(sepIndex + 2);
      const line = rawEvent.split("\n").find((l) => l.startsWith("data: "));
      if (line) {
        try {
          onEvent(JSON.parse(line.slice(6)));
        } catch {
          // ignore a malformed/partial chunk
        }
      }
    }
  }
}
