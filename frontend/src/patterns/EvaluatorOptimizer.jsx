import React, { useState, useCallback } from "react";
import { PatternHeader, DiagramNode, Connector, OutputBlock, ErrorBanner, RunButton, usageSub } from "../components/ui.jsx";
import RagPanel from "../components/RagPanel.jsx";
import { streamPattern } from "../api/sse.js";
import { logRun } from "../api/history.js";

export default function EvaluatorOptimizer({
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
    "Explain the vanishing gradient problem in deep neural networks and why it happens."
  );
  const [nodes, setNodes] = useState({});
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [meta, setMeta] = useState(null);

  const run = useCallback(async () => {
    setRunning(true);
    setError("");
    setNodes({});
    setMeta(null);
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
      await streamPattern("/evaluator", body, (evt) => {
        setNodes((prev) => ({ ...prev, [evt.node]: evt }));
        if (evt.node === "final") {
          if (evt.status === "error") setError(evt.output);
          else {
            setMeta(evt.meta);
            finalOutput = evt.output || "";
          }
        }
      });
      if (finalOutput) logRun({ pattern: "Evaluator–Optimizer", provider, model, input, output: finalOutput });
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }, [input, provider, model, useRag, selectedDocIds]);

  const iterationNumbers = Object.keys(nodes)
    .map((k) => {
      const m = k.match(/^(?:generate|evaluate)_(\d+)$/);
      return m ? parseInt(m[1], 10) : 0;
    })
    .filter(Boolean);
  const iterations = meta?.iterations || (iterationNumbers.length ? Math.max(...iterationNumbers) : 0);
  const iterList = Array.from({ length: iterations }, (_, i) => i + 1);

  return (
    <div className="panel">
      <PatternHeader
        num="06"
        title="Evaluator – Optimizer"
        tagline="A Generator and an independent Evaluator loop until quality criteria pass or a hard stop is hit."
        task="Generate an answer → evaluate against explicit criteria → revise on feedback → repeat until it passes or the loop terminates"
        failureMode="evaluator collapse — the evaluator here uses a distinct persona and explicit written criteria, kept independent from the generator."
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
        pattern="evaluator"
      />
      <label className="field-label">Academic task / question</label>
      <textarea rows={3} value={input} onChange={(e) => setInput(e.target.value)} />
      <RunButton onClick={run} running={running} />
      <ErrorBanner message={error} />
      <RagPanel laneOnly nodes={nodes} />

      <div className="diagram">
        {iterList.length === 0 && <DiagramNode label="Generate" status="idle" />}
        {iterList.map((i, idx) => (
          <React.Fragment key={i}>
            {idx > 0 && <Connector />}
            <DiagramNode
              label={`Generate #${i}`}
              sub={usageSub(nodes[`generate_${i}`])}
              status={nodes[`generate_${i}`]?.status || "idle"}
            />
            <Connector />
            <DiagramNode
              label={`Evaluate #${i}`}
              sub={
                nodes[`evaluate_${i}`]?.meta
                  ? `score ${nodes[`evaluate_${i}`].meta.score}/10${nodes[`evaluate_${i}`].meta.pass ? " ✓ pass" : ""}`
                  : undefined
              }
              status={nodes[`evaluate_${i}`]?.status || "idle"}
            />
          </React.Fragment>
        ))}
      </div>

      {meta && (
        <div className="route-note">
          <span>Loop terminated:</span> {meta.terminated} after {meta.iterations} iteration
          {meta.iterations > 1 ? "s" : ""} (scores: {meta.scores?.join(" → ")})
        </div>
      )}

      {iterList.map((i) => (
        <React.Fragment key={i}>
          <OutputBlock title={`Attempt #${i}`} text={nodes[`generate_${i}`]?.output} />
          <OutputBlock title={`Evaluator feedback #${i}`} text={nodes[`evaluate_${i}`]?.output} />
        </React.Fragment>
      ))}
      {nodes.final?.status !== "error" && (
        <OutputBlock title="Final accepted answer" text={nodes.final?.output} tone="final" />
      )}
    </div>
  );
}
