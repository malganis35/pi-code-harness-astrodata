#!/usr/bin/env bash
# Replays a scripted tool-call scenario against an isolated Pi, using a fake local model server.
# Usage: PI_BIN=/path/to/pi ./run-probe.sh scenario-codemode.json [print|json]
# For scenario-mcp.json also set MCP_EVERYTHING_JS=/path/to/@modelcontextprotocol/server-everything/dist/index.js
# Nothing outside a fresh temporary directory is read or written. No real model is called.
set -euo pipefail
: "${PI_BIN:?set PI_BIN to the pi executable}"
HERE=$(cd "$(dirname "$0")" && pwd)
SCENARIO=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
MODE=${2:-print}
PORT=${PORT:-18765}
T=$(mktemp -d)
trap 'kill "${SRV:-0}" 2>/dev/null || true; rm -rf "$T"' EXIT
mkdir -p "$T/home" "$T/agent" "$T/work"
cat >"$T/agent/models.json" <<J
{"providers":{"fake":{"baseUrl":"http://127.0.0.1:$PORT/v1","api":"openai-completions","apiKey":"x","models":[{"id":"fake","name":"fake","contextWindow":32000,"maxTokens":2000}]}}}
J
# defaultProjectTrust "always" is only for this lab: the empty work dir has no project files.
echo '{"defaultTools":["+codemode"],"defaultProjectTrust":"always"}' >"$T/agent/settings.json"
if [[ -n "${MCP_EVERYTHING_JS:-}" ]]; then
  printf '{"mcpServers":{"everything":{"command":"node","args":["%s","stdio"]}}}' "$MCP_EVERYTHING_JS" >"$T/agent/mcp.json"
fi
export HOME="$T/home" PI_CODING_AGENT_DIR="$T/agent" PI_OFFLINE=1 PROBE_LOG="$T/probe.log" FAKE_SCRIPT="$SCENARIO" PORT
node "$HERE/fake-openai.mjs" >/dev/null & SRV=$!
sleep 1
cd "$T/work"
# stdin MUST be closed (< /dev/null): with an open stdin, `pi -p` waits for input and hangs.
if [[ "$MODE" == json ]]; then
  timeout 60 "$PI_BIN" -p --mode json --no-session --model fake/fake -e "$HERE/probe.ts" "run it" </dev/null 2>&1 \
    | python3 -c 'import sys,json
for l in sys.stdin:
    try: e=json.loads(l)
    except Exception: continue
    if e.get("type")=="tool_execution_end": print("RESULT", e["toolName"], json.dumps(e["result"]["content"])[:500], "isError=", e.get("isError"))'
else
  timeout 60 "$PI_BIN" -p --no-session --model fake/fake -e "$HERE/probe.ts" "run it" </dev/null 2>&1 | tail -3
fi
echo "--- probe log:"; cut -c1-260 "$T/probe.log" 2>/dev/null || echo "(empty)"
