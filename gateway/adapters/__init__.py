"""Adapter discovery.

The built-in demo agent is always registered (zero dependencies). Optional
framework adapters are registered only if their package is importable, so the
core gateway, demo, and tests run with light dependencies and no API keys.
Each optional adapter's __init__ raises if its framework is missing; we catch
that and skip it.
"""
from __future__ import annotations

import importlib
import logging

from ..registry import AgentRegistry
from .demo_agent import DemoAgent

logger = logging.getLogger("gateway.adapters")

# (module_name, class_name) for optional, framework-backed adapters.
_OPTIONAL = [
    ("crewai_adapter", "CrewAIAgent"),
    ("langgraph_adapter", "LangGraphAgent"),
    ("strands_adapter", "StrandsAgent"),
]


def discover_and_register(registry: AgentRegistry) -> AgentRegistry:
    # Always-available reference agent.
    registry.register(DemoAgent())

    # Optional framework agents (registered only when installed).
    for module_name, class_name in _OPTIONAL:
        try:
            module = importlib.import_module(f"{__name__}.{module_name}")
            adapter_cls = getattr(module, class_name)
            registry.register(adapter_cls())  # __init__ raises if framework missing
            logger.info("registered optional agent '%s' (%s)", adapter_cls.agent_id, class_name)
        except Exception as exc:  # ImportError / RuntimeError / missing key, etc.
            logger.info("skipping optional adapter %s (%s)", class_name, exc)

    return registry
