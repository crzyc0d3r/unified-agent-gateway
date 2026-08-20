"""FastAPI application exposing the unified agent API.

Routes (identical shape for every agent, whatever framework built it):
  GET  /health                          - liveness + agent count
  GET  /agents                          - discover deployed agents & frameworks
  POST /agents/{agent_id}/invoke        - unified request/response
  POST /agents/{agent_id}/invoke/stream - unified SSE streaming
  GET  /sessions                        - inspect session/user memory
  GET  /traces                          - recent invocation traces (observability)
"""
from __future__ import annotations

import logging
import time

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from .adapters import discover_and_register
from .memory import SessionMemory
from .models import (
    Event,
    EventType,
    InvokeRequest,
    InvokeResponse,
    Message,
    Role,
    Task,
)
from .observability import Tracer
from .registry import AgentRegistry
from .streaming import sse_format

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)


def create_app() -> FastAPI:
    app = FastAPI(
        title="Unified Agent Gateway",
        version="1.0.0",
        description="One API contract over agents built in any framework.",
    )

    registry = discover_and_register(AgentRegistry())
    memory = SessionMemory()
    tracer = Tracer()

    app.state.registry = registry
    app.state.memory = memory
    app.state.tracer = tracer

    def build_task(agent, req: InvokeRequest):
        session_id = req.session_id or "default"
        history = memory.get(req.user_id, session_id)
        turn = req.as_messages()
        task = Task(
            agent_id=agent.agent_id,
            session_id=session_id,
            user_id=req.user_id,
            messages=history + turn,
            configuration=req.configuration,
            output_format=req.output_format,
        )
        return task, session_id, turn

    def persist(user_id: str, session_id: str, turn, result) -> None:
        memory.append(user_id, session_id, *turn)
        memory.append(user_id, session_id, Message(role=Role.assistant, content=str(result)))

    @app.get("/health")
    async def health():
        return {"status": "ok", "agents": len(registry)}

    @app.get("/agents")
    async def list_agents():
        return {"agents": registry.list()}

    @app.get("/sessions")
    async def sessions():
        return {"sessions": memory.sessions()}

    @app.get("/traces")
    async def traces(limit: int = 50):
        return {"traces": tracer.recent(limit)}

    @app.post("/agents/{agent_id}/invoke", response_model=InvokeResponse)
    async def invoke(agent_id: str, req: InvokeRequest):
        try:
            agent = registry.get(agent_id)
        except KeyError:
            raise HTTPException(status_code=404, detail=f"unknown agent: {agent_id}")

        task, session_id, turn = build_task(agent, req)
        start = time.perf_counter()
        try:
            await agent.run(task)
        except Exception as exc:  # surface adapter failures as 500s, still traced
            tracer.record(
                agent_id=agent_id,
                framework=agent.framework,
                status="error",
                latency_ms=(time.perf_counter() - start) * 1000,
                error=str(exc),
            )
            raise HTTPException(status_code=500, detail=str(exc))

        latency = (time.perf_counter() - start) * 1000
        persist(req.user_id, session_id, turn, task.result)
        tracer.record(
            agent_id=agent_id,
            framework=agent.framework,
            status="ok",
            latency_ms=latency,
            total_tokens=task.tokens.total_tokens,
            used_tools=task.used_tools,
        )
        return InvokeResponse(
            agent_id=agent_id,
            framework=agent.framework,
            session_id=session_id,
            user_id=req.user_id,
            result=task.result,
            tokens=task.tokens,
            used_tools=task.used_tools,
            latency_ms=latency,
        )

    @app.post("/agents/{agent_id}/invoke/stream")
    async def invoke_stream(agent_id: str, req: InvokeRequest):
        try:
            agent = registry.get(agent_id)
        except KeyError:
            raise HTTPException(status_code=404, detail=f"unknown agent: {agent_id}")

        task, session_id, turn = build_task(agent, req)

        async def event_stream():
            start = time.perf_counter()
            status = "ok"
            try:
                async for event in agent.stream(task):
                    yield sse_format(event)
            except Exception as exc:  # emit a terminal error frame, keep stream valid
                status = "error"
                yield sse_format(Event(type=EventType.error, data={"error": str(exc)}))

            latency = (time.perf_counter() - start) * 1000
            if status == "ok":
                persist(req.user_id, session_id, turn, task.result)
            tracer.record(
                agent_id=agent_id,
                framework=agent.framework,
                status=status,
                latency_ms=latency,
                total_tokens=task.tokens.total_tokens,
                used_tools=task.used_tools,
            )

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    return app


# Importable ASGI app: `uvicorn gateway.app:app`
app = create_app()
