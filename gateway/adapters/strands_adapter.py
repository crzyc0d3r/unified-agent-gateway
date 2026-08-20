"""Optional Strands Agents adapter (behind a try-import).

Install:  pip install strands-agents   (and configure a model provider/key)
Upstream: https://github.com/strands-agents/sdk-python

Registered only when `strands` is importable. Shows a Strands agent served on the
same unified endpoint as every other agent.
"""
from __future__ import annotations

from ..base import BaseAgentAdapter
from ..models import Task, Tokens

try:
    from strands import Agent

    HAS_STRANDS = True
except Exception:  # pragma: no cover - only exercised when strands is installed
    HAS_STRANDS = False


class StrandsAgent(BaseAgentAdapter):
    agent_id = "strands-demo"
    framework = "strands"
    description = "A Strands agent exposed through the unified API (optional dependency)."

    def __init__(self) -> None:
        if not HAS_STRANDS:
            raise RuntimeError("strands-agents is not installed")
        self._agent = Agent()

    async def run(self, task: Task) -> None:
        result = self._agent(task.to_message())
        task.result = str(result)
        task.used_tools = ["strands"]
        task.tokens = Tokens()
