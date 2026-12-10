#!/usr/bin/env bash
# Fast-forward this production checkout to origin/main, reinstall locked
# dependencies, rebuild the site, and restart the Ladder service.
#
# The timer is the only trigger. CI on main is the gate: this script does
# not call the GitHub checks API. It only fast-forwards origin/main.
#
# data/, .env, .venv/, web/node_modules/, and web/.next/ are gitignored.
# The dirty check skips them, and pull / checkout leave them in place.
# A restart is safe for in-progress ratings: the API respawns memberships
# left in placing or provisional. Caddy or nginx is not restarted.

set -euo pipefail

# git pull replaces this file, and bash reads a script as it runs. Execute a
# copy so the rest of the update survives that replacement. The repo root is
# resolved from this script's path, the same way scripts/start.sh does it.
if [[ -z "${LADDER_UPDATE_INNER:-}" ]]; then
  root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  copy="$(mktemp "${TMPDIR:-/tmp}/ladder-update.XXXXXX")"
  trap 'rm -f "$copy"' EXIT
  cp "${BASH_SOURCE[0]}" "$copy"
  export LADDER_UPDATE_INNER=1
  export LADDER_UPDATE_ROOT="$root"
  export LADDER_UPDATE_COPY="$copy"
  exec bash "$copy"
fi

root="${LADDER_UPDATE_ROOT:?}"
script_copy="${LADDER_UPDATE_COPY:-}"
unset LADDER_UPDATE_INNER LADDER_UPDATE_ROOT LADDER_UPDATE_COPY
if [[ -n "$script_copy" ]]; then
  trap 'rm -f "$script_copy"' EXIT
fi
trap 'exit 143' TERM
trap 'exit 130' INT

env_file_value() {
  local want="$1"
  local line key value
  [[ -f "$root/.env" ]] || return 1
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line#"${line%%[![:space:]]*}"}"
    [[ -z "$line" || "$line" == \#* ]] && continue
    [[ "$line" != *=* ]] && continue
    key="${line%%=*}"
    key="${key%"${key##*[![:space:]]}"}"
    [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue
    [[ "$key" == "$want" ]] || continue
    # Same quote stripping as scripts/start.sh. Shell values win over .env.
    value="${line#*=}"
    value="${value#"${value%%[![:space:]]*}"}"
    value="${value%"${value##*[![:space:]]}"}"
    value="${value#\"}"
    value="${value%\"}"
    value="${value#\'}"
    value="${value%\'}"
    printf '%s' "$value"
    return 0
  done < "$root/.env"
  return 1
}

load_ports() {
  local from_file=""
  if [[ -z "${LADDER_PORT+x}" ]]; then
    if from_file="$(env_file_value LADDER_PORT)"; then
      LADDER_PORT="$from_file"
    else
      LADDER_PORT="8000"
    fi
  fi
  if [[ -z "${PORT+x}" ]]; then
    if from_file="$(env_file_value PORT)"; then
      PORT="$from_file"
    else
      PORT="3000"
    fi
  fi
  export LADDER_PORT PORT
  if [[ ! "$LADDER_PORT" =~ ^[0-9]+$ || ! "$PORT" =~ ^[0-9]+$ ]]; then
    echo "LADDER_PORT and PORT must be numbers." >&2
    exit 1
  fi
}

build() {
  cd "$root" || return 1
  uv sync --frozen --no-dev || return 1
  (
    cd "$root/web" || exit 1
    npm ci && npm run build
  ) || return 1
}

restart_unit() {
  if [[ "$(id -u)" -eq 0 ]]; then
    systemctl restart "$unit" || return 1
    return 0
  fi
  if ! sudo -n systemctl restart "$unit"; then
    echo "Could not restart ${unit}. Allow this user to run: sudo -n systemctl restart ${unit}" >&2
    return 1
  fi
}

# /health is the API. PORT is the address gate in front of next start.
health_ok() {
  local python_bin="python3"
  if [[ -x "$root/.venv/bin/python" ]]; then
    python_bin="$root/.venv/bin/python"
  fi
  "$python_bin" - "$LADDER_PORT" "$PORT" >/dev/null 2>&1 <<'PY'
import socket
import sys
import urllib.request

api_port = int(sys.argv[1])
site_port = int(sys.argv[2])
url = f"http://127.0.0.1:{api_port}/health"
with urllib.request.urlopen(url, timeout=2) as response:
    body = response.read().decode("utf-8", "replace")
compact = "".join(body.split()).lower()
if '"ok":true' not in compact:
    raise SystemExit(1)
socket.create_connection(("127.0.0.1", site_port), 2).close()
PY
}

wait_ready() {
  local seconds="${LADDER_UPDATE_READY_SECONDS:-60}"
  local deadline
  if [[ ! "$seconds" =~ ^[0-9]+$ ]] || [[ "$seconds" -lt 1 ]]; then
    echo "LADDER_UPDATE_READY_SECONDS must be a positive number." >&2
    return 1
  fi
  deadline=$((SECONDS + seconds))
  while (( SECONDS < deadline )); do
    if health_ok; then
      return 0
    fi
    sleep 0.5
  done
  return 1
}

# Check out the previous SHA and point main at it so the next run can
# fast-forward. Ignored files stay.
rollback() {
  local target="$1"
  cd "$root" || return 1
  git checkout --force -B main "$target" || return 1
  build || return 1
  restart_unit || return 1
  wait_ready || return 1
}

main() {
  local head_sha remote_sha branch dirty previous updated
  cd "$root"

  unit="${LADDER_SERVICE:-ladder.service}"
  if [[ ! "$unit" =~ ^[A-Za-z0-9_.@-]+\.service$ ]]; then
    echo "LADDER_SERVICE must be a systemd service name." >&2
    exit 1
  fi

  if ! command -v git >/dev/null 2>&1; then
    echo "Install git first." >&2
    exit 1
  fi
  if ! command -v flock >/dev/null 2>&1; then
    echo "Install flock (util-linux) first." >&2
    exit 1
  fi
  if [[ ! -d "$root/.git" ]]; then
    echo "No git checkout at ${root}." >&2
    exit 1
  fi

  # The lock file lives under .git so it is outside the worktree and git
  # pull cannot replace it. A second timer run exits without doing anything.
  exec 9>"$root/.git/ladder-update.lock"
  if ! flock -n 9; then
    exit 0
  fi

  git fetch origin main
  head_sha="$(git rev-parse HEAD)"
  remote_sha="$(git rev-parse origin/main)"
  if [[ "$head_sha" == "$remote_sha" ]]; then
    exit 0
  fi

  branch="$(git symbolic-ref --quiet --short HEAD || true)"
  if [[ "$branch" != "main" ]]; then
    echo "HEAD is ${branch:-detached}, not main. Refusing to update." >&2
    exit 1
  fi

  dirty="$(git status --porcelain --untracked-files=all)"
  if [[ -n "$dirty" ]]; then
    echo "The worktree has changes. Refusing to fast-forward." >&2
    printf '%s\n' "$dirty" >&2
    exit 1
  fi

  if ! git merge-base --is-ancestor "$head_sha" "$remote_sha"; then
    echo "HEAD ${head_sha} is not an ancestor of origin/main ${remote_sha}. Refusing to fast-forward." >&2
    exit 1
  fi

  if ! command -v uv >/dev/null 2>&1; then
    echo "Install uv first." >&2
    exit 1
  fi
  if ! command -v npm >/dev/null 2>&1; then
    echo "Install Node.js and npm first." >&2
    exit 1
  fi
  if ! command -v systemctl >/dev/null 2>&1; then
    echo "systemctl is not available." >&2
    exit 1
  fi
  if [[ "$(id -u)" -ne 0 ]] && ! command -v sudo >/dev/null 2>&1; then
    echo "sudo is required so this user can restart ${unit}." >&2
    exit 1
  fi
  if ! command -v python3 >/dev/null 2>&1 && [[ ! -x "$root/.venv/bin/python" ]]; then
    echo "Python is required to check that the service came back." >&2
    exit 1
  fi

  load_ports

  previous="$head_sha"
  # A global pull.rebase would replay commits. Keep this a fast-forward.
  git -c pull.rebase=false pull --ff-only origin main
  updated="$(git rev-parse HEAD)"
  if [[ "$updated" == "$previous" ]]; then
    exit 0
  fi

  echo "Updating ${previous} to ${updated}."
  if ! build; then
    echo "Install or build failed. Restoring ${previous}." >&2
    if ! rollback "$previous"; then
      echo "Rollback did not bring ${previous} back up." >&2
    fi
    exit 1
  fi

  if ! restart_unit || ! wait_ready; then
    echo "The new process did not become ready. Restoring ${previous}." >&2
    if ! rollback "$previous"; then
      echo "Rollback did not bring ${previous} back up." >&2
    fi
    exit 1
  fi

  echo "Ready at ${updated}."
}

main
