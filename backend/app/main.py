from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import auto, library, meta, patterns
from .config import settings

app = FastAPI(
    title="Academic Assistant - Workflow Patterns API",
    description="LangGraph implementations of the six Anthropic agentic workflow "
                "patterns, each fused with an agentic-RAG subgraph over a local "
                "Qdrant vector store, plus a one-shot decision-framework "
                "auto-router. Pluggable across OpenAI, Anthropic, and Groq.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(meta.router)
app.include_router(patterns.router)
app.include_router(auto.router)
app.include_router(library.router)


@app.on_event("startup")
async def rebuild_missing_vectors():
    """
    Re-embeds catalogued documents whose vectors are missing - which is the
    state right after the vector backend or embedding model changes. The check
    is cheap and does nothing when the library is empty.
    """
    from .agents import rag_store

    if not rag_store.needs_reconcile():
        return
    result = rag_store.reconcile()
    for doc in result["rebuilt"]:
        print(f"[library] re-embedded {doc['name']} ({doc['chunks']} chunks) into Qdrant")
    for doc in result["failed"]:
        print(f"[library] could not re-embed {doc['name']}: {doc['reason']}")


@app.get("/api/health")
async def health():
    return {"status": "ok"}
