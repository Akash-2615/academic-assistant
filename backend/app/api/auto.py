"""
Auto-Route: the one-shot entry point.

A single prompt goes in and the router graph does everything - applies the
written rulebook to pick a pattern, runs agentic RAG once, executes the chosen
pattern, and adds a second pattern when a combo rule fires. The decision trail
streams live as a `decide` event, so the UI can show *why* a pattern was
picked while the answer is still being produced.
"""
import asyncio

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from ..agents.events import EventBus
from ..graphs import dispatch, router_graph
from ..providers.base import ProviderError
from ..providers.factory import get_chat_model
from ..schemas import AutoRunRequest

router = APIRouter(prefix="/api", tags=["auto"])


def _stream_auto(payload: AutoRunRequest):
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

            initial = {"question": payload.prompt}
            # An explicit override lets the UI re-run one specific pattern
            # while still using the same graph; normally `decide` chooses.
            if payload.primary_pattern:
                initial["primary_pattern"] = dispatch.resolve_key(payload.primary_pattern)
                initial["combo_pattern"] = (
                    dispatch.resolve_key(payload.combo_pattern)
                    if payload.combo_pattern
                    else None
                )

            await router_graph.GRAPH.ainvoke(initial, config=config)
        except ProviderError as exc:
            await bus.emit(node="combo_final", status="error", output=str(exc), phase="error")
        except Exception as exc:  # pragma: no cover
            await bus.emit(
                node="combo_final", status="error",
                output=f"Unexpected error: {exc}", phase="error",
            )
        finally:
            await bus.close()

    task = asyncio.create_task(runner())

    async def gen():
        async for chunk in bus.sse_stream():
            yield chunk
        await task

    return StreamingResponse(gen(), media_type="text/event-stream")


@router.post("/auto")
async def run_auto(payload: AutoRunRequest):
    return _stream_auto(payload)
