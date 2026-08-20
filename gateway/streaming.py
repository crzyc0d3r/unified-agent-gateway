"""Server-Sent Events (SSE) helpers.

Streaming uses one wire format for every agent, so a frontend renders "thinking"
and token events identically no matter which framework produced them.
"""
from __future__ import annotations

import json

from .models import Event


def sse_format(event: Event) -> str:
    """Render an Event as a single SSE frame: `event: <type>\\ndata: <json>\\n\\n`."""
    payload = json.dumps(event.model_dump(mode="json"))
    return f"event: {event.type.value}\ndata: {payload}\n\n"
