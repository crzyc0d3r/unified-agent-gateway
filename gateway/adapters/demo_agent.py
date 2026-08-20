"""Built-in, zero-dependency reference agent.

It exists so the whole gateway - discovery, unified invoke, SSE streaming,
session memory, tools, and observability - runs with no external framework, no
API key, and no network. Swap it for a real framework agent behind an adapter
and the API contract stays byte-for-byte identical.

What it demonstrates:
  * streaming "thinking" + token events (SSE)
  * tool use (a tiny built-in calculator)
  * session/user memory (recalls the user's name across turns)
"""
from __future__ import annotations

import asyncio
import re
from typing import AsyncIterator

from ..base import BaseAgentAdapter
from ..models import Event, EventType, Role, Task, Tokens

_ARITHMETIC = re.compile(r"(-?\d+(?:\.\d+)?)\s*([+\-*/])\s*(-?\d+(?:\.\d+)?)")
_NAME = re.compile(r"\bmy name is\s+([A-Za-z][\w'-]*)", re.I)


def _count_tokens(text: str) -> int:
    return max(1, len(re.findall(r"\S+", text or "")))


class DemoAgent(BaseAgentAdapter):
    agent_id = "demo"
    framework = "builtin"
    description = "Zero-dependency reference agent (thinking + calculator tool + memory)."

    def _infer(self, task: Task):
        """Return (reasoning_steps, result_text, used_tools) for the current turn."""
        prompt = task.to_message().strip()
        low = prompt.lower()
        steps: list[str] = []
        used_tools: list[str] = []

        # Memory: recall a name stated earlier in this session.
        remembered_name = None
        for message in task.messages:
            if message.role == Role.user:
                match = _NAME.search(message.content)
                if match:
                    remembered_name = match.group(1)

        # Tool: arithmetic via the built-in calculator.
        expr = _ARITHMETIC.search(prompt)
        wants_math = any(
            token in low
            for token in ("calc", "what is", "+", "-", "*", "/", "plus", "minus", "times", "add")
        )
        if expr and wants_math:
            steps.append(f"Detected an arithmetic expression: {expr.group(0)}")
            steps.append("Calling the calculator tool.")
            a, op, b = float(expr.group(1)), expr.group(2), float(expr.group(3))
            value = {
                "+": a + b,
                "-": a - b,
                "*": a * b,
                "/": (a / b if b else float("inf")),
            }[op]
            used_tools.append("calculator")
            return steps, f"The answer is {value:g}.", used_tools

        # Memory recall.
        if "my name" in low and ("what" in low or "who" in low):
            steps.append("Checking session memory for a stored name.")
            if remembered_name:
                return steps, f"Your name is {remembered_name}.", used_tools
            return steps, "I don't have your name yet. Tell me: 'my name is ...'.", used_tools

        # Memory write acknowledgement.
        if remembered_name and _NAME.search(low):
            steps.append("Storing the user's name in session memory.")
            return steps, f"Nice to meet you, {remembered_name}! I'll remember that.", used_tools

        # Default: reflect + echo, aware of how far the session has progressed.
        steps.append("No tool required; composing a direct response.")
        turns = sum(1 for message in task.messages if message.role == Role.user)
        return steps, f"You said: '{prompt}'. (This is turn {turns} of our session.)", used_tools

    def _account(self, task: Task, steps, result) -> Tokens:
        return Tokens(
            prompt_tokens=sum(_count_tokens(m.content) for m in task.messages),
            completion_tokens=_count_tokens(result) + sum(_count_tokens(s) for s in steps),
        )

    async def run(self, task: Task) -> None:
        steps, result, used_tools = self._infer(task)
        task.result = result
        task.used_tools = used_tools
        task.tokens = self._account(task, steps, result)

    async def stream(self, task: Task) -> AsyncIterator[Event]:
        seq = 0
        yield Event(
            type=EventType.start,
            seq=seq,
            data={"agent_id": self.agent_id, "framework": self.framework},
        )

        steps, result, used_tools = self._infer(task)

        for step in steps:
            seq += 1
            await asyncio.sleep(0)  # cooperative; a real agent awaits model/tool calls here
            event_type = EventType.tool_call if step.lower().startswith("calling") else EventType.thinking
            yield Event(type=event_type, seq=seq, data={"text": step})

        for word in result.split(" "):
            seq += 1
            yield Event(type=EventType.token, seq=seq, data={"text": word + " "})

        task.result = result
        task.used_tools = used_tools
        task.tokens = self._account(task, steps, result)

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
