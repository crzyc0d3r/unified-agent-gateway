"""In-memory registry mapping agent_id -> adapter instance."""
from __future__ import annotations

from .base import BaseAgentAdapter


class AgentRegistry:
    """Holds every deployed agent. The unified API routes by `agent_id`."""

    def __init__(self) -> None:
        self._agents: dict[str, BaseAgentAdapter] = {}

    def register(self, adapter: BaseAgentAdapter) -> None:
        if adapter.agent_id in self._agents:
            raise ValueError(f"agent_id already registered: {adapter.agent_id}")
        self._agents[adapter.agent_id] = adapter

    def get(self, agent_id: str) -> BaseAgentAdapter:
        if agent_id not in self._agents:
            raise KeyError(agent_id)
        return self._agents[agent_id]

    def list(self) -> list[dict]:
        return [
            {
                "agent_id": adapter.agent_id,
                "framework": adapter.framework,
                "description": adapter.description,
            }
            for adapter in self._agents.values()
        ]

    def __contains__(self, agent_id: str) -> bool:
        return agent_id in self._agents

    def __len__(self) -> int:
        return len(self._agents)
