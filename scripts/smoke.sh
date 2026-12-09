#!/usr/bin/env bash
# Build the site, start the production pair, and check the paths pytest never
# imports: /health, the homepage security headers, and a cross-site write.
# The judge key is a dummy. This does not call Jev.

set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

if ! command -v npm >/dev/null 2>&1; then
  echo "Install Node.js 22 and npm first." >&2
  exit 1
fi
if ! command -v curl >/dev/null 2>&1; then
  echo "Install curl first." >&2
  exit 1
fi
if [[ ! -d "$root/web/node_modules" ]]; then
  echo "Install the site first: cd web && npm ci" >&2
  exit 1
fi
if [[ ! -x "$root/.venv/bin/python" ]]; then
  echo "Install Python dependencies first: uv sync --frozen" >&2
  exit 1
fi

echo "== Build =="
(cd "$root/web" && npm run build)

# Shell values win over .env inside scripts/start.sh. Fixed ports keep this
# off a local `npm run dev`. The dummy key must be set so a real key in the
# environment or in .env is not used.
export TYPESAFE_API_KEY="smoke-not-a-real-key"
export LADDER_DATA="$(mktemp -d)"
export LADDER_PORT="${SMOKE_LADDER_PORT:-18080}"
export PORT="${SMOKE_PORT:-13000}"
unset LADDER_API_ORIGIN

log="$(mktemp)"
pid=""

cleanup() {
  if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
    kill -TERM "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  fi
  rm -rf "$LADDER_DATA" "$log"
}
trap cleanup EXIT

echo "== Start =="
scripts/start.sh >"$log" 2>&1 &
pid=$!

ready=0
for _ in $(seq 1 60); do
  if ! kill -0 "$pid" 2>/dev/null; then
    echo "scripts/start.sh exited before the site was ready." >&2
    cat "$log" >&2 || true
    exit 1
  fi
  if curl --max-time 5 -fsS "http://127.0.0.1:${LADDER_PORT}/health" >/dev/null 2>&1 \
    && curl --max-time 20 -fsS -o /dev/null "http://127.0.0.1:${PORT}/" 2>/dev/null; then
    ready=1
    break
  fi
  sleep 0.5
done
if [[ "$ready" != 1 ]]; then
  echo "The API or the site did not become ready." >&2
  cat "$log" >&2 || true
  exit 1
fi

fail() {
  echo "$1" >&2
  exit 1
}

health="$(curl --max-time 5 -fsS "http://127.0.0.1:${LADDER_PORT}/health")"
[[ "$health" == *'"ok": true'* || "$health" == *'"ok":true'* ]] \
  || fail "GET /health did not return ok: ${health}"

page_headers="$(mktemp)"
page_body="$(mktemp)"
cleanup_page() {
  rm -f "$page_headers" "$page_body"
}
trap 'cleanup_page; cleanup' EXIT

curl --max-time 20 -sS -D "$page_headers" -o "$page_body" "http://127.0.0.1:${PORT}/"
grep -q "200" <<<"$(head -n 1 "$page_headers")" || fail "GET / was not 200: $(head -n 1 "$page_headers")"
grep -qi "^content-security-policy:.*script-src" "$page_headers" \
  || fail "Content-Security-Policy is missing script-src"
grep -qi "^content-security-policy:.*nonce-" "$page_headers" \
  || fail "Content-Security-Policy is missing a nonce"
grep -qi "^content-security-policy:.*frame-ancestors 'none'" "$page_headers" \
  || fail "Content-Security-Policy is missing frame-ancestors 'none'"
grep -qi "^x-frame-options: DENY" "$page_headers" || fail "X-Frame-Options is not DENY"
grep -qi "^x-content-type-options: nosniff" "$page_headers" \
  || fail "X-Content-Type-Options is not nosniff"
if grep -q "The rating service is not running." "$page_body"; then
  fail "The homepage rendered the offline state, so Next.js did not reach the API."
fi

cross_body="$(mktemp)"
cross_code="$(
  curl --max-time 20 -sS -o "$cross_body" -w "%{http_code}" \
    -X POST \
    -H "Sec-Fetch-Site: cross-site" \
    -H "Content-Type: application/json" \
    --data "{}" \
    "http://127.0.0.1:${PORT}/api/ladder/compare"
)"
[[ "$cross_code" == "403" ]] || fail "Cross-site POST returned ${cross_code}, expected 403"
grep -q "Cross-site requests are not allowed." "$cross_body" \
  || fail "Cross-site POST body was: $(cat "$cross_body")"
rm -f "$cross_body"

echo "Smoke passed."
