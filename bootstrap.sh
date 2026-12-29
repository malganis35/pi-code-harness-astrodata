#!/usr/bin/env bash
# Install and configure Pi on macOS, WSL and Linux. Safe to run again.
# Native Windows uses bootstrap.ps1.
set -euo pipefail

PI_VERSION="1.12.0"
REWIND_SOURCE="npm:pi-rewind@0.5.1"
ASK_SOURCE="npm:@juicesharp/rpiv-ask-user-question@2.16.0"
PLAN_SOURCE="npm:@narumitw/pi-plan-mode@0.68.0"
NODE_MIN="22.19.0"
CHEZMOI_VERSION="2.75.0"
LAUNCHER_MARKER="# managed by pi-code-harness"

usage() {
  cat <<EOF
Usage: ./bootstrap.sh [--dry-run] [--pinned-pi] [--package SOURCE] [--config FILE]

  --dry-run         show what would be done; change nothing
  --pinned-pi       use Pi $PI_VERSION even if a newer Pi is already installed
  --package SOURCE  Pi package to install (default: this clone). A git, URL or
                    npm source must be pinned, e.g. git:github.com/owner/repo@v1.0.0
  --config FILE     read settings from FILE, one KEY=VALUE per line; nothing in it is
                    run, and a variable already in the environment wins

Environment:
  PI_HARNESS_DATA_DIR  where Pi and tools are kept (default: ~/.local/share/pi-code-harness)
  PI_HARNESS_BIN_DIR   where the pi command is written (default: ~/.local/bin)
  PI_HARNESS_RTK       1: shorten command output with rtk (install rtk first); 0: stop

Keys accepted in --config FILE:
  PI_LMSTUDIO_MODEL, PI_LMSTUDIO_CONTEXT, PI_LMSTUDIO_BASE_URL,
  PI_LMSTUDIO_REMOTE_MODEL, PI_LMSTUDIO_REMOTE_CONTEXT, PI_LMSTUDIO_REMOTE_BASE_URL,
  PI_OPENROUTER_DATA_COLLECTION, PI_HARNESS_RTK
EOF
}

info() { printf '%s\n' "$*"; }
warn() { printf 'warning: %s\n' "$*" >&2; }
die() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}
usage_error() {
  printf 'error: %s\n' "$*" >&2
  usage >&2
  exit 64
}

# version_ge A B: is version A greater than or equal to version B?
version_ge() {
  local a b i
  IFS=. read -r -a a <<<"${1%%-*}"
  IFS=. read -r -a b <<<"$2"
  for i in 0 1 2; do
    ((10#${a[i]:-0} > 10#${b[i]:-0})) && return 0
    ((10#${a[i]:-0} < 10#${b[i]:-0})) && return 1
  done
  return 0
}

check_pinned_source() {
  local git_ref='/[^/@]+@[^/]+$' npm_version='[^:/]@[0-9]'
  case "$1" in
  git:* | ssh://* | http://* | https://*)
    [[ "$1" =~ $git_ref ]] || usage_error "package source is not pinned, add @<tag or commit>: $1"
    ;;
  npm:*)
    [[ "$1" =~ $npm_version ]] || usage_error "package source is not pinned, add @<version>: $1"
    ;;
  esac
}

# Settings from a file, read as text: nothing in it is run. The environment wins.
load_config() {
  local file="$1" line key value number=0 seen=" "
  local quoted='^"([^"]*)"([[:space:]]+#.*)?$|^'"'"'([^'"'"']*)'"'"'([[:space:]]+#.*)?$'
  [[ -f "$file" && -r "$file" ]] || usage_error "cannot read the config file: $file"
  while IFS= read -r line || [[ -n "$line" ]]; do
    number=$((number + 1))
    line="${line%$'\r'}"
    [[ "$line" =~ ^[[:space:]]*(#.*)?$ ]] && continue
    [[ "$line" =~ ^[[:space:]]*([A-Z_]+)=(.*)$ ]] || usage_error "$file line $number: expected KEY=VALUE"
    key="${BASH_REMATCH[1]}"
    value="${BASH_REMATCH[2]}"
    case "$key" in
    PI_LMSTUDIO_MODEL | PI_LMSTUDIO_CONTEXT | PI_LMSTUDIO_BASE_URL | PI_LMSTUDIO_REMOTE_MODEL | \
      PI_LMSTUDIO_REMOTE_CONTEXT | PI_LMSTUDIO_REMOTE_BASE_URL | PI_OPENROUTER_DATA_COLLECTION | \
      PI_HARNESS_RTK) ;;
    *) usage_error "$file line $number: unknown key: $key" ;;
    esac
    [[ "$seen" != *" $key "* ]] || usage_error "$file line $number: $key is set twice"
    seen+="$key "
    if [[ "$value" =~ $quoted ]]; then
      value="${BASH_REMATCH[1]}${BASH_REMATCH[3]}"
    else
      value="${value%%[[:space:]]#*}"
      value="${value%"${value##*[![:space:]]}"}"
    fi
    [[ -n "${!key+set}" ]] || export "$key=$value"
  done <"$file"
}

# PI_HARNESS_RTK: the marker is what the harness's rtk extension looks for.
apply_rtk() {
  local marker="$HOME/.pi/agent/rtk-rewrite"
  case "${PI_HARNESS_RTK:-}" in
  1)
    if ((DRY_RUN)); then
      info "would turn rtk rewriting on"
    else
      mkdir -p "$HOME/.pi/agent"
      : >"$marker"
      info "rtk rewriting is on"
    fi
    [[ ! -e "$HOME/.pi/agent/extensions/rtk.ts" ]] ||
      warn "remove ~/.pi/agent/extensions/rtk.ts (written by rtk init): it rewrites commands before the guard sees them"
    ;;
  0)
    if ((DRY_RUN)); then
      info "would turn rtk rewriting off"
    else
      rm -f "$marker"
      info "rtk rewriting is off"
    fi
    ;;
  esac
}

check_prerequisites() {
  local missing=() node_version=""
  command -v git >/dev/null 2>&1 || missing+=("git: https://git-scm.com/downloads")
  if command -v node >/dev/null 2>&1; then
    node_version="$(node --version </dev/null)"
    node_version="${node_version#v}"
  fi
  if [[ -z "$node_version" ]] || ! version_ge "$node_version" "$NODE_MIN" || ! command -v npm >/dev/null 2>&1; then
    missing+=("Node.js $NODE_MIN or later with npm (found: ${node_version:-none}): https://nodejs.org/en/download")
  fi
  command -v uv >/dev/null 2>&1 || missing+=("uv: https://docs.astral.sh/uv/getting-started/installation/")
  if [[ "${PI_HARNESS_RTK:-}" == 1 ]] && ! command -v rtk >/dev/null 2>&1; then
    missing+=("rtk (PI_HARNESS_RTK=1): https://github.com/rtk-ai/rtk")
  fi
  if ((${#missing[@]})); then
    printf 'error: install these first, then run this script again:\n' >&2
    printf '  - %s\n' "${missing[@]}" >&2
    exit 1
  fi
}

pi_version_of() {
  PI_OFFLINE=1 "$1" --version </dev/null 2>&1 | head -n 1
}

launcher_is_ours() {
  grep -qF "$LAUNCHER_MARKER" "$LAUNCHER" 2>/dev/null
}

# First pi on PATH that is not our launcher. On WSL, Windows programs are ignored.
find_other_pi() {
  local dir path_dirs
  IFS=: read -r -a path_dirs <<<"$PATH"
  for dir in ${path_dirs[@]+"${path_dirs[@]}"}; do
    case "$dir" in
    /mnt/[a-z]/*) continue ;;
    esac
    [[ -n "$dir" && -f "$dir/pi" && -x "$dir/pi" ]] || continue
    if [[ "$dir/pi" == "$LAUNCHER" ]] && launcher_is_ours; then continue; fi
    printf '%s\n' "$dir/pi"
    return 0
  done
}

launcher_content() {
  printf '#!/bin/sh\n%s\nexec "%s" "$@"\n' "$LAUNCHER_MARKER" "$RELEASE_DIR/node_modules/.bin/pi"
}

# Sets PI_BIN. Keeps a recent enough Pi, otherwise installs the pinned one.
choose_pi() {
  local other version=""
  other="$(find_other_pi)"
  [[ -n "$other" ]] && version="$(pi_version_of "$other")"

  if ((! PINNED_PI)) && [[ -n "$version" ]] && version_ge "$version" "$PI_VERSION"; then
    PI_BIN="$other"
    info "Pi $version found at $other: kept"
    [[ "$version" == "$PI_VERSION" ]] ||
      warn "Pi $version is newer than the tested $PI_VERSION; use --pinned-pi to stay on the tested version"
    return 0
  fi

  PI_BIN="$LAUNCHER"
  if [[ -e "$LAUNCHER" || -L "$LAUNCHER" ]] && ! launcher_is_ours; then
    die "$LAUNCHER exists and was not written by this script. Update or remove that Pi, or set PI_HARNESS_BIN_DIR to another folder."
  fi
  [[ -z "$other" ]] ||
    warn "another Pi (${version:-unknown version}) stays at $other; put $BIN_DIR before it on PATH to use Pi $PI_VERSION"
  install_pinned_pi
  write_launcher
}

install_pinned_pi() {
  if [[ -x "$RELEASE_DIR/node_modules/.bin/pi" ]]; then
    info "Pi $PI_VERSION already installed in $RELEASE_DIR"
    return 0
  fi
  if ((DRY_RUN)); then
    info "would install Pi $PI_VERSION from the locked dependency list into $RELEASE_DIR"
    return 0
  fi
  info "installing Pi $PI_VERSION into $RELEASE_DIR"
  STAGING="$DATA_DIR/pi/staging-$$"
  mkdir -p "$STAGING"
  cp "$ROOT/vendor/pi/package.json" "$ROOT/vendor/pi/package-lock.json" "$STAGING/"
  # --min-release-age=0: the versions are fixed by the lockfile, a user-level age gate must not block them.
  (cd "$STAGING" && npm ci --ignore-scripts --omit=dev --include=optional --min-release-age=0 --no-audit --no-fund </dev/null)
  local version
  version="$(pi_version_of "$STAGING/node_modules/.bin/pi")"
  [[ "$version" == "$PI_VERSION" ]] || die "installed Pi reports '$version', expected $PI_VERSION"
  rm -rf "$RELEASE_DIR"
  mv "$STAGING" "$RELEASE_DIR"
  STAGING=""
}

write_launcher() {
  if [[ -f "$LAUNCHER" && "$(cat "$LAUNCHER")" == "$(launcher_content)" ]]; then
    return 0
  fi
  if ((DRY_RUN)); then
    info "would write the pi command to $LAUNCHER"
    return 0
  fi
  mkdir -p "$BIN_DIR"
  launcher_content >"$LAUNCHER"
  chmod 755 "$LAUNCHER"
}

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

# Sets CHEZMOI: an installed chezmoi, or the pinned release after a checksum check.
choose_chezmoi() {
  if command -v chezmoi >/dev/null 2>&1; then
    CHEZMOI="$(command -v chezmoi)"
    return 0
  fi
  local os arch sha asset dest
  case "$(uname -s)" in
  Darwin) os=darwin ;;
  Linux) os=linux ;;
  *) die "unsupported system $(uname -s); on Windows use bootstrap.ps1" ;;
  esac
  case "$(uname -m)" in
  arm64 | aarch64) arch=arm64 ;;
  x86_64 | amd64) arch=amd64 ;;
  *) die "unsupported processor $(uname -m)" ;;
  esac
  case "${os}_$arch" in
  darwin_amd64) sha=a18794438c8ab013783aeaab29fe88469829afbb87ac8ce83afd4bd53cfa37f1 ;;
  darwin_arm64) sha=685845cb4018e9c99c6ab3aa8d14bef095f2d3eef74daf18bf88001bd69de013 ;;
  linux_amd64) sha=b98d9f3b398399417924a8f999b36a3bad6f970d0758897f7299abf437e18f84 ;;
  linux_arm64) sha=e591b245c90a553ca7c5cdf124db4f91fecce93a7e1d8ebdb7bc9cca07143133 ;;
  esac
  asset="chezmoi_${CHEZMOI_VERSION}_${os}_$arch.tar.gz"
  dest="$DATA_DIR/tools/chezmoi-$CHEZMOI_VERSION"
  CHEZMOI="$dest/chezmoi"
  [[ -x "$CHEZMOI" ]] && return 0
  if ((DRY_RUN)); then
    info "would download chezmoi $CHEZMOI_VERSION (checksum verified) into $dest"
    return 0
  fi
  command -v curl >/dev/null 2>&1 || die "curl is required to download chezmoi"
  command -v tar >/dev/null 2>&1 || die "tar is required to unpack chezmoi"
  STAGING="$DATA_DIR/tools/staging-$$"
  mkdir -p "$STAGING" "$dest"
  curl -fsSL --retry 3 -o "$STAGING/$asset" \
    "https://github.com/twpayne/chezmoi/releases/download/v$CHEZMOI_VERSION/$asset"
  [[ "$(sha256_of "$STAGING/$asset")" == "$sha" ]] || die "checksum mismatch for $asset"
  tar -xzf "$STAGING/$asset" -C "$STAGING" chezmoi
  mv "$STAGING/chezmoi" "$CHEZMOI"
  rm -rf "$STAGING"
  STAGING=""
}

# create_ files are only written when absent; modify_ ones (models.json, mcp.json) add what is missing.
apply_configuration() {
  local file name
  for file in "$ROOT"/home/private_dot_pi/private_agent/*; do
    name="${file##*_private_}"
    if [[ -e "$HOME/.pi/agent/$name" && "${file##*/}" == modify_* ]]; then
      info "merge  ~/.pi/agent/$name (adds missing settings only)"
    elif [[ -e "$HOME/.pi/agent/$name" ]]; then
      info "keep   ~/.pi/agent/$name (already exists)"
    else
      info "create ~/.pi/agent/$name"
    fi
  done
  ((DRY_RUN)) && return 0
  # Throwaway config and state: an existing chezmoi setup of yours is not touched, and
  # "create only" files need no memory between runs.
  STAGING="$(mktemp -d)"
  : >"$STAGING/chezmoi.toml"
  "$CHEZMOI" apply --source "$ROOT" --destination "$HOME" --config "$STAGING/chezmoi.toml" \
    --persistent-state "$STAGING/state.boltdb" --cache "$STAGING/cache" --no-tty </dev/null
  rm -rf "$STAGING"
  STAGING=""
}

install_package() {
  if ((DRY_RUN)); then
    info "would run: pi install $PACKAGE, pi install $REWIND_SOURCE, pi install $ASK_SOURCE, pi install $PLAN_SOURCE, then pi list and pi mcp list"
    return 0
  fi
  "$PI_BIN" install "$PACKAGE" </dev/null
  # Third-party packages, reviewed and pinned: see THIRD_PARTY.md.
  "$PI_BIN" install "$REWIND_SOURCE" </dev/null
  "$PI_BIN" install "$ASK_SOURCE" </dev/null
  "$PI_BIN" install "$PLAN_SOURCE" </dev/null
  "$PI_BIN" list </dev/null
  # A server that cannot be reached now (no network) must not stop the installation.
  "$PI_BIN" mcp list </dev/null || warn "an MCP server is not connected: see the list above"
}

next_steps() {
  info ""
  info "Done. Models need a key or a local server; this script never asks for or stores a key."
  info "  OpenRouter: run pi then /login, or export OPENROUTER_API_KEY in your shell."
  info "  LM Studio: set PI_LMSTUDIO_MODEL and PI_LMSTUDIO_CONTEXT, then run this script again."
  case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) [[ "$PI_BIN" != "$LAUNCHER" ]] || info "  Add $BIN_DIR to your PATH to run: pi" ;;
  esac
}

cleanup() {
  [[ -z "${STAGING:-}" ]] || rm -rf "$STAGING"
}

main() {
  DRY_RUN=0
  PINNED_PI=0
  STAGING=""
  ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  PACKAGE="$ROOT"
  local config=""
  while (($#)); do
    case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --pinned-pi) PINNED_PI=1 ;;
    --package)
      (($# >= 2)) || usage_error "--package needs a value"
      PACKAGE="$2"
      shift
      ;;
    --config)
      (($# >= 2)) || usage_error "--config needs a file"
      config="$2"
      shift
      ;;
    -h | --help)
      usage
      return 0
      ;;
    *) usage_error "unknown option: $1" ;;
    esac
    shift
  done
  check_pinned_source "$PACKAGE"
  [[ -z "$config" ]] || load_config "$config"
  [[ "${PI_HARNESS_RTK:-}" =~ ^[01]?$ ]] || usage_error "PI_HARNESS_RTK must be 0 or 1"

  DATA_DIR="${PI_HARNESS_DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/pi-code-harness}"
  BIN_DIR="${PI_HARNESS_BIN_DIR:-$HOME/.local/bin}"
  LAUNCHER="$BIN_DIR/pi"
  RELEASE_DIR="$DATA_DIR/pi/$PI_VERSION"
  if [[ -n "${PI_CODING_AGENT_DIR:-}" && "${PI_CODING_AGENT_DIR%/}" != "$HOME/.pi/agent" ]]; then
    die "PI_CODING_AGENT_DIR points to $PI_CODING_AGENT_DIR; this script only configures ~/.pi/agent. Unset it and run again."
  fi

  trap cleanup EXIT
  check_prerequisites
  choose_pi
  choose_chezmoi
  apply_configuration
  install_package
  apply_rtk
  if ((DRY_RUN)); then
    info "dry run: nothing was changed"
  else
    next_steps
  fi
}

main "$@"
