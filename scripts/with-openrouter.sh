#!/usr/bin/env bash
# Run a command with OPENROUTER_API_KEY set for that command only.
#
# The key is read from, in order:
#   1. PI_KEY_COMMAND  - a shell command that prints the key (custom backends such as `pass` or `op`)
#   2. macOS Keychain  - service "pi-openrouter" (override with PI_KEYCHAIN_SERVICE)
#   3. secret-tool     - attribute service=<same name> (Linux, libsecret)
#   4. OPENROUTER_API_KEY already present in the environment
#
# The key is never printed, logged or written to a file by this script.
# Store it once, typing it yourself so it never passes through a chat or a log:
#   security add-generic-password -a "$USER" -s pi-openrouter -w
#
# Usage: scripts/with-openrouter.sh <command> [args...]
set -euo pipefail
set +x

SERVICE="${PI_KEYCHAIN_SERVICE:-pi-openrouter}"

if [[ $# -eq 0 ]]; then
  echo "usage: with-openrouter.sh <command> [args...]" >&2
  exit 64
fi

lookup_key() {
  if [[ -n "${PI_KEY_COMMAND:-}" ]]; then
    "${BASH:-bash}" -c "$PI_KEY_COMMAND" 2>/dev/null
  elif command -v security >/dev/null 2>&1; then
    security find-generic-password -s "$SERVICE" -w 2>/dev/null
  elif command -v secret-tool >/dev/null 2>&1; then
    secret-tool lookup service "$SERVICE" 2>/dev/null
  else
    return 1
  fi
}

key="$(lookup_key || true)"
if [[ -z "$key" ]]; then
  key="${OPENROUTER_API_KEY:-}"
fi
if [[ -z "$key" ]]; then
  echo "with-openrouter: no key found (keychain service '$SERVICE', PI_KEY_COMMAND or OPENROUTER_API_KEY)." >&2
  exit 69
fi

export OPENROUTER_API_KEY="$key"
unset key
exec "$@"
