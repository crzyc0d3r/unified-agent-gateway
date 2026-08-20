"""Adapter base class - the seam between the gateway and any agent framework."""
from __future__ import annotations

from typing import AsyncIterator

from .models import Event, EventType, Task


class BaseAgentAdapter:
    """Every framework integration subclasses this.

    Implement `run` at minimum. `stream` has a sensible default (start -> thinking
    -> run -> final); adapters that can stream natively (like the built-in demo
    agent) override it to emit token/thinking events as work happens.

    Set these class attributes on subclasses:
      * agent_id    - unique id used in the URL, e.g. /agents/<agent_id>/invoke
      * framework   - the framework name, surfaced for discovery/observability
      * description - human-readable summary shown by GET /agents
    """

    agent_id: str = "base"
    framework: str = "custom"
    description: str = ""

    async def run(self, task: Task) -> None:
        """Execute the agent and populate task.result / tokens / used_tools."""
        raise NotImplementedError

    async def stream(self, task: Task) -> AsyncIterator[Event]:
        """Default streaming wrapper for adapters that do not stream natively."""
        seq = 0
        yield Event(
            type=EventType.start,
            seq=seq,
            data={"agent_id": self.agent_id, "framework": self.framework},
        )
        seq += 1
        yield Event(type=EventType.thinking, seq=seq, data={"text": "Running agent..."})
        await self.run(task)
        seq += 1
        yield Event(
            type=EventType.final,
            seq=seq,
            data={
                "result": task.result,
                "used_tools": task.used_tools,
                "tokens": task.tokens.model_dump(),
            },
        )
