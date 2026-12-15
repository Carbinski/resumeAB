#!/usr/bin/env bash
# Fetch main, wait until CI is green, build that commit in a sibling
# release, point current at it, and restart Ladder.
#
# Layout, rooted at /opt/ladder unless LADDER_ROOT is set:
#   releases/<sha>/   one checkout, its .venv, and web/.next
#   current           symlink to the release that should run
#   shared/.env       secrets and settings, linked into each release
#   shared/data       LADDER_DATA, outside every release
#
# The live process keeps serving while the new release is built. A failed
# health check points current back at the previous release and restarts.
# Caddy or nginx is not restarted.

set -euo pipefail

# bash reads a script as it runs. Copy it first so flipping the current
# symlink cannot change the rest of this update.
if [[ -z "${LADDER_UPDATE_INNER:-}" ]]; then
  script_path="$(readlink -f "${BASH_SOURCE[0]}")"
  copy="$(mktemp "${TMPDIR:-/tmp}/ladder-update.XXXXXX")"
  trap 'rm -f "$copy"' EXIT
  cp "$script_path" "$copy"
  export LADDER_UPDATE_INNER=1
  export LADDER_UPDATE_SCRIPT="$script_path"
  export LADDER_UPDATE_COPY="$copy"
  exec bash "$copy"
fi

script_path="${LADDER_UPDATE_SCRIPT:?}"
script_copy="${LADDER_UPDATE_COPY:-}"
unset LADDER_UPDATE_INNER LADDER_UPDATE_SCRIPT LADDER_UPDATE_COPY
if [[ -n "$script_copy" ]]; then
  trap 'rm -f "$script_copy"' EXIT
fi
trap 'exit 143' TERM
trap 'exit 130' INT

root_dir() {
  if [[ -n "${LADDER_ROOT:-}" ]]; then
    printf '%s' "$LADDER_ROOT"
    return 0
  fi
  local release parent
  release="$(dirname "$(dirname "$script_path")")"
  parent="$(dirname "$release")"
  if [[ "$(basename "$parent")" == "releases" ]]; then
    dirname "$parent"
    return 0
  fi
  printf '%s' "/opt/ladder"
}

root="$(root_dir)"
releases="$root/releases"
shared="$root/shared"
current_link="$root/current"
mirror="$root/repo.git"

env_file_value() {
  local want="$1"
  local file="$2"
  local line key value
  [[ -f "$file" ]] || return 1
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line#"${line%%[![:space:]]*}"}"
    [[ -z "$line" || "$line" == \#* ]] && continue
    [[ "$line" != *=* ]] && continue
    key="${line%%=*}"
    key="${key%"${key##*[![:space:]]}"}"
    [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue
    [[ "$key" == "$want" ]] || continue
    value="${line#*=}"
    value="${value#"${value%%[![:space:]]*}"}"
    value="${value%"${value##*[![:space:]]}"}"
    value="${value#\"}"
    value="${value%\"}"
    value="${value#\'}"
    value="${value%\'}"
    printf '%s' "$value"
    return 0
  done < "$file"
  return 1
}

load_ports() {
  local from_file=""
  local env_file="$shared/.env"
  if [[ -z "${LADDER_PORT+x}" ]]; then
    if from_file="$(env_file_value LADDER_PORT "$env_file")"; then
      LADDER_PORT="$from_file"
    else
      LADDER_PORT="8000"
    fi
  fi
  if [[ -z "${PORT+x}" ]]; then
    if from_file="$(env_file_value PORT "$env_file")"; then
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

current_release() {
  if [[ -L "$current_link" || -d "$current_link" ]]; then
    readlink -f "$current_link"
  fi
}

point_current() {
  local target="$1"
  local name
  name="$(basename "$target")"
  ln -sfn "releases/$name" "$root/current.next"
  mv -Tf "$root/current.next" "$current_link"
}

build_release() {
  local dest="$1"
  (
    cd "$dest" || exit 1
    uv sync --frozen --no-dev || exit 1
    cd "$dest/web" || exit 1
    npm ci && npm run build
  )
}

restart_unit() {
  # Close the lock fd so a restarted process cannot keep the update lock.
  if [[ "$(id -u)" -eq 0 ]]; then
    systemctl restart "$unit" 9>&- || return 1
    return 0
  fi
  if ! sudo -n systemctl restart "$unit" 9>&-; then
    echo "Could not restart ${unit}. Allow this user to run: sudo -n systemctl restart ${unit}" >&2
    return 1
  fi
}

health_ok() {
  local python_bin="python3"
  "$python_bin" - "$LADDER_PORT" "$PORT" >/dev/null 2>&1 <<'PY'
import json
import sys
from contextlib import closing
from http.client import HTTPConnection

def get(port, path, content_type):
    with closing(HTTPConnection("127.0.0.1", int(port), timeout=2)) as conn:
        conn.request("GET", path)
        with conn.getresponse() as response:
            if response.status != 200 or response.headers.get_content_type() != content_type:
                raise SystemExit(1)
            return response.read()

api_port, site_port = sys.argv[1:]
health = json.loads(get(api_port, "/health", "application/json"))
if health.get("ok") is not True:
    raise SystemExit(1)
# Older releases restored by rollback signal an offline page only through copy.
page = get(site_port, "/", "text/html")
if b"<main" not in page or b'data-ladder-offline="true"' in page or b"The rating service is not running." in page:
    raise SystemExit(1)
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

github_repo() {
  if [[ -n "${LADDER_GITHUB_REPO:-}" ]]; then
    printf '%s' "$LADDER_GITHUB_REPO"
    return 0
  fi
  local url=""
  if [[ -d "$mirror" ]]; then
    url="$(git --git-dir="$mirror" remote get-url origin 2>/dev/null || true)"
  fi
  if [[ -z "$url" && -n "${LADDER_ORIGIN:-}" ]]; then
    url="$LADDER_ORIGIN"
  fi
  python3 - "$url" <<'PY'
import re
import sys

url = sys.argv[1].strip()
match = re.search(r"github\.com[:/](?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?/?$", url)
if not match:
    raise SystemExit(1)
print(f"{match.group('owner')}/{match.group('repo')}")
PY
}

# 0 when the CI workflow for this sha succeeded.
# 2 when the run is missing, still going, or not successful.
# 1 when GitHub could not be asked.
ci_green() {
  local sha="$1"
  local repo api url
  if [[ ! "$sha" =~ ^[0-9a-f]{7,40}$ ]]; then
    echo "Refusing to check CI for an unexpected commit id." >&2
    return 1
  fi
  if ! repo="$(github_repo)"; then
    echo "Could not read the GitHub repository from the origin URL." >&2
    return 1
  fi
  if [[ ! "$repo" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]]; then
    echo "GitHub repository name is not usable." >&2
    return 1
  fi
  api="${LADDER_GITHUB_API:-https://api.github.com}"
  url="${api%/}/repos/${repo}/actions/workflows/ci.yml/runs?head_sha=${sha}&per_page=20"
  python3 - "$url" "$sha" <<'PY'
import json
import os
import sys
import urllib.error
import urllib.request

url, sha = sys.argv[1], sys.argv[2]
headers = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "ladder-update",
}
token = os.environ.get("LADDER_GITHUB_TOKEN", "").strip()
if token:
    headers["Authorization"] = f"Bearer {token}"
request = urllib.request.Request(url, headers=headers)
try:
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = json.load(response)
except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
    raise SystemExit(1)

runs = []
for run in payload.get("workflow_runs") or []:
    if run.get("head_sha") != sha:
        continue
    if run.get("event") not in (None, "push", "workflow_dispatch"):
        continue
    if run.get("head_branch") not in (None, "main"):
        continue
    runs.append(run)
if not runs:
    raise SystemExit(2)
runs.sort(key=lambda run: (run.get("run_started_at") or "", run.get("id") or 0))
latest = runs[-1]
if latest.get("status") != "completed":
    raise SystemExit(2)
if latest.get("conclusion") != "success":
    raise SystemExit(2)
raise SystemExit(0)
PY
}

ensure_mirror() {
  local url=""
  if [[ -d "$mirror" ]]; then
    return 0
  fi
  if [[ -n "${LADDER_ORIGIN:-}" ]]; then
    url="$LADDER_ORIGIN"
  elif [[ -n "$(current_release)" && -d "$(current_release)/.git" ]]; then
    url="$(git -C "$(current_release)" remote get-url origin)"
  fi
  if [[ -z "$url" ]]; then
    echo "No git mirror at ${mirror}. Clone the repository there, or set LADDER_ORIGIN." >&2
    return 1
  fi
  git clone --bare "$url" "$mirror"
}

fetch_main() {
  git --git-dir="$mirror" fetch origin "+refs/heads/main:refs/remotes/origin/main"
  git --git-dir="$mirror" rev-parse refs/remotes/origin/main
}

clone_release() {
  local sha="$1"
  local dest="$releases/$sha"
  rm -rf "$dest"
  git clone --no-hardlinks --no-checkout "$mirror" "$dest"
  git -C "$dest" checkout --detach "$sha"
  if [[ -f "$shared/.env" ]]; then
    ln -sfn "$shared/.env" "$dest/.env"
  fi
}

prune_releases() {
  local keep_current="$1"
  local keep_previous="$2"
  local dir name
  [[ -d "$releases" ]] || return 0
  for dir in "$releases"/*; do
    [[ -d "$dir" ]] || continue
    name="$(basename "$dir")"
    [[ "$name" =~ ^[0-9a-f]{7,40}$ ]] || continue
    if [[ "$name" == "$keep_current" || "$name" == "$keep_previous" ]]; then
      continue
    fi
    rm -rf "$dir"
  done
}

rollback() {
  local previous="$1"
  local failed="$2"
  if [[ -z "$previous" || ! -d "$previous" ]]; then
    echo "No previous release to restore." >&2
    return 1
  fi
  point_current "$previous"
  restart_unit || return 1
  wait_ready || return 1
  if [[ -n "$failed" && -d "$releases/$failed" && "$failed" != "$(basename "$previous")" ]]; then
    rm -rf "$releases/$failed"
  fi
}

main() {
  local remote_sha current_path current_sha previous_path previous_sha dest
  local ci_status=0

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
  if ! command -v python3 >/dev/null 2>&1; then
    echo "Python is required to check CI and to see that the service came back." >&2
    exit 1
  fi

  mkdir -p "$releases" "$shared" "$shared/data"

  exec 9>"$root/update.lock"
  if ! flock -n 9; then
    exit 0
  fi

  ensure_mirror
  remote_sha="$(fetch_main)"
  remote_sha="${remote_sha//$'\n'/}"
  if [[ ! "$remote_sha" =~ ^[0-9a-f]{40}$ ]]; then
    echo "origin/main did not resolve to a commit." >&2
    exit 1
  fi

  current_path="$(current_release || true)"
  current_sha=""
  if [[ -n "$current_path" ]]; then
    current_sha="$(basename "$current_path")"
  fi
  if [[ -n "$current_sha" && "$current_sha" == "$remote_sha" ]]; then
    exit 0
  fi

  set +e
  ci_green "$remote_sha"
  ci_status=$?
  set -e
  if [[ "$ci_status" -eq 2 ]]; then
    echo "CI for ${remote_sha} is not successful yet. Staying on the current release."
    exit 0
  fi
  if [[ "$ci_status" -ne 0 ]]; then
    echo "Could not read CI status for ${remote_sha}." >&2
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

  load_ports

  previous_path="$current_path"
  previous_sha=""
  if [[ -n "$previous_path" ]]; then
    previous_sha="$(basename "$previous_path")"
  fi

  dest="$releases/$remote_sha"
  echo "Building ${remote_sha} beside the live release."
  if ! clone_release "$remote_sha" || ! build_release "$dest"; then
    echo "Install or build failed. The live release stays in place." >&2
    rm -rf "$dest"
    exit 1
  fi

  point_current "$dest"
  if ! restart_unit || ! wait_ready; then
    echo "The new process did not become ready. Restoring the previous release." >&2
    if ! rollback "$previous_path" "$remote_sha"; then
      echo "Rollback did not bring the previous release back up." >&2
    fi
    exit 1
  fi

  prune_releases "$remote_sha" "$previous_sha"
  echo "Ready at ${remote_sha}."
}

main
