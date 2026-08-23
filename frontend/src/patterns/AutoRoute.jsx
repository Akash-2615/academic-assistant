import React, { useState, useCallback } from "react";
import { Info } from "lucide-react";
import { PatternHeader, DiagramNode, OutputBlock, ErrorBanner, RunButton, usageSub } from "../components/ui.jsx";
import RagPanel from "../components/RagPanel.jsx";
import RoutingInfoModal from "../components/RoutingInfoModal.jsx";
import { streamPattern } from "../api/sse.js";
import { logRun } from "../api/history.js";

const QUESTIONS = [
  { key: "q1_predictable_structure", label: "1. Is task structure predictable in advance?" },
  { key: "q1b_explicit_criteria", label: "1b. Are evaluation criteria explicit enough to automate feedback?" },
  { key: "q2_categorically_distinct", label: "2. Are inputs categorically distinct?" },
  { key: "q3_single_pass_sufficient", label: "3. Does a single pass likely meet quality requirements?" },
];

function fmtAnswer(v) {
  if (v === true) return "Yes";
  if (v === false) return "No";
  if (v === "diverse") return "Diverse perspectives";
  if (v === "chunks") return "Independent chunks";
  return "—";
}

/**
 * AUTO-ROUTE — the one-shot entry point.
 *
 * One prompt, one button. The backend graph decides which pattern the task
 * needs, retrieves grounding passages, runs that pattern, and adds a second
 * pattern when a combo rule fires. The decision trail and the retrieval lane
 * both render live from the stream, so the reasoning is visible while the
 * answer is still being produced.
 */
export default function AutoRoute({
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
    "Help me review this research summary and turn it into flashcards for revision."
  );
  const [decision, setDecision] = useState(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [nodes, setNodes] = useState({});
  const [showInfo, setShowInfo] = useState(false);

  const run = useCallback(async () => {
    setRunning(true);
    setError("");
    setNodes({});
    setDecision(null);
    let finalOutput = "";
    let chosen = null;
    try {
      await streamPattern(
        "/auto",
        {
          prompt: input,
          provider,
          model,
          use_rag: useRag,
          top_k: 5,
          doc_ids: selectedDocIds?.size ? [...selectedDocIds] : null,
        },
        (evt) => {
          setNodes((prev) => ({ ...prev, [evt.node]: evt }));
          if (evt.node === "decide" && evt.meta?.decision) {
            chosen = evt.meta.decision;
            setDecision(chosen);
          }
          if (evt.node === "combo_final") {
            if (evt.status === "error") setError(evt.output);
            else finalOutput = evt.output || "";
          }
        }
      );
      if (finalOutput) {
        const label = chosen?.combo_pattern
          ? `Auto: ${chosen.primary_pattern} → ${chosen.combo_pattern}`
          : `Auto: ${chosen?.primary_pattern || "pattern"}`;
        logRun({ pattern: label, provider, model, input, output: finalOutput });
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }, [input, provider, model, useRag, selectedDocIds]);

  const phase1Nodes = Object.values(nodes).filter((n) => n.node.startsWith("p1_"));
  const phase2Nodes = Object.values(nodes).filter((n) => n.node.startsWith("p2_"));
  const decideNode = nodes.decide;
  const finalNode = nodes.combo_final;

  return (
    <div className="panel panel-with-info">
      <button
        type="button"
        className="info-btn"
        onClick={() => setShowInfo(true)}
        aria-label="How Auto-Route chooses a pattern"
        title="How Auto-Route chooses a pattern"
      >
        <Info size={16} />
        <span>How it chooses</span>
      </button>
      <PatternHeader
        num="00"
        title="Auto-Route"
        tagline="One prompt, one button. The graph picks the pattern, retrieves grounding passages, and runs it — the rule trail below shows why."
        task="Ask anything academic and let the rulebook choose the workflow"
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
        pattern="auto"
      />

      <label className="field-label">Describe any academic task, in your own words</label>
      <textarea rows={3} value={input} onChange={(e) => setInput(e.target.value)} />
      <RunButton onClick={run} running={running} label="Answer this" />
      <ErrorBanner message={error} />

      {decideNode && (
        <div className="diagram diagram-vertical">
          <div className="phase-block">
            <div className="phase-label">Decision</div>
            <div className="branch-lanes">
              <DiagramNode
                label="apply rulebook"
                sub={usageSub(decideNode)}
                status={decideNode.status}
              />
            </div>
          </div>
        </div>
      )}

      {decision && (
        <>
          <div className="decision-trail">
            {QUESTIONS.map((q) => (
              <div key={q.key} className="decision-row">
                <span className="decision-q">{q.label}</span>
                <span
                  className={`decision-a ${
                    decision[q.key] === true ? "yes" : decision[q.key] === false ? "no" : "na"
                  }`}
                >
                  {fmtAnswer(decision[q.key])}
                </span>
              </div>
            ))}
            {decision.q3b_diverse_or_chunks && (
              <div className="decision-row">
                <span className="decision-q">3b. Diverse perspectives, or independent chunks?</span>
                <span className="decision-a na">{fmtAnswer(decision.q3b_diverse_or_chunks)}</span>
              </div>
            )}
          </div>

          <div className="route-note">
            <span>Chosen pattern:</span> {decision.primary_pattern}
            {decision.combo_pattern && (
              <>
                {" "}→ then <b>{decision.combo_pattern}</b>
              </>
            )}
            {decision.rules_fired?.length ? (
              <span className="route-rules">
                rules fired: {decision.rules_fired.join(", ")} · decided by {decision.decided_by}
              </span>
            ) : null}
          </div>
          <OutputBlock title="Why this pattern" text={decision.reasoning} />
          {decision.combo_pattern && <OutputBlock title="Why the combo" text={decision.combo_reasoning} />}
        </>
      )}

      <RagPanel laneOnly nodes={nodes} />

      {(phase1Nodes.length > 0 || phase2Nodes.length > 0) && (
        <div className="diagram diagram-vertical">
          {phase1Nodes.length > 0 && (
            <div className="phase-block">
              <div className="phase-label">Phase 1 · {decision?.primary_pattern}</div>
              <div className="branch-lanes">
                {phase1Nodes.map((n) => (
                  <DiagramNode
                    key={n.node}
                    label={n.node.replace("p1_", "")}
                    sub={usageSub(n)}
                    status={n.status}
                  />
                ))}
              </div>
            </div>
          )}
          {phase2Nodes.length > 0 && (
            <div className="phase-block">
              <div className="phase-label">Phase 2 · {decision?.combo_pattern}</div>
              <div className="branch-lanes">
                {phase2Nodes.map((n) => (
                  <DiagramNode
                    key={n.node}
                    label={n.node.replace("p2_", "")}
                    sub={usageSub(n)}
                    status={n.status}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {finalNode?.status !== "error" && (
        <OutputBlock title="Final answer" text={finalNode?.output} tone="final" />
      )}
      <RoutingInfoModal open={showInfo} onClose={() => setShowInfo(false)} />
    </div>
  );
}
