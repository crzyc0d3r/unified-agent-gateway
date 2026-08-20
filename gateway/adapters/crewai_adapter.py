"""Optional CrewAI adapter (behind a try-import).

Install:  pip install crewai   (and set an LLM key such as OPENAI_API_KEY)
Upstream: https://github.com/crewAIInc/crewAI

The gateway core, demo, and tests run WITHOUT this package. This adapter is only
registered when `crewai` is importable, showing how a CrewAI crew is exposed
through the exact same unified endpoint as every other agent.
"""
from __future__ import annotations

from ..base import BaseAgentAdapter
from ..models import Task, Tokens

try:
    from crewai import Agent, Crew
    from crewai import Task as CrewTask

    HAS_CREWAI = True
except Exception:  # pragma: no cover - only exercised when crewai is installed
    HAS_CREWAI = False


class CrewAIAgent(BaseAgentAdapter):
    agent_id = "crewai-demo"
    framework = "crewai"
    description = "A CrewAI crew exposed through the unified API (optional dependency)."

    def __init__(self) -> None:
        if not HAS_CREWAI:
            raise RuntimeError("crewai is not installed")
        self._agent = Agent(
            role="Assistant",
            goal="Answer the user's request concisely and accurately.",
            backstory="A helpful crew member.",
            verbose=False,
        )

    async def run(self, task: Task) -> None:
        crew_task = CrewTask(
            description=task.to_message(),
            agent=self._agent,
            expected_output="A concise answer.",
        )
        crew = Crew(agents=[self._agent], tasks=[crew_task], verbose=False)
        output = crew.kickoff()
        task.result = str(output)
        task.used_tools = ["crewai"]
        task.tokens = Tokens()
