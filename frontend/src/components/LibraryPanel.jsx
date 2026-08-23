import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Folder, FolderOpen, FileText, Upload, Trash2, Plus, ChevronRight, ChevronDown, X, Loader2, Database, Boxes,
} from "lucide-react";
import {
  fetchLibraryTree, uploadToLibrary, deleteLibraryDoc, deleteLibraryFolder,
} from "../api/library.js";
import VectorDbPanel from "./VectorDbPanel.jsx";

function FolderNode({ node, depth, selectedIds, onToggleFile, onDeleteFile, onDeleteFolder, onUploadHere, expanded, setExpanded }) {
  const path = node.path || "";
  const isOpen = expanded.has(path);
  const kids = Object.values(node.children || {}).sort((a, b) => {
    if (a.type !== b.type) return a.type === "folder" ? -1 : 1;
    return a.name.localeCompare(b.name);
  });

  return (
    <div className="lib-node" style={{ paddingLeft: depth * 14 }}>
      <div className="lib-row folder-row">
        <button
          type="button"
          className="lib-twist"
          onClick={() => {
            const next = new Set(expanded);
            if (isOpen) next.delete(path);
            else next.add(path);
            setExpanded(next);
          }}
        >
          {isOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          {isOpen ? <FolderOpen size={15} /> : <Folder size={15} />}
          <span>{node.name || "Library"}</span>
        </button>
        <div className="lib-row-actions">
          <label className="icon-btn" title="Upload into this folder">
            <Upload size={13} />
            <input
              type="file"
              hidden
              accept=".txt,.md,.markdown,.csv,.json,.pdf,.docx"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) onUploadHere(path, f);
                e.target.value = "";
              }}
            />
          </label>
          {path && (
            <button type="button" className="icon-btn danger" title="Delete folder" onClick={() => onDeleteFolder(path)}>
              <Trash2 size={13} />
            </button>
          )}
        </div>
      </div>
      {isOpen &&
        kids.map((child) =>
          child.type === "folder" ? (
            <FolderNode
              key={`f-${child.path}`}
              node={child}
              depth={depth + 1}
              selectedIds={selectedIds}
              onToggleFile={onToggleFile}
              onDeleteFile={onDeleteFile}
              onDeleteFolder={onDeleteFolder}
              onUploadHere={onUploadHere}
              expanded={expanded}
              setExpanded={setExpanded}
            />
          ) : (
            <FileRow
              key={`d-${child.id}`}
              file={child}
              depth={depth + 1}
              selected={selectedIds.has(child.id)}
              onToggle={() => onToggleFile(child.id)}
              onDelete={() => onDeleteFile(child.id)}
            />
          )
        )}
    </div>
  );
}

function FileRow({ file, depth, selected, onToggle, onDelete }) {
  return (
    <div className={`lib-row file-row ${selected ? "selected" : ""}`} style={{ paddingLeft: depth * 14 + 22 }}>
      <button type="button" className="lib-file-btn" onClick={onToggle}>
        <input type="checkbox" readOnly checked={selected} />
        <FileText size={14} />
        <span className="lib-file-name">{file.name}</span>
        <span className="lib-file-meta">{file.chunks} chunks</span>
      </button>
      <button type="button" className="icon-btn danger" title="Remove from library" onClick={onDelete}>
        <Trash2 size={13} />
      </button>
    </div>
  );
}

/**
 * Full library browser: a Files tab (folder/file tree + upload) and a Vector DB
 * tab that shows what those uploads actually became inside Qdrant.
 * selectedIds: Set of doc ids to scope RAG; empty Set = search whole library.
 */
export default function LibraryPanel({
  onClose,
  selectedIds,
  onSelectedIdsChange,
  refreshKey = 0,
  onStatsChange,
  view = "files",
  onViewChange,
}) {
  const [tree, setTree] = useState(null);
  const [stats, setStats] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [folderInput, setFolderInput] = useState("");
  const [expanded, setExpanded] = useState(() => new Set([""]));
  // Bumped on every ingest/delete so the Vector DB tab re-reads the collection.
  const [storeVersion, setStoreVersion] = useState(0);
  const rootUploadRef = useRef(null);

  const reload = useCallback(async () => {
    try {
      const data = await fetchLibraryTree();
      const fresh = {
        documents: data.count,
        chunks: (data.docs || []).reduce((s, d) => s + (d.chunks || 0), 0),
      };
      setTree(data.tree);
      setStats(fresh);
      // Keep the scope bar on the pattern tabs in step with what's really here,
      // rather than letting it hold a count from page load.
      onStatsChange?.(fresh);
      setError("");
      // Auto-expand folders that have files
      const next = new Set([""]);
      for (const d of data.docs || []) {
        if (d.folder) {
          const parts = d.folder.split("/");
          let walk = [];
          for (const p of parts) {
            walk.push(p);
            next.add(walk.join("/"));
          }
        }
      }
      setExpanded(next);
    } catch (e) {
      setError(e.message);
    }
  }, [onStatsChange]);

  useEffect(() => {
    reload();
  }, [reload, refreshKey]);

  const onUploadHere = async (folder, file) => {
    setBusy(true);
    setError("");
    try {
      await uploadToLibrary(file, folder);
      await reload();
      setStoreVersion((v) => v + 1);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const onDeleteFile = async (id) => {
    if (!window.confirm("Remove this file from the library and vector store?")) return;
    setBusy(true);
    try {
      await deleteLibraryDoc(id);
      const next = new Set(selectedIds);
      next.delete(id);
      onSelectedIdsChange(next);
      await reload();
      setStoreVersion((v) => v + 1);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const onDeleteFolder = async (folder) => {
    if (!window.confirm(`Delete folder "${folder}" and all files inside it?`)) return;
    setBusy(true);
    try {
      await deleteLibraryFolder(folder);
      await reload();
      setStoreVersion((v) => v + 1);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const onToggleFile = (id) => {
    const next = new Set(selectedIds);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    onSelectedIdsChange(next);
  };

  const createFolderAndUpload = () => {
    const folder = folderInput.trim().replace(/^\/+|\/+$/g, "");
    if (!folder) {
      rootUploadRef.current?.click();
      return;
    }
    const input = document.createElement("input");
    input.type = "file";
    input.accept = ".txt,.md,.markdown,.csv,.json,.pdf,.docx";
    input.onchange = async (e) => {
      const f = e.target.files?.[0];
      if (f) await onUploadHere(folder, f);
      setFolderInput("");
    };
    input.click();
  };

  const selectionHint = useMemo(() => {
    if (!selectedIds.size) return "RAG searches the whole library";
    return `RAG scoped to ${selectedIds.size} selected file(s)`;
  }, [selectedIds]);

  return (
    <div className="library-panel">
      <div className="library-head">
        <div className="library-title">
          <Database size={15} />
          <span>Document library · RAG</span>
          {stats && (
            <span className="library-stats">
              {stats.documents} file{stats.documents === 1 ? "" : "s"} · {stats.chunks} chunks · Qdrant
            </span>
          )}
        </div>
        <button type="button" className="icon-btn" onClick={onClose} aria-label="Close library">
          <X size={15} />
        </button>
      </div>

      <div className="library-views">
        <button
          type="button"
          className={`library-view-tab ${view === "files" ? "active" : ""}`}
          onClick={() => onViewChange?.("files")}
        >
          <FileText size={14} />
          Files
        </button>
        <button
          type="button"
          className={`library-view-tab ${view === "vectors" ? "active" : ""}`}
          onClick={() => onViewChange?.("vectors")}
        >
          <Boxes size={14} />
          Vector DB
        </button>
      </div>

      {view === "vectors" ? (
        <VectorDbPanel refreshKey={storeVersion} />
      ) : (
        <>
          <p className="library-lead">
            Upload notes into folders. Files are chunked, embedded with a local model, and stored
            in a Qdrant vector database. Every workflow retrieves the most relevant passages for
            your question — or falls back to general knowledge when nothing relevant is found.
          </p>

          <div className="library-toolbar">
            <input
              className="library-folder-input"
              placeholder="Folder path (e.g. ML/Week1) — optional"
              value={folderInput}
              onChange={(e) => setFolderInput(e.target.value)}
            />
            <button type="button" className="run-btn library-upload-btn" onClick={createFolderAndUpload} disabled={busy}>
              {busy ? <Loader2 size={14} className="spin" /> : <Plus size={14} />}
              Upload file
            </button>
            <input
              ref={rootUploadRef}
              type="file"
              hidden
              accept=".txt,.md,.markdown,.csv,.json,.pdf,.docx"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) onUploadHere("", f);
                e.target.value = "";
              }}
            />
          </div>

          <div className="library-scope">{selectionHint} · click a file to scope</div>

          {error && <div className="doc-error">{error}</div>}

          <div className="library-tree">
            {tree ? (
              <FolderNode
                node={tree}
                depth={0}
                selectedIds={selectedIds}
                onToggleFile={onToggleFile}
                onDeleteFile={onDeleteFile}
                onDeleteFolder={onDeleteFolder}
                onUploadHere={onUploadHere}
                expanded={expanded}
                setExpanded={setExpanded}
              />
            ) : (
              <div className="history-empty">Loading library…</div>
            )}
            {tree && stats?.documents === 0 && (
              <div className="history-empty">No files yet — upload lecture notes to enable RAG.</div>
            )}
          </div>
        </>
      )}
    </div>
  );
}

/** Compact strip shown on every pattern tab when the full panel is closed. */
export function LibraryScopeBar({ stats, selectedIds, onOpenLibrary, useRag, onUseRagChange }) {
  return (
    <div className="lib-scope-bar">
      <label className="lib-rag-toggle">
        <input type="checkbox" checked={useRag} onChange={(e) => onUseRagChange(e.target.checked)} />
        Use RAG
      </label>
      <span className="lib-scope-meta">
        {stats
          ? `${stats.documents} file(s) · ${stats.chunks} chunks`
          : "Library"}
        {selectedIds.size > 0 ? ` · scoped to ${selectedIds.size}` : " · whole library"}
      </span>
      <button type="button" className="lib-open-btn" onClick={onOpenLibrary}>
        <Folder size={14} />
        Open library
      </button>
    </div>
  );
}
