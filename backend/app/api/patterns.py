"""
The six pattern endpoints.

Each runs the pattern's compiled LangGraph, which begins with the agentic RAG
subgraph - so any pattern answers from the student's uploaded documents when
the library has relevant material, and from general knowledge when it doesn't.
Progress streams out as Server-Sent Events so the UI diagram lights up live.
"""
import asyncio

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from ..agents.events import EventBus
from ..graphs import dispatch
from ..providers.base import ProviderError
from ..providers.factory import get_chat_model
from ..schemas import (
    ChainingRequest,
    EvaluatorRequest,
    OrchestratorRequest,
    RoutingRequest,
    SectioningRequest,
    VotingRequest,
)

router = APIRouter(prefix="/api", tags=["patterns"])


def stream_pattern(pattern: str, payload, question: str):
    """
    Runs a pattern graph as a background task and streams its EventBus out as
    SSE. Errors are emitted on the `final` node so the UI can render them in
    place instead of the stream dying silently.
    """
    bus = EventBus()

    async def runner():
        try:
            chat = get_chat_model(payload.provider, payload.model)
            config = dispatch.build_config(
                bus,
                chat,
                use_rag=payload.use_rag,
                top_k=payload.top_k,
                doc_ids=payload.doc_ids,
                folder=payload.folder,
                provider=payload.provider,
                model=(payload.model or "").strip() or None,
            )
            await dispatch.run_pattern(pattern, {"question": question}, config)
        except ProviderError as exc:
            await bus.emit(node="final", status="error", output=str(exc))
        except Exception as exc:  # pragma: no cover - defensive catch-all
            await bus.emit(node="final", status="error", output=f"Unexpected error: {exc}")
        finally:
            await bus.close()

    task = asyncio.create_task(runner())

    async def gen():
        async for chunk in bus.sse_stream():
            yield chunk
        await task  # propagate any exception from the background task

    return StreamingResponse(gen(), media_type="text/event-stream")


@router.post("/chaining")
async def run_chaining(payload: ChainingRequest):
    return stream_pattern("chaining", payload, payload.content)


@router.post("/routing")
async def run_routing(payload: RoutingRequest):
    return stream_pattern("routing", payload, payload.query)


@router.post("/sectioning")
async def run_sectioning(payload: SectioningRequest):
    return stream_pattern("sectioning", payload, payload.document)


@router.post("/voting")
async def run_voting(payload: VotingRequest):
    return stream_pattern("voting", payload, payload.question)


@router.post("/orchestrator")
async def run_orchestrator(payload: OrchestratorRequest):
    return stream_pattern("orchestrator", payload, payload.task)


@router.post("/evaluator")
async def run_evaluator(payload: EvaluatorRequest):
    return stream_pattern("evaluator", payload, payload.task)
