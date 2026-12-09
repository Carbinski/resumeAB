#!/usr/bin/env bash
# Fail if a real env file is tracked, or if Actions is asked to hold the judge key.
# Tests use the fake judge. scripts/smoke.sh sets a dummy TYPESAFE_API_KEY.

set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

tracked="$(git ls-files | grep -E '(^|/)\.env$' || true)"
if [[ -n "$tracked" ]]; then
  echo "These env files are tracked. Keep secrets in an untracked .env:" >&2
  printf '%s\n' "$tracked" >&2
  exit 1
fi

if git grep -n -E 'secrets\.(TYPESAFE_API_KEY|LADDER_[A-Z0-9_]+)' -- .github/workflows; then
  echo "Do not store TYPESAFE_API_KEY or LADDER_* in GitHub Actions secrets." >&2
  echo "Tests use the fake judge. scripts/smoke.sh sets a dummy key." >&2
  exit 1
fi
