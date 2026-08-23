import React, { useState, useCallback } from "react";
import { PatternHeader, DiagramNode, Connector, OutputBlock, ErrorBanner, RunButton, usageSub } from "../components/ui.jsx";
import RagPanel from "../components/RagPanel.jsx";
import { streamPattern } from "../api/sse.js";
import { logRun } from "../api/history.js";

export default function Orchestrator({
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
    "Help me prepare for my upcoming AI/ML exam on Neural Networks: I need a plain-language concept explanation, one worked numerical example, and three practice questions with answers."
  );
  const [nodes, setNodes] = useState({});
  const [subtasks, setSubtasks] = useState([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const run = useCallback(async () => {
    setRunning(true);
    setError("");
    setNodes({});
    setSubtasks([]);
    let finalOutput = "";
    try {
      const body = {
        task: input,
        provider,
        model,
        use_rag: useRag,
        top_k: 5,
        doc_ids: selectedDocIds?.size ? [...selectedDocIds] : null,
      };
      await streamPattern("/orchestrator", body, (evt) => {
        setNodes((prev) => ({ ...prev, [evt.node]: evt }));
        if (evt.node === "orchestrator" && evt.meta?.subtasks) setSubtasks(evt.meta.subtasks);
        if (evt.node === "final") {
          if (evt.status === "error") setError(evt.output);
          else finalOutput = evt.output || "";
        }
      });
      if (finalOutput) logRun({ pattern: "Orchestrator–Workers", provider, model, input, output: finalOutput });
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }, [input, provider, model, useRag, selectedDocIds]);

  return (
    <div className="panel">
      <PatternHeader
        num="05"
        title="Orchestrator – Workers"
        tagline="An orchestrator decomposes the task at runtime — the number and shape of subtasks aren't known in advance."
        task="Orchestrator analyzes a complex task → dynamically creates subtasks → assigns them to workers → synthesizes results"
        failureMode="orchestrator over-planning — the plan is capped at 5 subtasks below as a guard."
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
        pattern="orchestrator"
      />
      <label className="field-label">Complex academic task</label>
      <textarea rows={3} value={input} onChange={(e) => setInput(e.target.value)} />
      <RunButton onClick={run} running={running} />
      <ErrorBanner message={error} />
      <RagPanel laneOnly nodes={nodes} />

      <div className="diagram">
        <DiagramNode label="Orchestrator" sub={usageSub(nodes.orchestrator)} status={nodes.orchestrator?.status || "idle"} />
        <Connector />
        <div className="branch-lanes">
          {subtasks.map((t, i) => (
            <DiagramNode key={i} label={t.title} sub={usageSub(nodes[`worker_${i}`])} status={nodes[`worker_${i}`]?.status || "idle"} />
          ))}
        </div>
        <Connector />
        <DiagramNode label="Synthesize" sub={usageSub(nodes.synthesis)} status={nodes.synthesis?.status || "idle"} />
      </div>

      {subtasks.length > 0 && (
        <div className="route-note">
          <span>Runtime plan:</span> {subtasks.length} subtasks decomposed dynamically by the orchestrator
        </div>
      )}
      {subtasks.map((t, i) => (
        <OutputBlock key={i} title={`Worker ${i + 1} — ${t.title}`} text={nodes[`worker_${i}`]?.output} />
      ))}
      <OutputBlock title="Final synthesized response" text={nodes.synthesis?.output} tone="final" />
    </div>
  );
}
