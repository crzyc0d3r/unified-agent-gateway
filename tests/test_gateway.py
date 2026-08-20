"""Offline test-suite: light dependencies only (fastapi + httpx), no keys, no network."""
from fastapi.testclient import TestClient

from gateway.adapters.demo_agent import DemoAgent
from gateway.app import create_app
from gateway.memory import SessionMemory
from gateway.models import Message, Role
from gateway.registry import AgentRegistry


def client() -> TestClient:
    return TestClient(create_app())


def test_health_and_discovery():
    c = client()
    assert c.get("/health").json()["status"] == "ok"
    ids = {a["agent_id"] for a in c.get("/agents").json()["agents"]}
    assert "demo" in ids  # built-in agent is always present


def test_unified_invoke_contract():
    c = client()
    resp = c.post(
        "/agents/demo/invoke",
        json={"input": "what is 21 * 2", "user_id": "u", "session_id": "s"},
    )
    assert resp.status_code == 200
    body = resp.json()
    for field in ("agent_id", "framework", "session_id", "user_id", "result", "tokens", "used_tools", "latency_ms"):
        assert field in body, f"missing field: {field}"
    assert "42" in str(body["result"])
    assert body["used_tools"] == ["calculator"]
    assert body["tokens"]["total_tokens"] > 0


def test_unknown_agent_returns_404():
    c = client()
    assert c.post("/agents/does-not-exist/invoke", json={"input": "hi"}).status_code == 404


def test_session_memory_recall_and_isolation():
    c = client()
    c.post("/agents/demo/invoke", json={"input": "my name is Ada", "user_id": "u1", "session_id": "s1"})
    recall = c.post("/agents/demo/invoke", json={"input": "what is my name?", "user_id": "u1", "session_id": "s1"})
    assert "Ada" in recall.json()["result"]
    # A different session must NOT see the other session's memory.
    other = c.post("/agents/demo/invoke", json={"input": "what is my name?", "user_id": "u1", "session_id": "s2"})
    assert "Ada" not in other.json()["result"]


def test_streaming_sse_frames():
    c = client()
    lines = []
    with c.stream(
        "POST",
        "/agents/demo/invoke/stream",
        json={"input": "what is 2 + 2", "user_id": "u", "session_id": "z"},
    ) as stream:
        for line in stream.iter_lines():
            if line:
                lines.append(line)
    joined = "\n".join(lines)
    assert "event: start" in joined
    assert "event: tool_call" in joined  # calculator path emits a tool_call frame
    assert "event: final" in joined


def test_registry_rejects_duplicates():
    registry = AgentRegistry()
    registry.register(DemoAgent())
    try:
        registry.register(DemoAgent())
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError on duplicate agent_id")


def test_memory_unit_scoping():
    memory = SessionMemory()
    memory.append("u", "s", Message(role=Role.user, content="hi"))
    assert len(memory.get("u", "s")) == 1
    assert memory.get("u", "other") == []  # untouched key is empty


def test_traces_recorded():
    c = client()
    c.post("/agents/demo/invoke", json={"input": "hello there", "user_id": "u", "session_id": "s"})
    traces = c.get("/traces").json()["traces"]
    assert traces and traces[0]["agent_id"] == "demo"
    assert traces[0]["status"] == "ok"
