#!/usr/bin/env bash
# Run by hand: compare models on the init-instructions task, three runs each.
# An openrouter/ model is PAID (run through scripts/with-openrouter.sh); lmstudio/ is free.
# The model runs commands on this machine in a temporary folder, which is not a sandbox.
# Uses a temporary HOME; your Pi configuration is not read or written.
#
#   tests/live/benchmark_init.sh <provider/model-id>...
set -euo pipefail

(($#)) || {
  echo "usage: benchmark_init.sh <provider/model-id>..." >&2
  exit 64
}
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PI="$ROOT/node_modules/.bin/pi"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/agent"

# Collection is refused unless PI_OPENROUTER_DATA_COLLECTION=allow: free models need it.
# Short answers, so that a small OpenRouter balance is enough (see docs/openrouter-privacy.md).
overrides=""
locals=""
for model in "$@"; do
  case "$model" in
  openrouter/*) overrides+="${overrides:+,}\"${model#openrouter/}\":{\"maxTokens\":8000}" ;;
  lmstudio/*) locals+="${locals:+,}{\"id\":\"${model#lmstudio/}\",\"contextWindow\":${PI_LMSTUDIO_CONTEXT:-32768},\"maxTokens\":8000}" ;;
  esac
done
cat >"$TMP/agent/models.json" <<JSON
{"providers":{
"openrouter":{"compat":{"openRouterRouting":{"data_collection":"${PI_OPENROUTER_DATA_COLLECTION:-deny}"}},"modelOverrides":{$overrides}},
"lmstudio":{"baseUrl":"${PI_LMSTUDIO_BASE_URL:-http://127.0.0.1:1234/v1}","api":"openai-completions","apiKey":"local","models":[$locals]}
}}
JSON

# The benchmark keeps the caller's HOME for uv; Pi gets the temporary one.
export PI_OFFLINE=1
HOME="$TMP" PI_CODING_AGENT_DIR="$TMP/agent" "$PI" install "$ROOT" </dev/null >/dev/null
AGENT="env HOME='$TMP' PI_CODING_AGENT_DIR='$TMP/agent' '$PI'"

status=0
for model in "$@"; do
  echo "== $model"
  uv run --project "$ROOT" python "$ROOT/scripts/benchmark.py" --pi "$AGENT" --model "$model" \
    --task init-instructions --repeat 3 --max-cost 0.30 \
    --out "$ROOT/bench/results/init-${model//\//_}.json" || status=1
done
exit "$status"
