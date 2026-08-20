"""Session/user-scoped conversation memory.

Memory is keyed by (user_id, session_id) so a single user can hold several
independent sessions, and two sessions never leak into one another. This mirrors
the session/user-level memory that production agent runtimes provide out of the
box, kept intentionally simple (in-process) for the reference implementation.
"""
from __future__ import annotations

import threading
from collections import defaultdict

from .models import Message


class SessionMemory:
    def __init__(self, max_turns: int = 50) -> None:
        self._store: dict[tuple[str, str], list[Message]] = defaultdict(list)
        self._lock = threading.Lock()
        self.max_turns = max_turns

    def get(self, user_id: str, session_id: str) -> list[Message]:
        with self._lock:
            return list(self._store[(user_id, session_id)])

    def append(self, user_id: str, session_id: str, *messages: Message) -> None:
        with self._lock:
            buffer = self._store[(user_id, session_id)]
            buffer.extend(messages)
            # keep at most max_turns exchanges (user + assistant per turn)
            limit = self.max_turns * 2
            if len(buffer) > limit:
                del buffer[: len(buffer) - limit]

    def clear(self, user_id: str, session_id: str) -> None:
        with self._lock:
            self._store.pop((user_id, session_id), None)

    def sessions(self) -> list[dict]:
        with self._lock:
            return [
                {"user_id": user, "session_id": session, "messages": len(msgs)}
                for (user, session), msgs in self._store.items()
            ]
