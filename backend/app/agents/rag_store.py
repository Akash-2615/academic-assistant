"""
RAG library backed by a Qdrant vector store (LangChain `QdrantVectorStore`).

Documents are:
  1. extracted to text (documents.py),
  2. split with RecursiveCharacterTextSplitter,
  3. embedded with local FastEmbed embeddings and upserted into Qdrant,
  4. catalogued so the frontend can show a folder / file tree.

Qdrant runs in embedded local mode against `backend/data/qdrant`, so there is
no server or Docker to start - but that mode takes an exclusive lock on the
directory, so exactly one process may hold it at a time.

Beyond retrieval, this module exposes `collection_info()` and `list_points()`
so the UI can show what is actually inside the vector database: the collection
config, the stored chunks, and their embedding vectors.
"""
from __future__ import annotations

import json
import re
import shutil
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Optional

from . import documents as documents_agent
from .embeddings import EMBED_DIMENSIONS, EMBED_MODEL, get_embeddings

# Persist under backend/data/ so restarts keep the library.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
LIBRARY_DIR = DATA_DIR / "library"
QDRANT_DIR = DATA_DIR / "qdrant"
CATALOG_PATH = DATA_DIR / "catalog.json"

COLLECTION_NAME = "academic_library"
DISTANCE = "Cosine"

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150

# LangChain stores the chunk under this payload key and its metadata nested
# under this one, so Qdrant filters address fields as "metadata.<field>".
CONTENT_KEY = "page_content"
METADATA_KEY = "metadata"


def _ensure_dirs() -> None:
    LIBRARY_DIR.mkdir(parents=True, exist_ok=True)
    QDRANT_DIR.mkdir(parents=True, exist_ok=True)
    if not CATALOG_PATH.exists():
        CATALOG_PATH.write_text(json.dumps({"docs": []}, indent=2), encoding="utf-8")


def _load_catalog() -> dict:
    _ensure_dirs()
    try:
        return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"docs": []}


def _save_catalog(catalog: dict) -> None:
    _ensure_dirs()
    CATALOG_PATH.write_text(json.dumps(catalog, indent=2), encoding="utf-8")


def _sanitize_folder(folder: Optional[str]) -> str:
    raw = (folder or "").strip().replace("\\", "/")
    parts = [re.sub(r"[^\w.\- ]+", "", p).strip() for p in raw.split("/") if p.strip()]
    return "/".join(parts)


@lru_cache(maxsize=1)
def get_client():
    """
    Cached embedded Qdrant client. Cached because local mode locks the storage
    directory - a second client would fail to open it.
    """
    from qdrant_client import QdrantClient

    _ensure_dirs()
    return QdrantClient(path=str(QDRANT_DIR))


def _ensure_collection():
    from qdrant_client import models

    client = get_client()
    if not client.collection_exists(COLLECTION_NAME):
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=models.VectorParams(
                size=EMBED_DIMENSIONS,
                distance=models.Distance.COSINE,
            ),
        )
    return client


@lru_cache(maxsize=1)
def get_vectorstore():
    """Cached LangChain wrapper around the Qdrant collection."""
    from langchain_qdrant import QdrantVectorStore

    return QdrantVectorStore(
        client=_ensure_collection(),
        collection_name=COLLECTION_NAME,
        embedding=get_embeddings(),
        content_payload_key=CONTENT_KEY,
        metadata_payload_key=METADATA_KEY,
    )


def _split(text: str) -> list[str]:
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    return [c.strip() for c in splitter.split_text(text or "") if c.strip()]


def _point_id(doc_id: str, index: int) -> str:
    """
    Qdrant point ids must be UUIDs or unsigned ints, so chunk ids are derived
    deterministically from (doc_id, index) rather than stored separately.
    """
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{COLLECTION_NAME}/{doc_id}/{index}"))


def _doc_filter(doc_ids: Optional[list[str]] = None):
    """Qdrant payload filter restricting a search to specific documents."""
    from qdrant_client import models

    if not doc_ids:
        return None
    return models.Filter(
        must=[
            models.FieldCondition(
                key=f"{METADATA_KEY}.doc_id",
                match=models.MatchAny(any=list(doc_ids)),
            )
        ]
    )


def _in_folder(value: Optional[str], folder_path: str) -> bool:
    """A folder scope includes its subfolders, so this is a prefix test."""
    if not folder_path:
        return True
    value = value or ""
    return value == folder_path or value.startswith(folder_path + "/")


def ingest_bytes(filename: str, data: bytes, folder: Optional[str] = None) -> dict:
    """Extract -> split -> embed -> upsert -> catalog. Returns the new entry."""
    extracted = documents_agent.extract_text(filename, data)
    folder_path = _sanitize_folder(folder)
    doc_id = uuid.uuid4().hex[:12]
    safe_name = Path(extracted["filename"]).name

    rel_dir = LIBRARY_DIR / folder_path if folder_path else LIBRARY_DIR
    rel_dir.mkdir(parents=True, exist_ok=True)
    # Prefix with the id so same-named files in one folder don't clobber.
    dest = rel_dir / f"{doc_id}_{safe_name}"
    dest.write_bytes(data)

    chunks = _split(extracted["text"])
    if not chunks:
        raise documents_agent.DocumentError("No chunks produced from that document.")

    metadatas = [
        {
            "doc_id": doc_id,
            "filename": safe_name,
            "folder": folder_path,
            "chunk_index": i,
        }
        for i in range(len(chunks))
    ]

    get_vectorstore().add_texts(
        texts=chunks,
        metadatas=metadatas,
        ids=[_point_id(doc_id, i) for i in range(len(chunks))],
    )

    entry = {
        "id": doc_id,
        "name": safe_name,
        "folder": folder_path,
        "chars": extracted["chars"],
        "chunks": len(chunks),
        "source": extracted["source"],
        "truncated": extracted["truncated"],
        "path": str(dest.relative_to(DATA_DIR)),
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    catalog = _load_catalog()
    catalog["docs"].append(entry)
    _save_catalog(catalog)
    return entry


def list_docs() -> list[dict]:
    return list(_load_catalog().get("docs") or [])


def is_empty() -> bool:
    return not list_docs()


def build_tree() -> dict:
    """
    Nested folder/file tree for the frontend file browser.
    Folders are dicts with children; files are leaf nodes with doc metadata.
    """
    root: dict = {"type": "folder", "name": "", "path": "", "children": {}}
    for doc in list_docs():
        folder = doc.get("folder") or ""
        node = root
        if folder:
            walk: list[str] = []
            for part in folder.split("/"):
                walk.append(part)
                path = "/".join(walk)
                kids = node["children"]
                if part not in kids:
                    kids[part] = {"type": "folder", "name": part, "path": path, "children": {}}
                node = kids[part]
        node["children"][doc["name"]] = {
            "type": "file",
            "name": doc["name"],
            "id": doc["id"],
            "folder": doc.get("folder") or "",
            "chunks": doc.get("chunks", 0),
            "chars": doc.get("chars", 0),
            "source": doc.get("source"),
            "uploaded_at": doc.get("uploaded_at"),
        }
    return {"tree": root, "docs": list_docs(), "count": len(list_docs())}


def delete_doc(doc_id: str) -> bool:
    from qdrant_client import models

    catalog = _load_catalog()
    docs = catalog.get("docs") or []
    match = next((d for d in docs if d["id"] == doc_id), None)
    if not match:
        return False

    # Deleting by payload filter rather than by id keeps this correct even if
    # the recorded chunk count and the stored points ever disagree.
    try:
        get_client().delete(
            collection_name=COLLECTION_NAME,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key=f"{METADATA_KEY}.doc_id",
                            match=models.MatchValue(value=doc_id),
                        )
                    ]
                )
            ),
        )
    except Exception:
        pass

    stored = DATA_DIR / match.get("path", "")
    if stored.exists() and stored.is_file():
        stored.unlink()

    catalog["docs"] = [d for d in docs if d["id"] != doc_id]
    _save_catalog(catalog)
    return True


def delete_folder(folder: str) -> int:
    """Delete every document under a folder path (prefix match). Returns count."""
    folder_path = _sanitize_folder(folder)
    if not folder_path:
        return 0
    removed = 0
    for doc in list(list_docs()):
        f = doc.get("folder") or ""
        if f == folder_path or f.startswith(folder_path + "/"):
            if delete_doc(doc["id"]):
                removed += 1
    target = LIBRARY_DIR / folder_path
    if target.exists() and target.is_dir():
        shutil.rmtree(target, ignore_errors=True)
    return removed


def retrieve(
    query: str,
    top_k: int = 5,
    doc_ids: Optional[list[str]] = None,
    folder: Optional[str] = None,
) -> list[dict]:
    """
    Vector similarity search. Returns [{text, filename, folder, doc_id,
    chunk_index, score}, ...] ordered most-relevant first.
    """
    query = (query or "").strip()
    if not query or is_empty():
        return []

    folder_path = _sanitize_folder(folder) if folder else ""
    # Over-fetch when scoping by folder, since the prefix test below can only
    # be applied after the payloads come back.
    fetch_k = top_k * 4 if folder_path else top_k

    try:
        results = get_vectorstore().similarity_search_with_score(
            query, k=fetch_k, filter=_doc_filter(doc_ids)
        )
    except Exception:
        return []

    out: list[dict] = []
    for doc, score in results:
        meta = doc.metadata or {}
        if not _in_folder(meta.get("folder"), folder_path):
            continue
        out.append(
            {
                "text": doc.page_content,
                "filename": meta.get("filename") or "document",
                "folder": meta.get("folder") or "",
                "doc_id": meta.get("doc_id"),
                "chunk_index": meta.get("chunk_index"),
                "score": round(float(score), 4),
            }
        )
        if len(out) >= top_k:
            break
    return out


def stats() -> dict:
    docs = list_docs()
    return {
        "documents": len(docs),
        "chunks": sum(int(d.get("chunks") or 0) for d in docs),
        "vector_db": "Qdrant (embedded)",
        "embeddings": EMBED_MODEL,
        "path": str(QDRANT_DIR),
    }


def _points_for(doc_id: str) -> int:
    from qdrant_client import models

    try:
        result = get_client().count(
            collection_name=COLLECTION_NAME,
            count_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key=f"{METADATA_KEY}.doc_id",
                        match=models.MatchValue(value=doc_id),
                    )
                ]
            ),
            exact=True,
        )
        return int(result.count)
    except Exception:
        return 0


def needs_reconcile() -> bool:
    """
    True when the catalog lists documents the vector store doesn't have. This
    happens after the embedding model or vector backend changes, since old
    vectors aren't readable by the new one.

    Deliberately cheap: it never loads the embedding model, so it's safe to
    call on every startup.
    """
    docs = list_docs()
    if not docs:
        return False
    try:
        return (_ensure_collection().get_collection(COLLECTION_NAME).points_count or 0) == 0
    except Exception:
        return False


def reconcile() -> dict:
    """
    Re-embeds any catalogued document that has no vectors, using the original
    file kept in data/library. Lets a backend swap rebuild itself instead of
    silently retrieving nothing (or forcing the student to re-upload).
    """
    rebuilt, failed = [], []
    for doc in list_docs():
        if _points_for(doc["id"]):
            continue
        source = DATA_DIR / (doc.get("path") or "")
        if not source.is_file():
            failed.append({"name": doc.get("name"), "reason": "original file missing"})
            continue
        try:
            extracted = documents_agent.extract_text(doc["name"], source.read_bytes())
            chunks = _split(extracted["text"])
            if not chunks:
                failed.append({"name": doc.get("name"), "reason": "no chunks"})
                continue
            get_vectorstore().add_texts(
                texts=chunks,
                metadatas=[
                    {
                        "doc_id": doc["id"],
                        "filename": doc["name"],
                        "folder": doc.get("folder") or "",
                        "chunk_index": i,
                    }
                    for i in range(len(chunks))
                ],
                ids=[_point_id(doc["id"], i) for i in range(len(chunks))],
            )
            doc["chunks"] = len(chunks)
            rebuilt.append({"name": doc["name"], "chunks": len(chunks)})
        except Exception as exc:
            failed.append({"name": doc.get("name"), "reason": str(exc)})

    if rebuilt:
        catalog = _load_catalog()
        by_id = {d["name"]: d for d in rebuilt}
        for entry in catalog.get("docs") or []:
            if entry["name"] in by_id:
                entry["chunks"] = by_id[entry["name"]]["chunks"]
        _save_catalog(catalog)

    return {"rebuilt": rebuilt, "failed": failed}


# --- Vector DB inspection ----------------------------------------------------
# These back the frontend's "Vector DB" view, so the store isn't a black box:
# the collection config and the actual stored vectors are both visible.


def collection_info() -> dict:
    """Live collection config and point count, read from Qdrant itself."""
    try:
        client = _ensure_collection()
        info = client.get_collection(COLLECTION_NAME)
        params = info.config.params.vectors
        return {
            "engine": "Qdrant",
            "mode": "embedded (on-disk)",
            "collection": COLLECTION_NAME,
            "status": str(getattr(info, "status", "") or "ready"),
            "points": info.points_count or 0,
            "vectors": info.vectors_count or info.points_count or 0,
            "dimensions": getattr(params, "size", EMBED_DIMENSIONS),
            "distance": str(getattr(params, "distance", DISTANCE)).split(".")[-1].title(),
            "embedding_model": EMBED_MODEL,
            "path": str(QDRANT_DIR),
            "chunk_size": CHUNK_SIZE,
            "chunk_overlap": CHUNK_OVERLAP,
            "documents": len(list_docs()),
        }
    except Exception as exc:
        return {
            "engine": "Qdrant",
            "collection": COLLECTION_NAME,
            "error": f"Could not read collection: {exc}",
            "points": 0,
            "dimensions": EMBED_DIMENSIONS,
            "embedding_model": EMBED_MODEL,
        }


def list_points(
    limit: int = 50,
    doc_ids: Optional[list[str]] = None,
    folder: Optional[str] = None,
    vector_preview: int = 8,
) -> dict:
    """
    Scrolls stored points out of Qdrant so the UI can show the real rows:
    payload metadata, the chunk text, and the head of each embedding vector.
    """
    limit = max(1, min(int(limit or 50), 200))
    folder_path = _sanitize_folder(folder) if folder else ""
    try:
        client = _ensure_collection()
        points, _ = client.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter=_doc_filter(doc_ids),
            limit=limit * 4 if folder_path else limit,
            with_payload=True,
            with_vectors=True,
        )
    except Exception as exc:
        return {"points": [], "count": 0, "error": f"Could not read points: {exc}"}

    rows = []
    for p in points:
        payload = p.payload or {}
        meta = payload.get(METADATA_KEY) or {}
        if not _in_folder(meta.get("folder"), folder_path):
            continue
        vector = p.vector
        if isinstance(vector, dict):  # named vectors
            vector = next(iter(vector.values()), []) or []
        vector = list(vector or [])
        rows.append(
            {
                "id": str(p.id),
                "doc_id": meta.get("doc_id"),
                "filename": meta.get("filename") or "document",
                "folder": meta.get("folder") or "",
                "chunk_index": meta.get("chunk_index"),
                "text": payload.get(CONTENT_KEY) or "",
                "dimensions": len(vector),
                "vector_preview": [round(float(v), 4) for v in vector[:vector_preview]],
            }
        )

    rows.sort(key=lambda r: (r["filename"], r.get("chunk_index") or 0))
    rows = rows[:limit]
    return {"points": rows, "count": len(rows)}
