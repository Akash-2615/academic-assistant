import React, { useCallback, useEffect, useRef, useState } from "react";
import { CircleHelp, ChevronDown, Loader2 } from "lucide-react";
import { fetchSuggestions } from "../api/library.js";

const PATTERN_LABELS = {
  auto: "Auto-Route",
  chaining: "Prompt Chaining",
  routing: "Routing",
  sectioning: "Sectioning",
  voting: "Voting",
  orchestrator: "Orchestrator",
  evaluator: "Evaluator",
};

/**
 * Compact question-picker: an icon opens a dropdown of five general prompts
 * for the active workflow pattern, each grounded to the selected library files.
 */
export default function SuggestedQuestions({
  pattern = "auto",
  selectedDocIds,
  libraryStats,
  refreshKey = 0,
  onPick,
}) {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState(null);
  const rootRef = useRef(null);

  const docCount = libraryStats?.documents || 0;
  const scopeKey = selectedDocIds?.size ? [...selectedDocIds].sort().join(",") : "";
  const patternLabel = PATTERN_LABELS[pattern] || pattern;

  const load = useCallback(async () => {
    if (!docCount) {
      setData(null);
      return;
    }
    setLoading(true);
    setError("");
    try {
      setData(await fetchSuggestions(scopeKey ? scopeKey.split(",") : [], 5, pattern));
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [docCount, scopeKey, pattern]);

  useEffect(() => {
    if (open) load();
    setExpanded(null);
  }, [open, load, refreshKey]);

  useEffect(() => {
    if (!open) return undefined;
    const onDocClick = (e) => {
      if (rootRef.current && !rootRef.current.contains(e.target)) setOpen(false);
    };
    const onKey = (e) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDocClick);
    window.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if (!docCount) return null;

  const items = data?.suggestions || [];

  const handlePick = (question) => {
    onPick?.(question);
    setOpen(false);
  };

  return (
    <div className="suggest-picker" ref={rootRef}>
      <button
        type="button"
        className={`suggest-trigger ${open ? "open" : ""}`}
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-haspopup="listbox"
        title={`Suggested ${patternLabel} questions from your library`}
      >
        <CircleHelp size={15} />
        <span>Example questions</span>
        <ChevronDown size={13} className={`suggest-chevron ${open ? "up" : ""}`} />
      </button>

      {open && (
        <div className="suggest-menu" role="listbox" aria-label={`${patternLabel} example questions`}>
          <div className="suggest-menu-head">
            <span>{patternLabel} · 5 general prompts</span>
            {data && <span className="suggest-scope">from {data.scope}</span>}
          </div>

          {loading && (
            <div className="suggest-menu-status">
              <Loader2 size={14} className="spin" /> Loading…
            </div>
          )}

          {error && <div className="doc-error">{error}</div>}

          {!loading && !error && items.length === 0 && (
            <div className="suggest-empty">Select file(s) in the library first.</div>
          )}

          <div className="suggest-list">
            {items.map((s, i) => {
              const showPassage = expanded === i;
              return (
                <div key={`${s.doc_id}-${i}`} className={`suggest-item ${showPassage ? "open" : ""}`}>
                  <button
                    type="button"
                    className="suggest-q"
                    role="option"
                    onClick={() => handlePick(s.question)}
                  >
                    {s.question}
                  </button>
                  <div className="suggest-meta">
                    <button
                      type="button"
                      className="suggest-toggle"
                      onClick={() => setExpanded(showPassage ? null : i)}
                      aria-expanded={showPassage}
                    >
                      {showPassage ? "Hide" : "Show"} retrieved passage
                    </button>
                    <span className="suggest-src">
                      {(s.folder ? `${s.folder}/` : "") + s.filename}
                      {typeof s.score === "number" ? ` · ${s.score.toFixed(2)}` : ""}
                    </span>
                  </div>
                  {showPassage && (
                    <div className="suggest-passage">{s.passage || "No passage returned."}</div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
