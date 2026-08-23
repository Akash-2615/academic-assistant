import React, { useEffect } from "react";
import { X } from "lucide-react";

const STEPS = [
  {
    q: "R0. Is this a direct question seeking an answer?",
    no: "If NO (or it asks for flashcards / summary → key points → questions) → continue below.",
    yes: "YES → Grounded Q&A — one direct answer from your library, not a transformation pipeline.",
  },
  {
    q: "1. Is the task structure predictable in advance?",
    no: "If NO → check whether quality criteria are explicit enough to score automatically.",
    yes: "If YES → continue to question 2.",
  },
  {
    q: "1b. Are evaluation criteria explicit / automatable?",
    no: "NO → Orchestrator–Workers (plan subtasks at runtime).",
    yes: "YES → Evaluator–Optimizer (generate, then score & refine).",
  },
  {
    q: "2. Are the inputs categorically distinct?",
    no: "If NO → continue to question 3.",
    yes: "YES → Routing (classifier picks a specialist path).",
  },
  {
    q: "3. Does a single LLM pass meet quality needs?",
    no: "If NO → decide diverse perspectives vs independent chunks.",
    yes: "YES → R6 Prompt Chaining only when the prompt explicitly requests a multi-step content pipeline (summary → key points → questions, flashcards, etc.). Otherwise R7 → Grounded Q&A.",
  },
  {
    q: "3b. Diverse perspectives, or independent chunks?",
    no: "Independent chunks → Parallelization – Sectioning.",
    yes: "Diverse perspectives → Parallelization – Voting.",
  },
];

const COMBOS = [
  "C0 — Most tasks need exactly one pattern; combo is the exception.",
  "C1 — Routing → Prompt Chaining when the specialist path itself needs ordered steps.",
  "C2 — Prompt Chaining → Evaluator–Optimizer when the draft must meet stated criteria.",
  "C3 — Sectioning → Prompt Chaining when the merge still needs ordered post-processing.",
];

export default function RoutingInfoModal({ open, onClose }) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="info-backdrop" onClick={onClose} role="presentation">
      <div
        className="info-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="routing-info-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="info-modal-head">
          <h3 id="routing-info-title">How Auto-Route chooses a pattern</h3>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
            <X size={15} />
          </button>
        </div>
        <p className="info-lead">
          Auto-Route walks the lecture&apos;s Decision Framework (Section 3.2) as a
          numbered rulebook. It asks the model to apply the rules below, validates
          the answer, and falls back to a deterministic Python rule engine if the
          model&apos;s JSON is unusable — then runs the chosen pattern (or a justified
          two-pattern combo).
        </p>

        <div className="info-section-label">Decision tree</div>
        <ol className="info-steps">
          {STEPS.map((s) => (
            <li key={s.q}>
              <strong>{s.q}</strong>
              <div className="info-branch yes">{s.yes}</div>
              <div className="info-branch no">{s.no}</div>
            </li>
          ))}
        </ol>

        <div className="info-section-label">Combo rules</div>
        <ul className="info-combos">
          {COMBOS.map((c) => (
            <li key={c}>{c}</li>
          ))}
        </ul>

        <p className="info-foot">
          Click <b>Answer this</b> and the whole chain runs in one shot. The
          Yes/No trail that appears above the result shows which branch was
          taken, which rule ids fired, and whether the model or the fallback
          rule engine made the call.
        </p>
      </div>
    </div>
  );
}
