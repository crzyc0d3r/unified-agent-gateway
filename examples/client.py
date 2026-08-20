"""Client for a *running* gateway (start it first with `python run.py`).

Shows that the same request shape works for any registered agent id - pass one
on the command line (defaults to the built-in `demo`).

    python examples/client.py
    python examples/client.py langgraph-demo   # if that optional adapter is installed
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx

BASE = os.environ.get("GATEWAY_URL", "http://127.0.0.1:8000")


def main() -> None:
    agent_id = sys.argv[1] if len(sys.argv) > 1 else "demo"
    with httpx.Client(base_url=BASE, timeout=30) as client:
        print("agents:", json.dumps(client.get("/agents").json(), indent=2))

        print(f"\ninvoke {agent_id}:")
        resp = client.post(
            f"/agents/{agent_id}/invoke",
            json={"input": "what is 40 + 2", "user_id": "u1", "session_id": "s1"},
        )
        print(json.dumps(resp.json(), indent=2))

        print(f"\nstream {agent_id}:")
        with client.stream(
            "POST",
            f"/agents/{agent_id}/invoke/stream",
            json={"input": "tell me something", "user_id": "u1", "session_id": "s1"},
        ) as stream:
            for line in stream.iter_lines():
                if line:
                    print(" ", line)


if __name__ == "__main__":
    main()
