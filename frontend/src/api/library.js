/** Document library + RAG API helpers. */

export async function fetchLibraryTree() {
  const res = await fetch("/api/library/tree");
  if (!res.ok) throw new Error("Could not load the document library.");
  return res.json();
}

export async function fetchLibraryStats() {
  const res = await fetch("/api/library/stats");
  if (!res.ok) throw new Error("Could not load library stats.");
  return res.json();
}

export async function uploadToLibrary(file, folder = "") {
  const body = new FormData();
  body.append("file", file);
  body.append("folder", folder || "");
  const res = await fetch("/api/library/upload", { method: "POST", body });
  const data = await res.json();
  if (data.error) throw new Error(data.error);
  return data;
}

export async function deleteLibraryDoc(docId) {
  const res = await fetch(`/api/library/docs/${encodeURIComponent(docId)}`, { method: "DELETE" });
  const data = await res.json();
  if (data.error) throw new Error(data.error);
  return data;
}

/** Live Qdrant collection config, for the Vector DB view. */
export async function fetchCollection() {
  const res = await fetch("/api/library/collection");
  if (!res.ok) throw new Error("Could not read the vector collection.");
  return res.json();
}

/** The rows actually stored in Qdrant, with a preview of each embedding. */
export async function fetchPoints(limit = 50) {
  const res = await fetch(`/api/library/points?limit=${encodeURIComponent(limit)}`);
  if (!res.ok) throw new Error("Could not read vectors from the collection.");
  return res.json();
}

/**
 * Starter questions derived from the uploaded documents, each paired with the
 * passage retrieval returns for it. Scoped to selected files when given.
 */
export async function fetchSuggestions(docIds = [], limit = 5, pattern = "auto") {
  const params = new URLSearchParams({ limit: String(limit), pattern });
  if (docIds.length) params.set("doc_ids", docIds.join(","));
  const res = await fetch(`/api/library/suggestions?${params}`);
  if (!res.ok) throw new Error("Could not build suggested questions.");
  return res.json();
}

/** Runs a similarity search directly, without running a workflow. */
export async function probeLibrary(query, topK = 5) {
  const res = await fetch("/api/library/retrieve", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, top_k: topK }),
  });
  if (!res.ok) throw new Error("Similarity search failed.");
  return res.json();
}

export async function deleteLibraryFolder(folder) {
  const res = await fetch(`/api/library/folders?folder=${encodeURIComponent(folder)}`, {
    method: "DELETE",
  });
  const data = await res.json();
  if (data.error) throw new Error(data.error);
  return data;
}
