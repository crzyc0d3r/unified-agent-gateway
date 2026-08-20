"""Unified Agent Gateway.

One API contract over agents built in *any* framework. Build your agent however
you like, wrap it in a thin adapter, register it, and every agent is reachable
through the same invocation endpoint, streaming format, memory model, and
observability - regardless of the framework it was built with.
"""
from .registry import AgentRegistry
from .memory import SessionMemory
from .observability import Tracer

__all__ = ["AgentRegistry", "SessionMemory", "Tracer"]
__version__ = "1.0.0"
