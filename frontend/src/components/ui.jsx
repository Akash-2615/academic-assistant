import React from "react";
import { CheckCircle2, Loader2, Play, AlertCircle, ChevronRight } from "lucide-react";

export function DiagramNode({ label, sub, status = "idle" }) {
  return (
    <div className={`node node-${status}`}>
      <div className="node-top">
        {status === "active" && <Loader2 size={13} className="spin" />}
        {status === "done" && <CheckCircle2 size={13} />}
        {status === "error" && <AlertCircle size={13} />}
        <span className="node-label">{label}</span>
      </div>
      {sub && <div className="node-sub">{sub}</div>}
    </div>
  );
}

export function Connector() {
  return (
    <div className="connector">
      <ChevronRight size={14} />
    </div>
  );
}

export function OutputBlock({ title, text, tone = "default" }) {
  if (!text) return null;
  return (
    <div className={`output-block tone-${tone}`}>
      <div className="output-title">{title}</div>
      <div className="output-text">{text}</div>
    </div>
  );
}

export function ErrorBanner({ message }) {
  if (!message) return null;
  return (
    <div className="error-banner">
      <AlertCircle size={15} />
      <span>{message}</span>
    </div>
  );
}

export function RunButton({ onClick, running, label = "Run pattern", disabled }) {
  return (
    <button className="run-btn" onClick={onClick} disabled={running || disabled}>
      {running ? <Loader2 size={15} className="spin" /> : <Play size={15} />}
      {running ? "Working…" : label}
    </button>
  );
}

export function PatternHeader({ num, title, tagline, task, failureMode }) {
  return (
    <div className="pattern-header">
      <div className="pattern-num">{num}</div>
      <div>
        <h2>{title}</h2>
        <p className="tagline">{tagline}</p>
        <p className="task-line">
          <span>Student task:</span> {task}
        </p>
        {failureMode && (
          <p className="failure-line">
            <span>Watch for:</span> {failureMode}
          </p>
        )}
      </div>
    </div>
  );
}

/** Turns an event's meta.usage into a short "in→out tok" label, or undefined. */
export function usageSub(evt) {
  const u = evt?.meta?.usage;
  if (!u) return undefined;
  const inTok = u.input_tokens ?? "?";
  const outTok = u.output_tokens ?? "?";
  return `${inTok}→${outTok} tok`;
}
