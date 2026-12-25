#!/usr/bin/env bash
# Download a pinned gitleaks release into .tools/ and print the path of the executable.
# The archive is verified against a SHA-256 pinned below (taken from the release checksums file
# when this version was adopted). Nothing is installed system-wide.
set -euo pipefail

VERSION="8.30.1"
BASE_URL="https://github.com/gitleaks/gitleaks/releases/download/v${VERSION}"

case "$(uname -s)-$(uname -m)" in
Darwin-arm64)
  ASSET="gitleaks_${VERSION}_darwin_arm64.tar.gz"
  SHA="b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5"
  ;;
Darwin-x86_64)
  ASSET="gitleaks_${VERSION}_darwin_x64.tar.gz"
  SHA="dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709"
  ;;
Linux-aarch64 | Linux-arm64)
  ASSET="gitleaks_${VERSION}_linux_arm64.tar.gz"
  SHA="e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080"
  ;;
Linux-x86_64)
  ASSET="gitleaks_${VERSION}_linux_x64.tar.gz"
  SHA="551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"
  ;;
MINGW* | MSYS* | CYGWIN*)
  ASSET="gitleaks_${VERSION}_windows_x64.zip"
  SHA="d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e"
  ;;
*)
  echo "fetch-gitleaks: unsupported platform $(uname -s)-$(uname -m)" >&2
  exit 1
  ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/.tools/gitleaks-$VERSION"
EXE="$DEST/gitleaks"
[[ "$ASSET" == *.zip ]] && EXE="$DEST/gitleaks.exe"

if [[ -x "$EXE" ]]; then
  echo "$EXE"
  exit 0
fi

sha256() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

mkdir -p "$DEST"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
curl -fsSL --retry 3 -o "$TMP/$ASSET" "$BASE_URL/$ASSET" >&2

ACTUAL="$(sha256 "$TMP/$ASSET")"
if [[ "$ACTUAL" != "$SHA" ]]; then
  echo "fetch-gitleaks: checksum mismatch for $ASSET (expected $SHA, got $ACTUAL)" >&2
  exit 1
fi

if [[ "$ASSET" == *.zip ]]; then
  uv run --quiet python -m zipfile -e "$TMP/$ASSET" "$DEST" >&2
else
  tar -xzf "$TMP/$ASSET" -C "$DEST" >&2
fi
chmod +x "$EXE"
echo "$EXE"
