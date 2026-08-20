# Unified Agent Gateway

**One API contract over agents built in any framework.** Build your agent however
you like (LangGraph, CrewAI, Strands, or plain Python), wrap it in a thin
adapter, register it, and every agent becomes reachable through the *same*
invocation endpoint, the *same* request/response payload, the *same* streaming
format, and the *same* memory + observability model.

## Why

There's a recurring pattern in software: first the "building" problem gets
solved, then the constraint flips to **deployment**. Neural-network frameworks
(PyTorch, TensorFlow) matured, and the pain moved to shipping models across
different runtimes — which is what ONNX standardized. Agents are at the same
inflection point. Frameworks like LangGraph, CrewAI, and Strands make *building*
an agent straightforward; the hard part is now everything *after* building:
deployment, streaming, memory, observability, and a stable API surface.

Those are infrastructure problems, not agent problems — yet teams keep solving
them from scratch, once per framework. When different teams pick different
frameworks, the consuming app ends up maintaining a different integration,
payload, and streaming implementation for each one.

This project applies the "ONNX for agents" idea: **keep building decoupled from
deployment.** A frontend hits one endpoint and gets one response shape; it never
needs to know whether the agent behind it was built with LangGraph, CrewAI, or
something custom. This repo is a compact, runnable reference implementation of
that unified layer, built on FastAPI.

It is inspired by open runtimes that take this approach — most directly
[xpander.ai](https://github.com/xpander-ai/xpander.ai), which serves agents from
any framework behind a unified API — and it integrates with the agent frameworks
themselves:
[CrewAI](https://github.com/crewAIInc/crewAI),
[LangGraph](https://github.com/langchain-ai/langgraph), and
[Strands Agents](https://github.com/strands-agents/sdk-python).

## What you get

- **Unified invocation** — `POST /agents/{agent_id}/invoke` with one request and
  one response model for every agent.
- **Unified streaming** — `POST /agents/{agent_id}/invoke/stream` emits the same
  Server-Sent Events (`start` / `thinking` / `tool_call` / `token` / `final`)
  regardless of framework, for a real-time "thinking" UX.
- **Session/user memory** — conversation state scoped by `(user_id, session_id)`;
  sessions never leak into one another.
- **Observability** — every call is traced (latency, tokens, tools, status) and
  readable at `GET /traces`.
- **Framework adapters** — a tiny `BaseAgentAdapter` seam. A **zero-dependency**
  built-in agent runs the whole thing with no keys and no network; CrewAI,
  LangGraph, and Strands adapters register automatically *only if installed*.

## The unified contract

Request (`InvokeRequest`) — same for every agent:

```json
{ "input": "what is 21 * 2", "user_id": "u1", "session_id": "s1", "output_format": "text" }
```

Response (`InvokeResponse`) — same for every agent:

```json
{
  "agent_id": "demo", "framework": "builtin",
  "session_id": "s1", "user_id": "u1",
  "result": "The answer is 42.",
  "tokens": {"prompt_tokens": 4, "completion_tokens": 8, "total_tokens": 12},
  "used_tools": ["calculator"], "latency_ms": 1.2
}
```

Internally, each adapter receives a `Task` (input + memory + config) and fills in
`result`, `tokens`, and `used_tools`. That "task in / task out" seam is the only
thing a new framework integration has to implement.

## Code map

```
unified-agent-gateway/
├── run.py                        # launch uvicorn (python run.py)
├── requirements.txt              # light core deps (fastapi, uvicorn, httpx, pydantic, pytest)
├── requirements-frameworks.txt   # OPTIONAL heavy deps (crewai / langgraph / strands)
├── .env.example                  # all env vars optional; core needs none
├── gateway/
│   ├── __init__.py               # package exports
│   ├── models.py                 # the unified contract: InvokeRequest/Response, Task, Event, Tokens
│   ├── base.py                   # BaseAgentAdapter: run() + default stream() every adapter implements
│   ├── registry.py               # AgentRegistry: agent_id -> adapter; powers routing & discovery
│   ├── memory.py                 # SessionMemory: (user_id, session_id)-scoped conversation store
│   ├── observability.py          # Tracer: rolling in-memory trace + structured logging
│   ├── streaming.py              # sse_format(): render an Event as one SSE frame
│   ├── app.py                    # FastAPI app + all routes; wires registry/memory/tracer together
│   └── adapters/
│       ├── __init__.py           # discover_and_register(): demo always; frameworks if importable
│       ├── demo_agent.py         # built-in zero-dep agent (thinking + calculator tool + memory)
│       ├── crewai_adapter.py     # OPTIONAL, try-imported CrewAI integration
│       ├── langgraph_adapter.py  # OPTIONAL, try-imported LangGraph integration
│       └── strands_adapter.py    # OPTIONAL, try-imported Strands integration
├── examples/
│   ├── demo.py                   # fully OFFLINE walkthrough via TestClient (no server/keys)
│   ├── client.py                 # httpx client for a running server
│   └── curl_examples.sh          # the same calls with curl
└── tests/
    └── test_gateway.py           # offline test-suite (light deps only)
```

| File | Responsibility |
| --- | --- |
| `gateway/models.py` | Defines the single request/response/streaming/task schema shared by every agent. |
| `gateway/base.py` | `BaseAgentAdapter` — the contract a framework integration implements (`run`, optional `stream`). |
| `gateway/registry.py` | Maps `agent_id` → adapter; the API routes and `/agents` discovery read from it. |
| `gateway/memory.py` | Per-`(user_id, session_id)` conversation memory with isolation between sessions. |
| `gateway/observability.py` | Records one trace per invocation and logs a structured line. |
| `gateway/streaming.py` | Serializes `Event`s into the unified SSE wire format. |
| `gateway/app.py` | FastAPI routes; orchestrates build-task → run/stream → persist memory → trace → respond. |
| `gateway/adapters/__init__.py` | Registers the built-in demo always, and each framework adapter only if its package imports. |
| `gateway/adapters/demo_agent.py` | Zero-dependency reference agent proving streaming + tools + memory end to end. |
| `gateway/adapters/*_adapter.py` | Optional, dependency-guarded CrewAI / LangGraph / Strands integrations. |

## Architecture / data flow

```mermaid
flowchart TD
    FE["Frontend / caller<br/>(one endpoint, one payload)"]
    subgraph GW["FastAPI gateway (gateway/app.py)"]
        R["AgentRegistry<br/>route by agent_id"]
        M["SessionMemory<br/>(user_id, session_id)"]
        T["Tracer<br/>latency / tokens / tools"]
    end
    subgraph AD["Adapters (BaseAgentAdapter)"]
        D["demo (builtin, zero-dep)"]
        C["crewai-demo (optional)"]
        L["langgraph-demo (optional)"]
        S["strands-demo (optional)"]
    end

    FE -->|"POST /agents/{id}/invoke(/stream)"| GW
    GW --> R
    R --> AD
    M -->|"load history"| GW
    AD -->|"Task: result, tokens, used_tools"| GW
    GW -->|"append turn"| M
    GW --> T
    GW -->|"InvokeResponse or SSE stream"| FE
```

Per request the gateway: builds a `Task` from the request plus loaded memory →
calls the adapter's `run` (or iterates `stream`) → persists the turn to memory →
records a trace → returns a unified `InvokeResponse` (or an SSE stream). The
adapter is the only framework-specific piece; everything around it is shared.

## Run it

### 1. Install (light core only)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Offline demo — no server, no network, no keys

```bash
python examples/demo.py
```

### 3. Tests

```bash
pytest -q
```

### 4. Serve the API

```bash
python run.py            # http://127.0.0.1:8000  (docs at /docs)
```

Then, in another shell:

```bash
python examples/client.py        # or: bash examples/curl_examples.sh
```

### 5. (Optional) enable a real framework agent

```bash
pip install langgraph            # or: pip install -r requirements-frameworks.txt
# some frameworks also need an LLM key, e.g. export OPENAI_API_KEY=...
python run.py
python examples/client.py langgraph-demo
```

The new agent shows up in `GET /agents` and answers on the **same** endpoints as
the built-in one — no change to any consuming code.

## Extending: add your own agent

```python
from gateway.base import BaseAgentAdapter
from gateway.models import Task, Tokens

class MyAgent(BaseAgentAdapter):
    agent_id = "my-agent"
    framework = "custom"
    description = "My agent, served through the unified API."

    async def run(self, task: Task) -> None:
        task.result = f"handled: {task.to_message()}"
        task.used_tools = []
        task.tokens = Tokens()
```

Register it (e.g. in `gateway/adapters/__init__.py` via `registry.register(MyAgent())`)
and it is immediately invokable at `/agents/my-agent/invoke` with the same
contract, streaming, memory, and tracing as every other agent.
