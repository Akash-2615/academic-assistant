import React from "react";

const LABELS = { openai: "OpenAI", anthropic: "Anthropic", groq: "Groq" };

export default function TopBar({ providers, provider, model, onProviderChange, onModelChange }) {
  const current = providers?.[provider];
  const available = !!current?.available;

  return (
    <div className="topbar">
      <div className="topbar-field">
        <label>Provider</label>
        <select value={provider} onChange={(e) => onProviderChange(e.target.value)}>
          {Object.keys(providers || {}).map((key) => (
            <option key={key} value={key}>
              {LABELS[key] || key}
            </option>
          ))}
        </select>
      </div>
      <div className="topbar-field">
        <label>Model</label>
        <select value={model} onChange={(e) => onModelChange(e.target.value)}>
          {(current?.models || []).map((m) => (
            <option key={m} value={m}>{m}</option>
          ))}
        </select>
      </div>
      <div className={`topbar-hint ${available ? "ok" : "warn"}`}>
        {available
          ? `Ready · ${LABELS[provider] || provider}${model ? ` · ${model}` : ""}`
          : `No ${LABELS[provider] || provider} API key`}
      </div>
    </div>
  );
}
