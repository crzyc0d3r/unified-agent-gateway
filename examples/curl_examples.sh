#!/usr/bin/env bash
# Unified API examples against a running gateway (python run.py).
# Requires: curl, jq (jq optional - drop the `| jq .` if you don't have it).
set -euo pipefail
BASE="${GATEWAY_URL:-http://127.0.0.1:8000}"

echo "# 1. discover agents (framework-agnostic)"
curl -s "$BASE/agents" | jq .

echo "# 2. invoke - one unified request/response for every agent"
curl -s -X POST "$BASE/agents/demo/invoke" \
  -H 'content-type: application/json' \
  -d '{"input":"what is 21 * 2","user_id":"u1","session_id":"s1"}' | jq .

echo "# 3. stream - one SSE format for every agent"
curl -N -X POST "$BASE/agents/demo/invoke/stream" \
  -H 'content-type: application/json' \
  -d '{"input":"what is 2 + 2","user_id":"u1","session_id":"s1"}'

echo
echo "# 4. observability"
curl -s "$BASE/traces?limit=5" | jq .
