"""Optional LangGraph adapter (behind a try-import).

Install:  pip install langgraph
Upstream: https://github.com/langchain-ai/langgraph

Registered only when `langgraph` is importable. Demonstrates wrapping a compiled
LangGraph state machine so it answers on the same unified endpoint as every
other agent. The graph here is deliberately trivial (no LLM/key required) so it
can be swapped for your real graph without touching the gateway.
"""
from __future__ import annotations

from ..base import BaseAgentAdapter
from ..models import Task, Tokens

try:
    from typing_extensions import TypedDict

    from langgraph.graph import END, START, StateGraph

    HAS_LANGGRAPH = True
except Exception:  # pragma: no cover - only exercised when langgraph is installed
    HAS_LANGGRAPH = False


if HAS_LANGGRAPH:

    class _State(TypedDict):
        input: str
        output: str


class LangGraphAgent(BaseAgentAdapter):
    agent_id = "langgraph-demo"
    framework = "langgraph"
    description = "A LangGraph state machine exposed through the unified API (optional dependency)."

    def __init__(self) -> None:
        if not HAS_LANGGRAPH:
            raise RuntimeError("langgraph is not installed")

        graph = StateGraph(_State)

        def respond(state: "_State") -> dict:
            return {"output": f"[langgraph] processed: {state['input']}"}

        graph.add_node("respond", respond)
        graph.add_edge(START, "respond")
        graph.add_edge("respond", END)
        self._graph = graph.compile()

    async def run(self, task: Task) -> None:
        out = self._graph.invoke({"input": task.to_message(), "output": ""})
        task.result = out["output"]
        task.used_tools = ["langgraph"]
        task.tokens = Tokens()
