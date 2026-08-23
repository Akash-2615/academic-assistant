import React from "react";
import { Trash2, X } from "lucide-react";
import { getHistory, clearHistory } from "../api/history.js";

function timeAgo(iso) {
  const diffMs = Date.now() - new Date(iso).getTime();
  const mins = Math.round(diffMs / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.round(hrs / 24)}d ago`;
}

export default function HistoryPanel({ onClose, refreshKey }) {
  const entries = React.useMemo(() => getHistory(), [refreshKey]);

  return (
    <div className="history-panel">
      <div className="history-head">
        <span>Recent runs (this browser only)</span>
        <div className="history-actions">
          <button
            className="icon-btn"
            title="Clear history"
            onClick={() => {
              clearHistory();
              onClose();
            }}
          >
            <Trash2 size={14} />
          </button>
          <button className="icon-btn" title="Close" onClick={onClose}>
            <X size={14} />
          </button>
        </div>
      </div>
      {entries.length === 0 ? (
        <div className="history-empty">No runs yet — completed runs will show up here.</div>
      ) : (
        <div className="history-list">
          {entries.map((e) => (
            <div key={e.id} className="history-item">
              <div className="history-item-top">
                <span className="history-pattern">{e.pattern}</span>
                <span className="history-meta">{e.provider} / {e.model} · {timeAgo(e.timestamp)}</span>
              </div>
              <div className="history-input">{e.input}</div>
              <div className="history-output">{e.output}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
