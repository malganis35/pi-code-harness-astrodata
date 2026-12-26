#!/usr/bin/env bash
# PAID, run by hand: two real OpenRouter requests (one Anthropic model, one open model) to check
# that OpenRouter accepts the data-collection restriction. Well under 0.05 USD.
# Uses a temporary HOME; your Pi configuration is not read or written.
#
#   scripts/with-openrouter.sh tests/live/openrouter_live.sh
set -euo pipefail

: "${OPENROUTER_API_KEY:?run through scripts/with-openrouter.sh}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PI="$ROOT/node_modules/.bin/pi"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/agent" "$TMP/work"
export HOME="$TMP" PI_CODING_AGENT_DIR="$TMP/agent" PI_OFFLINE=1
# Short answers: OpenRouter reserves credit for the whole allowed output, or refuses with 402.
SHORT='{"maxTokens":64}'
cat >"$TMP/agent/models.json" <<JSON
{"providers":{"openrouter":{"compat":{"openRouterRouting":{"data_collection":"deny"}},
"modelOverrides":{"anthropic/claude-haiku-4.5":$SHORT,"qwen/qwen3-coder":$SHORT}}}}
JSON
echo '{"retry":{"enabled":false}}' >"$TMP/agent/settings.json"
"$PI" install "$ROOT" </dev/null >/dev/null
cd "$TMP/work"
for model in anthropic/claude-haiku-4.5 qwen/qwen3-coder; do
  echo "== $model"
  "$PI" -p --no-session --no-tools --no-context-files --thinking off \
    --system-prompt 'Answer with one word.' -e "$ROOT/tests/live/spy.ts" \
    --model "openrouter/$model" 'Say OK' </dev/null || echo "(request failed)"
done
