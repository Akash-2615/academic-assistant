/**
 * Lightweight local run history so a student can see what they've already
 * tried across patterns/providers without re-running anything. Stored in
 * the browser only (localStorage) - nothing is sent to the backend.
 */
const KEY = "academic-assistant-history";
const MAX_ENTRIES = 25;

export function logRun({ pattern, provider, model, input, output }) {
  try {
    const existing = JSON.parse(localStorage.getItem(KEY) || "[]");
    const entry = {
      id: Date.now() + Math.random().toString(36).slice(2, 7),
      pattern,
      provider,
      model,
      input: (input || "").slice(0, 160),
      output: (output || "").slice(0, 400),
      timestamp: new Date().toISOString(),
    };
    const updated = [entry, ...existing].slice(0, MAX_ENTRIES);
    localStorage.setItem(KEY, JSON.stringify(updated));
  } catch {
    // localStorage unavailable (private browsing, etc.) - history is a
    // nice-to-have, so fail silently rather than breaking the run.
  }
}

export function getHistory() {
  try {
    return JSON.parse(localStorage.getItem(KEY) || "[]");
  } catch {
    return [];
  }
}

export function clearHistory() {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // ignore
  }
}
