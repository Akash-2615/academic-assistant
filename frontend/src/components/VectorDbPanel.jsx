import React, { useCallback, useEffect, useState } from "react";
import { Boxes, Loader2, Search, RefreshCw } from "lucide-react";
import { fetchCollection, fetchPoints, probeLibrary } from "../api/library.js";

/** One embedding rendered as a row of signed bars, so magnitude and sign read at a glance. */
function VectorPreview({ values = [], dimensions }) {
  if (!values.length) return <span className="vec-empty">no vector</span>;
  const peak = Math.max(...values.map((v) => Math.abs(v)), 0.0001);
  return (
    <div className="vec-preview" title={values.join(", ")}>
      {values.map((v, i) => (
        <span key={i} className={`vec-bar ${v < 0 ? "neg" : "pos"}`}>
          <span style={{ height: `${Math.max(8, (Math.abs(v) / peak) * 100)}%` }} />
        </span>
      ))}
      <span className="vec-dims">
        {values.length} of {dimensions} dims
      </span>
    </div>
  );
}

function InfoGrid({ info }) {
  const cells = [
    ["Engine", info.engine],
    ["Mode", info.mode],
    ["Collection", info.collection],
    ["Status", info.status],
    ["Vectors stored", info.points],
    ["Dimensions", info.dimensions],
    ["Distance", info.distance],
    ["Documents", info.documents],
    ["Chunk size", info.chunk_size ? `${info.chunk_size} chars` : undefined],
    ["Chunk overlap", info.chunk_overlap ? `${info.chunk_overlap} chars` : undefined],
    ["Embedding model", info.embedding_model],
  ].filter(([, v]) => v !== undefined && v !== null && v !== "");

  return (
    <div className="vdb-grid">
      {cells.map(([label, value]) => (
        <div key={label} className="vdb-cell">
          <div className="vdb-cell-label">{label}</div>
          <div className="vdb-cell-value">{String(value)}</div>
        </div>
      ))}
    </div>
  );
}

/**
 * Vector DB inspector.
 *
 * Shows the live Qdrant collection config, the chunks actually stored in it
 * (with a preview of each embedding), and a probe box that runs a similarity
 * search on its own — so retrieval can be checked without running a workflow.
 */
export default function VectorDbPanel({ refreshKey = 0 }) {
  const [info, setInfo] = useState(null);
  const [points, setPoints] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [probing, setProbing] = useState(false);
  const [hits, setHits] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [collection, stored] = await Promise.all([fetchCollection(), fetchPoints(100)]);
      setInfo(collection);
      setPoints(stored.points || []);
      setError(collection.error || stored.error || "");
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  const probe = async () => {
    if (!query.trim()) return;
    setProbing(true);
    setError("");
    try {
      const data = await probeLibrary(query.trim(), 5);
      setHits(data.hits || []);
    } catch (e) {
      setError(e.message);
    } finally {
      setProbing(false);
    }
  };

  return (
    <div className="vdb">
      <div className="vdb-head">
        <div className="library-title">
          <Boxes size={15} />
          <span>Vector database</span>
        </div>
        <button type="button" className="lib-open-btn" onClick={load} disabled={loading}>
          {loading ? <Loader2 size={14} className="spin" /> : <RefreshCw size={14} />}
          Refresh
        </button>
      </div>

      {error && <div className="doc-error">{error}</div>}
      {info && <InfoGrid info={info} />}

      <div className="vdb-probe">
        <input
          className="library-folder-input"
          placeholder="Try a similarity search — e.g. “which layer is TCP at”"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") probe();
          }}
        />
        <button
          type="button"
          className="run-btn library-upload-btn"
          onClick={probe}
          disabled={probing || !query.trim()}
        >
          {probing ? <Loader2 size={14} className="spin" /> : <Search size={14} />}
          Search
        </button>
      </div>

      {hits && (
        <div className="vdb-hits">
          {hits.length === 0 ? (
            <div className="history-empty">No matches — the collection may be empty.</div>
          ) : (
            hits.map((h, i) => (
              <div key={`${h.doc_id}-${h.chunk_index}-${i}`} className="vdb-hit">
                <div className="vdb-hit-head">
                  <span className="vdb-hit-rank">#{i + 1}</span>
                  <span className="vdb-hit-file">
                    {(h.folder ? `${h.folder}/` : "") + h.filename}
                  </span>
                  <span className="vdb-hit-score">
                    {typeof h.score === "number" ? h.score.toFixed(4) : "—"}
                  </span>
                </div>
                <div className="vdb-score-bar">
                  <span style={{ width: `${Math.max(2, Math.min(100, (h.score || 0) * 100))}%` }} />
                </div>
                <div className="vdb-hit-text">{h.text}</div>
              </div>
            ))
          )}
        </div>
      )}

      <div className="info-section-label">Stored chunks &amp; embeddings</div>
      {loading && !points.length ? (
        <div className="history-empty">Reading the collection…</div>
      ) : points.length === 0 ? (
        <div className="history-empty">
          The collection is empty, so there is nothing to retrieve yet. Upload notes in the
          Files tab — each file is split into ~900-character chunks and every chunk becomes
          one {info?.dimensions || 384}-dimension vector here.
        </div>
      ) : (
        <div className="vdb-points">
          {points.map((p) => (
            <div key={p.id} className="vdb-point">
              <div className="vdb-point-head">
                <span className="vdb-point-file">
                  {(p.folder ? `${p.folder}/` : "") + p.filename}
                </span>
                <span className="vdb-point-chunk">chunk {(p.chunk_index ?? 0) + 1}</span>
                <span className="vdb-point-id">{p.id.slice(0, 8)}</span>
              </div>
              <VectorPreview values={p.vector_preview} dimensions={p.dimensions} />
              <div className="vdb-point-text">{p.text}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
