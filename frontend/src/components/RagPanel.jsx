import React from "react";
import { Database } from "lucide-react";
import { DiagramNode } from "./ui.jsx";
import { LibraryScopeBar } from "./LibraryPanel.jsx";
import SuggestedQuestions from "./SuggestedQuestions.jsx";

/**
 * The agentic-RAG lane, shared by every pattern tab.
 *
 * Backend `rag_*` events map to the visible steps of the retrieval subgraph, so
 * a student can watch the agent decide whether to retrieve, rewrite the query,
 * grade what came back, retry once when the passages are weak, and finally
 * either ground the answer or fall back to general knowledge.
 */
const LANE = [
  { node: "rag_decide", label: "decide retrieval" },
  { node: "rag_rewrite", label: "rewrite query" },
  { node: "rag_retrieve", label: "retrieve" },
  { node: "rag_grade", label: "grade relevance" },
  { node: "rag_rewrite_retry", label: "retry: broaden query" },
  { node: "rag_ground", label: "ground / fallback" },
];

/** Collects RAG state out of the flat event map a pattern tab already keeps. */
export function ragViewOf(nodes) {
  const ground = nodes.rag_ground;
  const retrieve = nodes.rag_retrieve;
  const hits = ground?.meta?.hits || retrieve?.meta?.hits || [];
  return {
    active: LANE.some((step) => nodes[step.node]),
    mode: ground?.meta?.mode,
    retried: Boolean(nodes.rag_rewrite_retry),
    hits,
  };
}

export function SourceNote({ mode, hits = [], retried = false }) {
  if (!mode) return null;
  const grounded = mode === "rag";
  return (
    <div className={`source-note ${grounded ? "grounded" : "general"}`}>
      <Database size={13} />
      <span>
        {grounded
          ? `Answered from your documents — ${hits.length} retrieved passage${
              hits.length === 1 ? "" : "s"
            }`
          : "Answered from general knowledge — no relevant passages in the library"}
        {retried ? " (after one broadened retry)" : ""}
      </span>
    </div>
  );
}

function RagLane({ nodes }) {
  const steps = LANE.filter((step) => nodes[step.node]);
  if (!steps.length) return null;
  return (
    <div className="phase-block">
      <div className="phase-label">Agentic RAG</div>
      <div className="branch-lanes">
        {steps.map((step) => (
          <DiagramNode
            key={step.node}
            label={step.label}
            sub={nodes[step.node]?.output}
            status={nodes[step.node]?.status || "idle"}
          />
        ))}
      </div>
    </div>
  );
}

function Passages({ hits }) {
  if (!hits.length) return null;
  return (
    <details className="rag-hits">
      <summary>Retrieved passages ({hits.length})</summary>
      {hits.map((h, i) => (
        <div key={`${h.doc_id}-${h.chunk_index}-${i}`} className="rag-hit">
          <div className="rag-hit-meta">
            {(h.folder ? `${h.folder}/` : "") + h.filename}
            {typeof h.score === "number" ? ` · similarity ${h.score.toFixed(2)}` : ""}
          </div>
          <div className="rag-hit-text">{h.text}</div>
        </div>
      ))}
    </details>
  );
}

/**
 * Drop-in RAG block for a pattern tab: the library scope controls and suggested
 * questions above the input, and (once a run starts) the live retrieval lane
 * plus its passages.
 */
export default function RagPanel({
  nodes = {},
  useRag = true,
  onUseRagChange,
  selectedDocIds,
  libraryStats,
  onOpenLibrary,
  libraryKey = 0,
  onPickQuestion,
  pattern = "auto",
  controlsOnly = false,
  laneOnly = false,
}) {
  const view = ragViewOf(nodes);

  return (
    <>
      {!laneOnly && (
        <>
          <LibraryScopeBar
            stats={libraryStats}
            selectedIds={selectedDocIds || new Set()}
            onOpenLibrary={onOpenLibrary}
            useRag={useRag}
            onUseRagChange={onUseRagChange}
          />
          {onPickQuestion && (
            <SuggestedQuestions
              pattern={pattern}
              selectedDocIds={selectedDocIds}
              libraryStats={libraryStats}
              refreshKey={libraryKey}
              onPick={onPickQuestion}
            />
          )}
        </>
      )}
      {!controlsOnly && view.active && (
        <>
          <div className="diagram diagram-vertical rag-diagram">
            <RagLane nodes={nodes} />
          </div>
          <SourceNote mode={view.mode} hits={view.hits} retried={view.retried} />
          <Passages hits={view.hits} />
        </>
      )}
    </>
  );
}
