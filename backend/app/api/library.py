"""
Document library + RAG API.

Upload files into a folder path, browse them as a tree, delete them, run a
retrieval query against the Qdrant vector store, inspect the vector database
itself (collection config and the stored points/embeddings), and get suggested
starter questions derived from what has been uploaded.
"""
from typing import Optional

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel

from ..agents import documents as documents_agent
from ..agents import rag_store, suggestions as suggestions_agent

router = APIRouter(prefix="/api/library", tags=["library"])

MAX_UPLOAD_BYTES = 8 * 1024 * 1024


class RetrieveRequest(BaseModel):
    query: str
    top_k: int = 5
    doc_ids: Optional[list[str]] = None
    folder: Optional[str] = None


@router.get("/tree")
async def library_tree():
    return rag_store.build_tree()


@router.get("/stats")
async def library_stats():
    return rag_store.stats()


@router.post("/upload")
async def library_upload(
    file: UploadFile = File(...),
    folder: str = Form(""),
):
    try:
        data = await file.read()
        if len(data) > MAX_UPLOAD_BYTES:
            return {
                "error": (
                    f"File is too large ({len(data) // (1024 * 1024)} MB). "
                    f"Max is {MAX_UPLOAD_BYTES // (1024 * 1024)} MB."
                )
            }
        entry = rag_store.ingest_bytes(file.filename or "upload", data, folder=folder)
        return {"ok": True, "doc": entry, "stats": rag_store.stats()}
    except documents_agent.DocumentError as exc:
        return {"error": str(exc)}
    except Exception as exc:  # pragma: no cover
        return {"error": f"Ingest failed: {exc}"}


@router.delete("/docs/{doc_id}")
async def library_delete_doc(doc_id: str):
    ok = rag_store.delete_doc(doc_id)
    if not ok:
        return {"error": f"No document with id '{doc_id}'."}
    return {"ok": True, "stats": rag_store.stats()}


@router.delete("/folders")
async def library_delete_folder(folder: str):
    removed = rag_store.delete_folder(folder)
    return {"ok": True, "removed": removed, "stats": rag_store.stats()}


@router.post("/retrieve")
async def library_retrieve(payload: RetrieveRequest):
    hits = rag_store.retrieve(
        payload.query,
        top_k=max(1, min(payload.top_k or 5, 12)),
        doc_ids=payload.doc_ids,
        folder=payload.folder,
    )
    return {"query": payload.query, "hits": hits, "count": len(hits)}


@router.get("/collection")
async def library_collection():
    """Live Qdrant collection config, for the Vector DB view in the UI."""
    return rag_store.collection_info()


@router.get("/points")
async def library_points(limit: int = 50, folder: Optional[str] = None):
    """
    The actual rows stored in Qdrant: payload metadata, chunk text, and the
    head of each embedding vector.
    """
    return rag_store.list_points(limit=limit, folder=folder)


@router.get("/suggestions")
async def library_suggestions(
    limit: int = 6,
    doc_ids: Optional[str] = None,
    folder: Optional[str] = None,
    pattern: Optional[str] = None,
):
    """
    Starter questions for the active workflow pattern, each paired with the
    passage retrieval returns from the scoped library. `pattern` is one of:
    auto, chaining, routing, sectioning, voting, orchestrator, evaluator.
    """
    ids = [i for i in (doc_ids or "").split(",") if i.strip()] or None
    if pattern:
        return suggestions_agent.build_pattern_suggestions(
            pattern=pattern, doc_ids=ids, folder=folder, limit=min(limit, 5)
        )
    return suggestions_agent.build_suggestions(doc_ids=ids, folder=folder, limit=limit)
