#!/usr/bin/env bash
# Single quality entry point, used locally and in CI.
#
#   scripts/check.sh              run every stage
#   scripts/check.sh python ts    run only the named groups
#
# Groups: python  ts  shell  powershell  bootstrap  data  secrets  journal
# The bootstrap group installs Pi for real in a temporary HOME: it needs the network.
# Environment:
#   CHECK_BASE  git ref; journal and coverage-floor checks compare against it (CI sets it)
#   CI          when set, a missing optional tool is a failure instead of a warning
set -uo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

SHELLCHECK_PIN="shellcheck-py==0.12.0.1"
SHFMT_PIN="shfmt-py==4.3.0"
ACTIONLINT_PIN="actionlint-py==1.7.12.25"

FAILED=""
SELECTED="$*"

want() { [[ -z "$SELECTED" || " $SELECTED " == *" $1 "* ]]; }

stage() {
  local name="$1"
  shift
  echo
  echo "==> $name"
  if "$@"; then
    echo "    ok: $name"
  else
    echo "    FAILED: $name" >&2
    FAILED="$FAILED
  - $name"
  fi
}

tracked() { git ls-files -z --cached --others --exclude-standard -- "$@"; }
count_tracked() { tracked "$@" | tr -cd '\0' | wc -c | tr -d ' '; }

shell_check() { tracked '*.sh' 'scripts/hooks/*' | xargs -0 uvx --quiet --from "$SHELLCHECK_PIN" shellcheck; }
shell_format() { tracked '*.sh' 'scripts/hooks/*' | xargs -0 uvx --quiet --from "$SHFMT_PIN" shfmt -d; }

ts_unit_tests() {
  local floor
  floor="$(uv run --quiet --locked python scripts/check_coverage_floor.py get typescript)" || return 1
  node --test --experimental-test-coverage "--test-coverage-lines=${floor%.*}" 'tests/ts/**/*.test.ts'
}

powershell_lint() {
  if ! command -v pwsh >/dev/null 2>&1; then
    if [[ -n "${CI:-}" ]]; then
      echo "pwsh is required in CI to lint PowerShell files" >&2
      return 1
    fi
    echo "    WARNING: pwsh not installed; PowerShell files were NOT linted (CI will lint them)" >&2
    return 0
  fi
  pwsh -NoProfile -File scripts/lint-powershell.ps1
}

gitleaks_scan() {
  local exe
  exe="$(bash scripts/fetch-gitleaks.sh)" || return 1
  "$exe" git . --no-banner --redact --config .gitleaks.toml || return 1
  "$exe" dir . --no-banner --redact --config .gitleaks.toml
}

if want python; then
  stage "python: ruff format" uv run --quiet --locked ruff format --check .
  stage "python: ruff lint" uv run --quiet --locked ruff check .
  stage "python: mypy" uv run --quiet --locked mypy scripts tests/python tests/smoke tests/integration \
    skills/word/word.py skills/powerpoint/slides.py skills/excel/sheet.py \
    skills/skill-creator/creator.py
  FLOOR="$(uv run --quiet --locked python scripts/check_coverage_floor.py get python)"
  stage "python: pytest + coverage floor (${FLOOR}%)" \
    uv run --quiet --locked pytest -q --cov=scripts --cov-fail-under="${FLOOR}"
fi

if want ts; then
  [[ -d node_modules ]] || npm ci --no-audit --no-fund
  stage "ts: biome format + lint" npx --no-install biome check --error-on-warnings .
  stage "ts: tsc --noEmit" npx --no-install tsc --noEmit
  stage "privacy: a deny set in models.json reaches every OpenRouter request" \
    uv run --quiet --locked python tests/integration/openrouter_privacy.py
  stage "guard: inside Pi, checked on disk" \
    uv run --quiet --locked python tests/integration/guard.py
  stage "rtk: rewrites only when turned on, and after the guard" \
    uv run --quiet --locked python tests/integration/rtk.py
  stage "hooks: accepted hooks run inside Pi, others do not" \
    uv run --quiet --locked python tests/integration/hooks.py
  stage "rewind: files come back after change, delete and create" \
    uv run --quiet --locked python tests/integration/rewind.py
  stage "ask-user: the model's questions reach the user, answers reach the model" \
    uv run --quiet --locked python tests/integration/ask_user.py
  stage "plan-mode: nothing changes while planning" \
    uv run --quiet --locked python tests/integration/plan_mode.py
  stage "review: the reviewer gets the diff and cannot write" \
    uv run --quiet --locked python tests/integration/review.py
  stage "verify: errors reach the agent and the retry loop stops" \
    uv run --quiet --locked python tests/integration/verify.py
  stage "teach: modes reach the model, stay in a resumed session and turn off" \
    uv run --quiet --locked python tests/integration/teach.py
  stage "skill-gate: quarantined and modified skills never reach the model" \
    uv run --quiet --locked python tests/integration/skill_gate.py
  stage "comfort: /diff and /btw stay out of the conversation" \
    uv run --quiet --locked python tests/integration/comfort.py
  stage "web: the browser and search servers connect and guard covers them" \
    uv run --quiet --locked python tests/integration/web.py
  stage "office: the skills are offered to the model and their scripts run" \
    uv run --quiet --locked python tests/integration/office.py
  stage "skill-creator: a skill is created, gated, activated and tried" \
    uv run --quiet --locked python tests/integration/skill_creator.py
  stage "free-models: only answering models are offered" \
    uv run --quiet --locked python tests/integration/free_models.py
  stage "init: the prompt and global instructions reach the model" \
    uv run --quiet --locked python tests/integration/init_prompt.py
  if [[ "$(count_tracked 'tests/ts/*.test.ts')" -gt 0 ]]; then
    stage "ts: unit tests + coverage floor" ts_unit_tests
  else
    echo
    echo "==> ts: unit tests: none yet (no tests/ts/*.test.ts); they arrive with the first extension"
  fi
fi

if want shell; then
  if [[ "$(count_tracked '*.sh' 'scripts/hooks/*')" -gt 0 ]]; then
    stage "shell: shellcheck" shell_check
    stage "shell: shfmt" shell_format
  fi
fi

if want powershell && [[ "$(count_tracked '*.ps1')" -gt 0 ]]; then
  stage "powershell: PSScriptAnalyzer" powershell_lint
fi

if want bootstrap; then
  stage "bootstrap: install twice in a temporary HOME" \
    uv run --quiet --locked python tests/smoke/smoke_bootstrap.py
fi

if want data; then
  stage "json: validity" uv run --quiet --locked python scripts/check_json.py
  stage "docs: relative links" uv run --quiet --locked python scripts/check_links.py
  stage "experiments: index up to date, no machine path" \
    uv run --quiet --locked python scripts/experiment.py index --check
  if [[ -d .github/workflows || -f .gitlab-ci.yml ]]; then
    stage "yaml: yamllint" uv run --quiet --locked yamllint -c .yamllint.yml .github .gitlab-ci.yml
  fi
  if [[ -d .github/workflows ]]; then
    stage "github workflows: actionlint" uvx --quiet --from "$ACTIONLINT_PIN" actionlint
  fi
fi

if want secrets; then
  stage "secrets: gitleaks" gitleaks_scan
fi

if want journal; then
  BASE_ARGS=()
  [[ -n "${CHECK_BASE:-}" ]] && BASE_ARGS=(--base "$CHECK_BASE")
  stage "journal: one row per commit" \
    uv run --quiet --locked python scripts/check_journal.py ${BASE_ARGS[@]+"${BASE_ARGS[@]}"}
  stage "coverage floor only goes up" \
    uv run --quiet --locked python scripts/check_coverage_floor.py check --base "${CHECK_BASE:-HEAD}"
fi

echo
if [[ -n "$FAILED" ]]; then
  echo "CHECK FAILED:$FAILED" >&2
  exit 1
fi
echo "ALL CHECKS PASSED"
