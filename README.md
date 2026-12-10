# resumeAB
Ranking resumes with AB testing via Jev!

## Install

You need Python 3.11 or newer and [uv](https://docs.astral.sh/uv/). `uv.lock` pins every Python dependency; install exactly those versions into `.venv`:

```bash
uv sync --frozen               # add --no-dev on the server
cp .env.example .env  # then set TYPESAFE_API_KEY
```

After changing dependencies in `pyproject.toml`, run `uv lock` and commit `uv.lock`. CI (`.github/workflows/ci.yml`) checks the lockfile, runs Ruff and the tests on Python 3.12 (tests also run on 3.11), lints, type-checks and builds the site, and audits both dependency trees in their own jobs. Dependabot (`.github/dependabot.yml`) opens one grouped pull request a week for GitHub Actions, `web/package-lock.json`, and `uv.lock`. The Python update changes the lockfile and leaves the version floors in `pyproject.toml`. `scripts/check.sh` runs the secret check, lockfile, Ruff, test, lint, build, and type-check steps on the Python you have installed. CI fails if `.env` is tracked or a workflow reads `TYPESAFE_API_KEY` from GitHub Actions secrets.

## Supported formats

Resumes and job descriptions can be `.txt`, `.pdf`, `.docx`, or `.tex`. Each is converted to plain text before comparison, so the judge sees content rather than formatting. Legacy `.doc` files and image-only (scanned) PDFs are not supported.

## Website

The site in `web/` talks to a small API in this package. Accounts, redacted résumé text, and ratings live in `data/` (gitignored). Redaction of name, email, phone, URL, street address, a US Social Security number, and a labeled date of birth happens locally before a résumé is stored or sent to Jev. The uploaded file is deleted as soon as its text is extracted, and each account keeps the text of its newest 20 versions.

```bash
uv run python -m resume_ab.api   # http://127.0.0.1:8000
cd web && npm install && npm run dev
```

Production on one machine is `scripts/start.sh`. Build the site first (`cd web && npm run build`). The script binds the API to `127.0.0.1`, then serves the site on `127.0.0.1:3000`. That port is a gate in front of Next.js. Put HTTPS in front of it with `deploy/Caddyfile` (simplest; Caddy fetches the certificate) or `deploy/nginx.conf`, replacing `ladder.example.com` with your domain. Copy `.env.example` to `.env` and set `TYPESAFE_API_KEY` there.

That machine picks up new commits with `scripts/update.sh`. Use a separate production checkout, not a working tree where someone edits. Give that checkout a read-only deploy key so it can `git fetch`. Copy `deploy/ladder.service`, `deploy/ladder-update.service`, and `deploy/ladder-update.timer` to `/etc/systemd/system/`, set `WorkingDirectory` and `User` on the two services, and edit those copies so the checkout stays clean. The placeholders are the account `ladder` and the path `/path/to/checkout`. Allow that user to restart only the app unit. `/etc/sudoers.d/ladder-update` is:

```
Defaults:ladder !requiretty
ladder ALL=(root) NOPASSWD: /usr/bin/systemctl restart ladder.service
```

Use the path of `systemctl` on that machine. Then `systemctl daemon-reload` and `systemctl enable --now` the app service and the timer (`ladder.service` and `ladder-update.timer`). The timer is the only trigger. A couple of minutes after boot, and five minutes after each run finishes, it fast-forwards `origin/main`, runs `uv sync --frozen --no-dev`, runs `npm ci` and `npm run build` in `web/`, and restarts the app. A second run exits while an update is still in progress. Caddy or nginx keeps running. The script does not call the GitHub checks API. CI on main is the gate. The box only fast-forwards `origin/main`. If the install, the build, or the health check fails, it checks out the previous commit, rebuilds, restarts, and exits non-zero. The health check is `http://127.0.0.1:$LADDER_PORT/health` (default port 8000) and a listener on `127.0.0.1:$PORT` (default 3000). A restart is safe for in-progress ratings: the API respawns memberships left in `placing` or `provisional`. Each machine has its own `ladder.db`. This keeps code in sync. It does not make a second API process share sessions or that database. `git`, `uv`, `npm`, and `systemctl` must be on the PATH systemd gives the update user. If `uv` lives in `~/.local/bin`, add it with `Environment=PATH=` on the update service. `LADDER_PORT` and `PORT` stay in `.env`, which both scripts read.

Set `TYPESAFE_API_KEY` in `.env` before uploading. Each published résumé is compared with at most eight opponents on a shared overall ladder, and eight more on its major, in both reading orders. Interns and new grads share those ladders. Synthetic calibration résumés are seeded automatically and never appear on the public board.

For debugging extraction and redaction, `LADDER_TEXT_LOG=1` appends each upload's extracted text (before redaction) and redacted text to `data/logs/resume-text.log`. It is off by default. That log rotates at 8 MiB, keeps three older files, stays on the API machine, and is not copied to the process output. The browser never receives it. Deleting a version or an account removes its records from the current and rotated files. With the log off, the API warns at startup if files from an earlier run are still there; delete them with `rm data/logs/resume-text.log*`.

`LADDER_KEEP_PARSED=1` keeps a second copy of each stored upload: the parser's plain text, before redaction, at `data/archive/<user id>/<resume id>.txt` (mode 600). The original file is still deleted after extraction. The archive stops accepting new files once writing one would pass `LADDER_KEEP_PARSED_BYTES` (default 64 MiB). The upload and its rating still succeed, and copies already saved stay. Deleting a version or an account removes its files and frees that space, including when the switch is off. With the switch off, the API warns at startup if `data/archive` still has files; delete them with `rm -r data/archive`. The directory stays on the API machine and is not served to the browser.

### Logging and analytics

The API writes one access line per request (`GET /versions 200 12ms`) and the site writes `[site]` lines for page loads and proxied calls. Query strings are not logged, so a people search does not put a name in the log. uvicorn's own access log is off for that reason. `GET /health` is skipped. A `GET /versions` slower than 500ms is logged as `slow` and, at most once a minute, stored as `request.slow`.

Product counts live in the `events` table of `ladder.db`: page and section views, signups, uploads, placements (pool, status, match count, age), compares, and judge errors. A row is a name plus short labels. It does not store résumé text, file names, emails, passwords, or search queries. Deleting an account deletes the rows tied to it. Rows older than 90 days are deleted, and the table keeps at most 100,000. The browser sends page and section views to `POST /events` and skips that when Do Not Track or Global Privacy Control is set. The Content Security Policy stays on this origin.

Read the counts on the machine:

```bash
python -m resume_ab.analytics          # last 7 days, JSON on stdout
python -m resume_ab.analytics --days 30
```

Set `LADDER_ANALYTICS_TOKEN` to at least 16 characters to also open `GET /analytics` on the API port (`127.0.0.1` only). Call it with `Authorization: Bearer <token>`. The site proxy does not forward that header. A missing or short token leaves the route as a 404. The JSON includes request timings for the current API process; those reset on restart, and the access log is the history.

### Limits and the proxy in front

- Files are capped at 20 MB, and the API refuses any request body more than 1 MiB over that before reading it. PDFs over 5 pages, `.docx` archives that expand past 50 MB, and text sources over a million characters are rejected. The size limit is `MAX_UPLOAD_MB` in `resume_ab/api.py` and in `web/lib/brand.ts`; change both together.
- Rate limits are per process and reset on restart: 30 login attempts per IP every 5 minutes, 10 failed logins per email every 15 minutes, 10 signups per IP an hour, and, per account per hour, 30 uploads, 60 lab comparisons and 30 discipline ratings. A limited request gets `429` with `Retry-After`.
- Across all accounts, the API runs at most `LADDER_DAILY_COMPARISONS` judge comparisons (two Jev requests each) in any 24 hours; the default is 2500, and a fully placed résumé uses up to 9. Comparisons stored in `ladder.db` count after a restart, and cached pairs are free. Past the ceiling, lab comparisons get `503` and placements stop with "Ladder has reached its scoring limit for today"; uploading the same résumé or rating the discipline again later picks up where they stopped. The startup log shows the ceiling and how much is used, and the API logs a warning at 80% and when it is reached. This caps runaway use; a spending limit on the Jev account is still what caps the bill.
- Per-IP limits read the client address from the last `X-Forwarded-For` entry that Next.js sees. `scripts/start.sh` listens on port 3000 with `scripts/address-gate.mjs` in front of Next.js, and Next.js itself listens on `127.0.0.1` at `LADDER_NEXT_PORT` (default 3001). Do not publish that port. The gate keeps the last forwarded address when the connection comes from loopback, which is the one HTTPS proxy, and replaces the header with the socket address for any other connection. A client who can open port 3000 cannot choose the limit address. Exactly one HTTPS proxy belongs in front of port 3000, it must connect from loopback, and it must put the address it saw in `X-Forwarded-For`. `deploy/Caddyfile` and `deploy/nginx.conf` do; nginx needs `proxy_set_header X-Forwarded-For $remote_addr;`, and also `Host`, `client_max_body_size` and a longer read timeout, or writes, uploads or lab comparisons fail. Without the address every visitor shares one login budget; with `LADDER_SECURE_COOKIES=1` the API logs a warning the first time a sign-in arrives from a loopback address. To check a deployment, send 31 bad logins from one machine: the last should get `429`, and a login from another network should still get `401`. A second hop, such as a CDN in front of that proxy, still attributes the limit to that hop. Teaching `clientAddress` in `web/app/api/ladder/[...path]/route.ts` to skip a hop has to name that proxy's addresses; skipping by position would trust an earlier entry the client can set.
- The interactive API docs (`/docs`, `/redoc`, `/openapi.json`) are off. The site sends a nonce-based Content Security Policy from `web/proxy.ts` and the other security headers from `web/next.config.ts`.

## Caching

Every comparison is appended to `matches.jsonl`, which doubles as a cache: a pair with the same resume and job description text (in either order) is reused instead of calling the API again. Pass `--no-cache` to force fresh calls.

A proposal for deploy, the signed-in page, and the next tracks is in [docs/next-steps.md](docs/next-steps.md).
