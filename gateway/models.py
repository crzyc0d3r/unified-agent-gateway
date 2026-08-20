"""The unified API contract.

Every agent - whether it was built with LangGraph, CrewAI, Strands, or plain
Python - is invoked with the same `InvokeRequest` and answers with the same
`InvokeResponse`. Internally each adapter receives a `Task` (input + memory +
config) and fills in `result`, `tokens`, and `used_tools`. This is the single
contract that lets a frontend hit one endpoint without knowing (or caring) which
framework produced the agent.
"""
from __future__ import annotations

import time
from enum import Enum
from typing import Any, Optional, Union

from pydantic import BaseModel, Field, computed_field


class Role(str, Enum):
    system = "system"
    user = "user"
    assistant = "assistant"
    tool = "tool"


class Message(BaseModel):
    role: Role = Role.user
    content: str = ""


class OutputFormat(str, Enum):
    text = "text"
    json = "json"


class InvokeRequest(BaseModel):
    """Standardized request accepted by every agent, regardless of framework."""

    input: Union[str, list[Message]] = Field(
        ..., description="User input: a plain string or a list of messages."
    )
    session_id: Optional[str] = Field(
        default=None, description="Conversation id used to scope memory (defaults to 'default')."
    )
    user_id: str = Field(
        default="anonymous", description="End-user id used together with session_id to scope memory."
    )
    stream: bool = Field(
        default=False, description="Advisory flag; real streaming happens on the /invoke/stream route."
    )
    output_format: OutputFormat = OutputFormat.text
    configuration: dict[str, Any] = Field(
        default_factory=dict, description="Per-call overrides forwarded to the agent adapter."
    )

    def as_messages(self) -> list[Message]:
        if isinstance(self.input, str):
            return [Message(role=Role.user, content=self.input)]
        return list(self.input)


class Tokens(BaseModel):
    """Token accounting reported by an adapter for observability."""

    prompt_tokens: int = 0
    completion_tokens: int = 0

    @computed_field  # type: ignore[misc]
    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class EventType(str, Enum):
    start = "start"
    thinking = "thinking"
    tool_call = "tool_call"
    token = "token"
    final = "final"
    error = "error"


class Event(BaseModel):
    """A single Server-Sent Event emitted while an agent runs."""

    type: EventType
    data: dict[str, Any] = Field(default_factory=dict)
    seq: int = 0
    ts: float = Field(default_factory=time.time)


class InvokeResponse(BaseModel):
    """Standardized response returned by every agent, regardless of framework."""

    agent_id: str
    framework: str
    session_id: str
    user_id: str
    result: Any = None
    tokens: Tokens = Field(default_factory=Tokens)
    used_tools: list[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    events: list[Event] = Field(default_factory=list)


class Task(BaseModel):
    """Internal unit of work handed to an adapter.

    Adapters read `messages` (memory + current turn) and `configuration`, then set
    `result`, `tokens`, and `used_tools`. Mirrors the "task in / task out" shape
    that framework-agnostic agent runtimes standardize on.
    """

    agent_id: str
    session_id: str
    user_id: str
    messages: list[Message] = Field(default_factory=list)
    configuration: dict[str, Any] = Field(default_factory=dict)
    output_format: OutputFormat = OutputFormat.text

    # Outputs, populated by the adapter:
    result: Any = None
    tokens: Tokens = Field(default_factory=Tokens)
    used_tools: list[str] = Field(default_factory=list)

    def to_message(self) -> str:
        """Return the latest user message content (the current turn)."""
        for message in reversed(self.messages):
            if message.role == Role.user:
                return message.content
        return ""

    def history(self) -> list[Message]:
        """Full conversation the adapter may condition on."""
        return self.messages
