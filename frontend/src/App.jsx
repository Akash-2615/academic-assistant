import React, { useState, useEffect, useCallback, useMemo } from "react";
import {
  Link2, GitBranch, Layers, Scale, Network, Repeat, Compass,
  GraduationCap, History, Folder, Boxes,
} from "lucide-react";
import TopBar from "./components/TopBar.jsx";
import HistoryPanel from "./components/HistoryPanel.jsx";
import LibraryPanel from "./components/LibraryPanel.jsx";
import { fetchProviders } from "./api/meta.js";
import { fetchLibraryStats } from "./api/library.js";
import AutoRoute from "./patterns/AutoRoute.jsx";
import Chaining from "./patterns/Chaining.jsx";
import Routing from "./patterns/Routing.jsx";
import Sectioning from "./patterns/Sectioning.jsx";
import Voting from "./patterns/Voting.jsx";
import Orchestrator from "./patterns/Orchestrator.jsx";
import EvaluatorOptimizer from "./patterns/EvaluatorOptimizer.jsx";

const TABS = [
  { id: "auto", label: "Auto-Route", num: "00", icon: Compass, Comp: AutoRoute },
  { id: "chaining", label: "Chaining", num: "01", icon: Link2, Comp: Chaining },
  { id: "routing", label: "Routing", num: "02", icon: GitBranch, Comp: Routing },
  { id: "sectioning", label: "Sectioning", num: "03", icon: Layers, Comp: Sectioning },
  { id: "voting", label: "Voting", num: "04", icon: Scale, Comp: Voting },
  { id: "orchestrator", label: "Orchestrator", num: "05", icon: Network, Comp: Orchestrator },
  { id: "evaluator", label: "Evaluator", num: "06", icon: Repeat, Comp: EvaluatorOptimizer },
];

export default function App() {
  const [tab, setTab] = useState("auto");
  const [providers, setProviders] = useState(null);
  const [provider, setProvider] = useState("");
  const [model, setModel] = useState("");
  const [loadError, setLoadError] = useState("");
  const [showHistory, setShowHistory] = useState(false);
  const [historyKey, setHistoryKey] = useState(0);
  const [showLibrary, setShowLibrary] = useState(false);
  const [libraryView, setLibraryView] = useState("files");
  const [libraryKey, setLibraryKey] = useState(0);
  const [libraryStats, setLibraryStats] = useState(null);
  const [selectedDocIds, setSelectedDocIds] = useState(() => new Set());
  const [useRag, setUseRag] = useState(true);
  const [modelsByProvider, setModelsByProvider] = useState({});

  const activeModel = useMemo(() => {
    const info = providers?.[provider];
    const models = info?.models || [];
    if (model && models.includes(model)) return model;
    return info?.default || models[0] || "";
  }, [providers, provider, model]);

  const refreshLibraryStats = useCallback(() => {
    fetchLibraryStats()
      .then(setLibraryStats)
      .catch(() => setLibraryStats(null));
  }, []);

  useEffect(() => {
    fetchProviders()
      .then((data) => {
        setProviders(data);
        const firstAvailable = Object.keys(data).find((k) => data[k].available) || Object.keys(data)[0];
        setProvider(firstAvailable);
        const info = data[firstAvailable];
        setModel(info?.default || info?.models?.[0] || "");
      })
      .catch((e) => setLoadError(e.message));
    refreshLibraryStats();
  }, [refreshLibraryStats]);

  // If the selected provider loses its key (or was never configured), fall back
  // to the first one that is actually ready — avoids "No OpenAI API key" when Groq works.
  useEffect(() => {
    if (!providers || !provider) return;
    if (providers[provider]?.available) return;
    const fallback = Object.keys(providers).find((k) => providers[k].available);
    if (fallback && fallback !== provider) {
      setProvider(fallback);
      const info = providers[fallback];
      setModel(modelsByProvider[fallback] || info?.default || info?.models?.[0] || "");
    }
  }, [providers, provider, modelsByProvider]);

  const handleProviderChange = (p) => {
    setProvider(p);
    const info = providers?.[p];
    const remembered = modelsByProvider[p];
    const next =
      remembered && info?.models?.includes(remembered)
        ? remembered
        : info?.default || info?.models?.[0] || "";
    setModel(next);
  };

  const handleModelChange = (m) => {
    setModel(m);
    setModelsByProvider((prev) => ({ ...prev, [provider]: m }));
  };

  const toggleHistory = () => {
    setHistoryKey((k) => k + 1);
    setShowHistory((s) => !s);
    setShowLibrary(false);
  };

  const openLibrary = (view = "files") => {
    setLibraryView(view);
    setShowLibrary(true);
    setShowHistory(false);
    setLibraryKey((k) => k + 1);
    refreshLibraryStats();
  };

  const toggleLibrary = (view = "files") => {
    if (showLibrary && libraryView === view) {
      setShowLibrary(false);
      return;
    }
    openLibrary(view);
  };

  const Active = TABS.find((t) => t.id === tab).Comp;
  const ragProps = {
    useRag,
    onUseRagChange: setUseRag,
    selectedDocIds,
    libraryStats,
    libraryKey,
    onOpenLibrary: () => openLibrary("files"),
  };

  return (
    <div className="app">
      <div className="shell">
        <header className="header">
          <div className="brand">
            <div className="header-icon">
              <GraduationCap size={22} />
            </div>
            <h1>Academic Assistant</h1>
          </div>
          <div className="header-actions">
            <button
              className={`history-toggle ${showLibrary && libraryView === "files" ? "active" : ""}`}
              onClick={() => toggleLibrary("files")}
              type="button"
            >
              <Folder size={15} />
              Library
              {libraryStats?.documents ? (
                <span className="badge">{libraryStats.documents}</span>
              ) : null}
            </button>
            <button
              className={`history-toggle ${showLibrary && libraryView === "vectors" ? "active" : ""}`}
              onClick={() => toggleLibrary("vectors")}
              type="button"
              title="Inspect the Qdrant vector database"
            >
              <Boxes size={15} />
              Vector DB
            </button>
            <button className="history-toggle" onClick={toggleHistory} type="button">
              <History size={15} />
              History
            </button>
          </div>
        </header>

        {providers && (
          <TopBar
            providers={providers}
            provider={provider}
            model={activeModel}
            onProviderChange={handleProviderChange}
            onModelChange={handleModelChange}
          />
        )}
        {!providers && !loadError && <div className="topbar">Loading providers…</div>}
        {loadError && (
          <div className="error-banner banner-wide">
            {loadError} — is the backend running on http://localhost:8000?
          </div>
        )}

        {showLibrary && (
          <LibraryPanel
            onClose={() => {
              setShowLibrary(false);
              refreshLibraryStats();
            }}
            selectedIds={selectedDocIds}
            onSelectedIdsChange={setSelectedDocIds}
            refreshKey={libraryKey}
            onStatsChange={setLibraryStats}
            view={libraryView}
            onViewChange={setLibraryView}
          />
        )}

        {showHistory && (
          <HistoryPanel onClose={() => setShowHistory(false)} refreshKey={historyKey} />
        )}

        <nav className="tabs" aria-label="Workflow patterns">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              className={`tab ${tab === t.id ? "active" : ""}`}
              onClick={() => setTab(t.id)}
            >
              <span className="tab-num">{t.num}</span>
              <t.icon size={14} />
              {t.label}
            </button>
          ))}
        </nav>

        {provider && activeModel ? (
          <Active provider={provider} model={activeModel} {...ragProps} />
        ) : (
          providers && <div className="panel">Select a provider to begin.</div>
        )}
      </div>
    </div>
  );
}
