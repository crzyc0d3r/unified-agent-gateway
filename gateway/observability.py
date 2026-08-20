"""Lightweight observability: a rolling in-memory trace of every invocation."""
from __future__ import annotations

import logging
import threading
import time
from collections import deque
from typing import Any

logger = logging.getLogger("gateway")


class Tracer:
    """Records one entry per invocation and logs a structured line.

    Real deployments would export these to a tracing/observability backend; here
    we keep a bounded ring buffer that GET /traces can read back.
    """

    def __init__(self, capacity: int = 200) -> None:
        self._traces: deque[dict[str, Any]] = deque(maxlen=capacity)
        self._lock = threading.Lock()

    def record(self, **fields: Any) -> None:
        fields.setdefault("ts", time.time())
        with self._lock:
            self._traces.append(fields)
        logger.info(
            "invocation agent=%s framework=%s status=%s latency_ms=%.1f tokens=%s tools=%s",
            fields.get("agent_id"),
            fields.get("framework"),
            fields.get("status"),
            fields.get("latency_ms", 0.0),
            fields.get("total_tokens"),
            fields.get("used_tools"),
        )

    def recent(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._traces)
        return items[-limit:][::-1]
