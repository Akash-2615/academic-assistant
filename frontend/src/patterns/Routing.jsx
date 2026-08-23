import React, { useState, useCallback } from "react";
import { PatternHeader, DiagramNode, Connector, OutputBlock, ErrorBanner, RunButton, usageSub } from "../components/ui.jsx";
import RagPanel from "../components/RagPanel.jsx";
import { streamPattern } from "../api/sse.js";
import { logRun } from "../api/history.js";

const CATEGORIES = ["Programming", "Networking", "AI", "General"];

export default function Routing({
  provider,
  model,
  useRag = true,
  onUseRagChange,
  selectedDocIds,
  libraryStats,
  onOpenLibrary,
  libraryKey,
}) {
  const [input, setInput] = useState(
    "Why does my C++ program crash with a segmentation fault when I dereference this pointer after freeing it?"
  );
  const [nodes, setNodes] = useState({});
  const [category, setCategory] = useState("");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const run = useCallback(async () => {
    setRunning(true);
    setError("");
    setNodes({});
    setCategory("");
    let finalOutput = "";
    try {
      const body = {
        query: input,
        provider,
        model,
        use_rag: useRag,
        top_k: 5,
        doc_ids: selectedDocIds?.size ? [...selectedDocIds] : null,
      };
      await streamPattern("/routing", body, (evt) => {
        setNodes((prev) => ({ ...prev, [evt.node]: evt }));
        if (evt.meta?.category) setCategory(evt.meta.category);
        if (evt.node === "final") {
          if (evt.status === "error") setError(evt.output);
          else finalOutput = evt.output || "";
        }
      });
      if (finalOutput) logRun({ pattern: "Routing", provider, model, input, output: finalOutput });
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }, [input, provider, model, useRag, selectedDocIds]);

  return (
    <div className="panel">
      <PatternHeader
        num="02"
        title="Routing"
        tagline="A classifier inspects the query and dispatches it to a specialized downstream path."
        task="Classify query as Programming / Networking / AI / General → send to specialized prompt"
        failureMode="confident misrouting — the classifier's raw decision is logged below, separate from answer quality, per the lecture's mitigation."
      />
      <RagPanel
        controlsOnly
        useRag={useRag}
        onUseRagChange={onUseRagChange}
        selectedDocIds={selectedDocIds}
        libraryStats={libraryStats}
        onOpenLibrary={onOpenLibrary}
        libraryKey={libraryKey}
        onPickQuestion={setInput}
        pattern="routing"
      />
      <label className="field-label">Student query</label>
      <textarea rows={3} value={input} onChange={(e) => setInput(e.target.value)} />
      <RunButton onClick={run} running={running} />
      <ErrorBanner message={error} />
      <RagPanel laneOnly nodes={nodes} />

      <div className="diagram">
        <DiagramNode label="Classifier" sub={usageSub(nodes.classifier)} status={nodes.classifier?.status || "idle"} />
        <Connector />
        <div className="branch-lanes">
          {CATEGORIES.map((c) => (
            <DiagramNode
              key={c}
              label={c}
              sub={category === c ? usageSub(nodes[`route_${c}`]) : undefined}
              status={
                category === c
                  ? nodes[`route_${c}`]?.status || "active"
                  : nodes.classifier?.status === "done"
                  ? "dim"
                  : "idle"
              }
            />
          ))}
        </div>
      </div>

      {category && (
        <div className="route-note">
          <span>Routed to:</span> {category}
          {nodes.classifier?.meta?.escalated && " (escalated — classifier's answer didn't match a known category)"}
        </div>
      )}
      {nodes.classifier?.meta?.raw_response && (
        <div className="route-note">
          <span>Raw classifier output:</span> "{nodes.classifier.meta.raw_response}"
        </div>
      )}
      <OutputBlock title={`Specialized answer (${category || "…"})`} text={nodes[`route_${category}`]?.output} tone="final" />
    </div>
  );
}
