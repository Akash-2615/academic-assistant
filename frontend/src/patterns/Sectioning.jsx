import React, { useState, useCallback } from "react";
import { PatternHeader, DiagramNode, Connector, OutputBlock, ErrorBanner, RunButton, usageSub } from "../components/ui.jsx";
import RagPanel from "../components/RagPanel.jsx";
import { streamPattern } from "../api/sse.js";
import { logRun } from "../api/history.js";

const SAMPLE = `Introduction: Neural networks are computational systems loosely inspired by biological brains, composed of layers of interconnected nodes that transform input data into predictions.

Architecture: A typical feedforward network has an input layer, one or more hidden layers, and an output layer. Each connection carries a weight, and each neuron applies a nonlinear activation function such as ReLU or sigmoid before passing its signal forward.

Training: Networks learn by adjusting weights to minimize a loss function. This is done through backpropagation, which computes gradients, combined with an optimizer such as stochastic gradient descent or Adam to iteratively update the weights over many epochs.`;

export default function Sectioning({
  provider,
  model,
  useRag = true,
  onUseRagChange,
  selectedDocIds,
  libraryStats,
  onOpenLibrary,
  libraryKey,
}) {
  const [input, setInput] = useState(SAMPLE);
  const [nodes, setNodes] = useState({});
  const [sectionCount, setSectionCount] = useState(0);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const run = useCallback(async () => {
    setRunning(true);
    setError("");
    setNodes({});
    setSectionCount(0);
    let finalOutput = "";
    try {
      const body = {
        document: input,
        provider,
        model,
        use_rag: useRag,
        top_k: 5,
        doc_ids: selectedDocIds?.size ? [...selectedDocIds] : null,
      };
      await streamPattern("/sectioning", body, (evt) => {
        setNodes((prev) => ({ ...prev, [evt.node]: evt }));
        if (evt.node === "document" && evt.meta?.sections) setSectionCount(evt.meta.sections);
        if (evt.node === "final") {
          if (evt.status === "error") setError(evt.output);
          else finalOutput = evt.output || "";
        }
      });
      if (finalOutput) logRun({ pattern: "Parallelization — Sectioning", provider, model, input, output: finalOutput });
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }, [input, provider, model, useRag, selectedDocIds]);

  const sectionIds = Array.from({ length: sectionCount }, (_, i) => `section_${i}`);

  return (
    <div className="panel">
      <PatternHeader
        num="03"
        title="Parallelization — Sectioning"
        tagline="A document is split into non-overlapping parts, processed concurrently, then merged."
        task="Divide a long document into sections → summarize each simultaneously → merge summaries"
        failureMode="merge incoherence — independently produced summaries can disagree on tone or terminology; the merge step below is what resolves that."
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
        pattern="sectioning"
      />
      <label className="field-label">
        Document (blank line separates sections) — with RAG on, retrieved passages become the sections
      </label>
      <textarea rows={7} value={input} onChange={(e) => setInput(e.target.value)} />
      <RunButton onClick={run} running={running} />
      <ErrorBanner message={error} />
      <RagPanel laneOnly nodes={nodes} />

      <div className="diagram">
        <DiagramNode label="Document" status={nodes.document?.status || "idle"} />
        <Connector />
        <div className="branch-lanes">
          {sectionIds.map((id, i) => (
            <DiagramNode key={id} label={`Section ${i + 1}`} sub={usageSub(nodes[id])} status={nodes[id]?.status || "idle"} />
          ))}
        </div>
        <Connector />
        <DiagramNode label="Merge" sub={usageSub(nodes.merge)} status={nodes.merge?.status || "idle"} />
      </div>

      {sectionIds.map((id, i) => (
        <OutputBlock key={id} title={`Section ${i + 1} summary`} text={nodes[id]?.output} />
      ))}
      <OutputBlock title="Merged document summary" text={nodes.merge?.output} tone="final" />
    </div>
  );
}
