import React, { useState, useCallback } from "react";
import { PatternHeader, DiagramNode, Connector, OutputBlock, ErrorBanner, RunButton, usageSub } from "../components/ui.jsx";
import RagPanel from "../components/RagPanel.jsx";
import { streamPattern } from "../api/sse.js";
import { logRun } from "../api/history.js";

const SAMPLE =
  "Backpropagation is the algorithm used to train artificial neural networks. " +
  "It works by computing the gradient of the loss function with respect to " +
  "each weight through the chain rule, propagating the error backward from " +
  "the output layer to the input layer. First, a forward pass computes the " +
  "network's prediction and the resulting loss. Then, during the backward " +
  "pass, gradients are calculated layer by layer and used to update the " +
  "weights via gradient descent, gradually reducing the error over many " +
  "training iterations.";

export default function Chaining({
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
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const run = useCallback(async () => {
    setRunning(true);
    setError("");
    setNodes({});
    let finalOutput = "";
    try {
      const body = {
        content: input,
        provider,
        model,
        use_rag: useRag,
        top_k: 5,
        doc_ids: selectedDocIds?.size ? [...selectedDocIds] : null,
      };
      await streamPattern("/chaining", body, (evt) => {
        setNodes((prev) => ({ ...prev, [evt.node]: evt }));
        if (evt.node === "final") {
          if (evt.status === "error") setError(evt.output);
          else finalOutput = evt.output || "";
        }
      });
      if (finalOutput) logRun({ pattern: "Prompt Chaining", provider, model, input, output: finalOutput });
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }, [input, provider, model, useRag, selectedDocIds]);

  return (
    <div className="panel">
      <PatternHeader
        num="01"
        title="Prompt Chaining"
        tagline="Each call's output becomes the next call's input — a fixed, gated sequence."
        task="Generate a summary → extract key points → generate questions"
        failureMode="error propagation — an early mistake can silently carry through later steps; that's what the gate checks below are for."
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
        pattern="chaining"
      />
      <label className="field-label">Academic content to process — or ask about your uploaded notes</label>
      <textarea rows={5} value={input} onChange={(e) => setInput(e.target.value)} />
      <RunButton onClick={run} running={running} />
      <ErrorBanner message={error} />
      <RagPanel laneOnly nodes={nodes} />

      <div className="diagram">
        <DiagramNode label="Summarize" sub={usageSub(nodes.summarize)} status={nodes.summarize?.status || "idle"} />
        <Connector />
        <DiagramNode label="Gate" sub={nodes.gate1?.output} status={nodes.gate1 ? "gate" : "idle"} />
        <Connector />
        <DiagramNode label="Key Points" sub={usageSub(nodes.keypoints)} status={nodes.keypoints?.status || "idle"} />
        <Connector />
        <DiagramNode label="Gate" sub={nodes.gate2?.output} status={nodes.gate2 ? "gate" : "idle"} />
        <Connector />
        <DiagramNode label="Questions" sub={usageSub(nodes.questions)} status={nodes.questions?.status || "idle"} />
      </div>

      <OutputBlock title="Step 1 — Summary" text={nodes.summarize?.output} />
      <OutputBlock title="Step 2 — Key Points" text={nodes.keypoints?.output} />
      <OutputBlock title="Step 3 — Practice Questions" text={nodes.questions?.output} tone="final" />
    </div>
  );
}
