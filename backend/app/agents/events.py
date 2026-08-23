"""
Minimal event bus used to stream live node-by-node progress out of a running
LangGraph workflow over Server-Sent Events. Graph nodes pull the bus off the
RunnableConfig and call `await bus.emit(node=..., status=..., output=...,
meta=...)` whenever a step changes state - this is what lets the frontend
diagram light nodes up in real time instead of waiting for the whole graph
to finish.
"""
import asyncio
import json


class EventBus:
    def __init__(self):
        self.queue: asyncio.Queue = asyncio.Queue()

    async def emit(self, **event) -> None:
        await self.queue.put(event)

    async def close(self) -> None:
        await self.queue.put(None)

    async def sse_stream(self):
        while True:
            event = await self.queue.get()
            if event is None:
                break
            yield f"data: {json.dumps(event, default=str)}\n\n"


class PrefixedBus:
    """
    Wraps the outer EventBus so a sub-workflow's node ids don't collide when
    two patterns run back-to-back in a combo, tags each event with which
    phase/pattern it belongs to, and captures the sub-workflow's own "final"
    output so it can be handed to the next phase as input.
    """

    def __init__(self, bus: EventBus, prefix: str, phase_label: str):
        self._bus = bus
        self._prefix = prefix
        self._phase_label = phase_label
        self.final_output = None

    async def emit(self, **event):
        if event.get("node") == "final" and "output" in event:
            self.final_output = event["output"]
        tagged = dict(event)
        tagged["node"] = f"{self._prefix}{event['node']}"
        tagged["phase"] = self._phase_label
        await self._bus.emit(**tagged)
