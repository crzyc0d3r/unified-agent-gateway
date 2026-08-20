"""Fully offline walkthrough of the unified API.

No server, no network, no API keys: the FastAPI app runs in-process via
TestClient and exercises discovery, the unified invoke contract, SSE streaming,
and session/user memory.

    python examples/demo.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient

from gateway.app import create_app


def main() -> None:
    client = TestClient(create_app())

    print("== Discover agents (framework-agnostic) ==")
    for agent in client.get("/agents").json()["agents"]:
        print(f"  - {agent['agent_id']:<14} [{agent['framework']}] {agent['description']}")

    print("\n== Unified invoke (calculator tool) ==")
    resp = client.post(
        "/agents/demo/invoke",
        json={"input": "what is 21 * 2", "user_id": "u1", "session_id": "s1"},
    ).json()
    print(f"  result={resp['result']!r} tools={resp['used_tools']} tokens={resp['tokens']['total_tokens']}")

    print("\n== Session memory across turns ==")
    client.post("/agents/demo/invoke", json={"input": "my name is Ada", "user_id": "u1", "session_id": "s1"})
    recall = client.post(
        "/agents/demo/invoke",
        json={"input": "what is my name?", "user_id": "u1", "session_id": "s1"},
    ).json()
    print(f"  recall -> {recall['result']!r}")

    print("\n== SSE streaming (thinking + tokens) ==")
    with client.stream(
        "POST",
        "/agents/demo/invoke/stream",
        json={"input": "what is 2 + 2", "user_id": "u1", "session_id": "s2"},
    ) as stream:
        for line in stream.iter_lines():
            if line:
                print(f"  {line}")

    print("\n== Recent traces (observability) ==")
    for trace in client.get("/traces?limit=3").json()["traces"]:
        print(f"  {trace}")


if __name__ == "__main__":
    main()
