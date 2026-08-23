import React, { useState, useCallback } from "react";
import { PatternHeader, DiagramNode, Connector, OutputBlock, ErrorBanner, RunButton, usageSub } from "../components/ui.jsx";
import RagPanel from "../components/RagPanel.jsx";
import { streamPattern } from "../api/sse.js";
import { logRun } from "../api/history.js";

const PERSONAS = [
  { key: "formal", label: "Formal definition" },
  { key: "analogy", label: "Analogy-first" },
  { key: "compare", label: "Compare / contrast" },
];

export default function Voting({
  provider,
  model,
  useRag = true,
  onUseRagChange,
  selectedDocIds,
  libraryStats,
  onOpenLibrary,
  libraryKey,
}) {
  const [input, setInput] = useState("What is the difference between supervised and unsupervised learning?");
  const [nodes, setNodes] = useState({});
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const run = useCallback(async () => {
    setRunning(true);
    setError("");
    setNodes({});
    let finalOutput = "";
    try {
      const body = {
        question: input,
        provider,
        model,
        use_rag: useRag,
        top_k: 5,
        doc_ids: selectedDocIds?.size ? [...selectedDocIds] : null,
      };
      await streamPattern("/voting", body, (evt) => {
        setNodes((prev) => ({ ...prev, [evt.node]: evt }));
        if (evt.node === "final") {
          if (evt.status === "error") setError(evt.output);
          else finalOutput = evt.output || "";
        }
      });
      if (finalOutput) logRun({ pattern: "Parallelization — Voting", provider, model, input, output: finalOutput });
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }, [input, provider, model, useRag, selectedDocIds]);

  return (
    <div className="panel">
      <PatternHeader
        num="04"
        title="Parallelization — Voting"
        tagline="The same question is answered independently several times; results are aggregated for confidence."
        task="Generate three independent answers to the same question → compare/vote → produce final answer"
        failureMode="aggregation lies — the three attempts below use structurally different prompts, not copies, so their errors aren't correlated."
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
        pattern="voting"
      />
      <label className="field-label">Question</label>
      <textarea rows={2} value={input} onChange={(e) => setInput(e.target.value)} />
      <RunButton onClick={run} running={running} />
      <ErrorBanner message={error} />
      <RagPanel laneOnly nodes={nodes} />

      <div className="diagram">
        <DiagramNode label="Question" status={running ? "done" : "idle"} />
        <Connector />
        <div className="branch-lanes">
          {PERSONAS.map((p) => (
            <DiagramNode key={p.key} label={p.label} sub={usageSub(nodes[`attempt_${p.key}`])} status={nodes[`attempt_${p.key}`]?.status || "idle"} />
          ))}
        </div>
        <Connector />
        <DiagramNode label="Aggregate / Vote" sub={usageSub(nodes.aggregate)} status={nodes.aggregate?.status || "idle"} />
      </div>

      {PERSONAS.map((p) => (
        <OutputBlock key={p.key} title={`Attempt — ${p.label}`} text={nodes[`attempt_${p.key}`]?.output} />
      ))}
      <OutputBlock title="Final voted answer" text={nodes.aggregate?.output} tone="final" />
    </div>
  );
}
