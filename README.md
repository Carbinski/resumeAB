# resumeAB
Ranking resumes with AB testing via Jev!

## Install

You need Python 3.11 or newer and [uv](https://docs.astral.sh/uv/). `uv.lock` pins every Python dependency; install exactly those versions into `.venv`:

```bash
uv sync --frozen               # add --no-dev on the server
cp .env.example .env  # then set TYPESAFE_API_KEY
```

After changing dependencies in `pyproject.toml`, run `uv lock` and commit `uv.lock`. CI (`.github/workflows/ci.yml`) checks the lockfile, runs Ruff and the tests on Python 3.12 (tests also run on 3.11), lints, type-checks and builds the site, and audits both dependency trees in their own jobs. Dependabot (`.github/dependabot.yml`) opens one grouped pull request a week for GitHub Actions, `web/package-lock.json`, and `uv.lock`. The Python update changes the lockfile and leaves the version floors in `pyproject.toml`. `scripts/check.sh` runs the secret check, lockfile, Ruff, test, address-gate, site unit test, lint, build, and type-check steps on the Python you have installed. CI fails if `.env` is tracked or a workflow reads `TYPESAFE_API_KEY` from GitHub Actions secrets.

## Supported formats

Resumes and job descriptions can be `.txt`, `.pdf`, `.docx`, or `.tex`. Each is converted to plain text before comparison, so the judge sees content rather than formatting. Legacy `.doc` files and image-only (scanned) PDFs are not supported.

## Website

The site in `web/` talks to a small API in this package. Accounts, redacted résumé text, and ratings live in `data/` (gitignored). Redaction of name, email, phone, URL, street address, a US Social Security number, and a labeled date of birth happens locally before a résumé is stored or sent to Jev. The uploaded file is deleted as soon as its text is extracted, and each account keeps the text of its newest 20 versions.

```bash
uv run python -m resume_ab.api   # http://127.0.0.1:8000
cd web && npm install && npm run dev
```

Production on one machine is `scripts/start.sh`. Build the site first (`cd web && npm run build`). The script binds the API to `127.0.0.1`, then serves the site on `127.0.0.1:3000`. That port is a gate in front of Next.js. Put HTTPS in front of it with `deploy/Caddyfile` (simplest; Caddy fetches the certificate) or `deploy/nginx.conf`, replacing `ladder.example.com` with your domain. Copy `.env.example` to `.env` and set `TYPESAFE_API_KEY` there.

That machine picks up new commits with `scripts/update.sh`. The layout is `/opt/ladder`, owned by the account `ladder`:

- `/opt/ladder/releases/<sha>/` is one checkout, its `.venv`, and `web/.next`.
- `/opt/ladder/current` is a symlink to the release that should be running.
- `/opt/ladder/shared/.env` holds `TYPESAFE_API_KEY` and the other settings. Each release links `.env` to that file.
- `/opt/ladder/shared/data` is `LADDER_DATA` (`ladder.db` and blobs). It stays outside every release. [Back up only the database](#backup-and-restore).

Give the bare mirror at `/opt/ladder/repo.git` a read-only deploy key so it can `git fetch`. Create it with `git clone --bare` of this repository, or set `LADDER_ORIGIN` before the first update. Copy `deploy/ladder.service`, `deploy/ladder-update.service`, and `deploy/ladder-update.timer` to `/etc/systemd/system/`. The app unit runs `/opt/ladder/current/scripts/start.sh` with `WorkingDirectory=/opt/ladder/current` and `LADDER_DATA=/opt/ladder/shared/data`. Allow the `ladder` user to restart only the app unit. Install `deploy/ladder-update.sudoers` as `/etc/sudoers.d/ladder-update`:

```
Defaults:ladder !requiretty
ladder ALL=(root) NOPASSWD: /usr/bin/systemctl restart ladder.service
```

Use the path of `systemctl` on that machine. Then `systemctl daemon-reload` and `systemctl enable --now` the app service and the timer (`ladder.service` and `ladder-update.timer`). The timer is the only trigger. A couple of minutes after boot, and two minutes after each run finishes, it fetches `main`, and it deploys that commit only after GitHub reports the CI workflow as successful. A red or unfinished push stays on the current release. The new commit is cloned into `releases/<sha>`, then `uv sync --frozen --no-dev`, `npm ci`, and `npm run build` run there while the live process keeps serving. The script then points `current` at the new directory and runs `systemctl restart ladder`. A second run exits while an update is in progress. Caddy or nginx keeps running. If the install or the build fails, the live release stays in place.

Readiness requires a successful SQLite read at `http://127.0.0.1:$LADDER_PORT/health` (default 8000) and an HTTP 200 homepage through the gate at `http://127.0.0.1:$PORT/` (default 3000) without the offline marker. On failure the updater switches `current` back, restarts, checks the previous release and exits non-zero. A successful switch keeps only the current and previous releases. Rollback changes code, not the shared database. Back up before migrations and keep schema changes compatible with the previous release.

One API process owns the database, placement queue and rolling budget. It restarts jobs left `placing` or `provisional` from their saved schedule and matches. `git`, `uv`, `npm`, and `systemctl` must be on the PATH systemd gives the update user. If `uv` lives in `~/.local/bin`, add it with `Environment=PATH=` on the update service. `LADDER_PORT` and `PORT` stay in `shared/.env`, which both scripts read. A private repository can set `LADDER_GITHUB_TOKEN` for the update service.

Set `TYPESAFE_API_KEY` in `.env` before uploading. Each published résumé is compared with at most eight opponents on a shared overall ladder, and eight more on its major, in both reading orders. Interns and new grads share those ladders. Synthetic calibration résumés are seeded automatically and never appear on the public board.

For debugging extraction and redaction, `LADDER_TEXT_LOG=1` appends each upload's extracted text (before redaction) and redacted text to `data/logs/resume-text.log`. It is off by default. That log rotates at 8 MiB, keeps three older files, stays on the API machine, and is not copied to the process output. The browser never receives it. Deleting a version or an account removes its records from the current and rotated files. With the log off, the API warns at startup if files from an earlier run are still there; delete them with `rm data/logs/resume-text.log*`.

`LADDER_KEEP_PARSED=1` keeps a second copy of each stored upload: the parser's plain text, before redaction, at `data/archive/<user id>/<resume id>.txt` (mode 600). The original file is still deleted after extraction. The archive stops accepting new files once writing one would pass `LADDER_KEEP_PARSED_BYTES` (default 64 MiB). The upload and its rating still succeed, and copies already saved stay. Deleting a version or an account removes its files and frees that space, including when the switch is off. With the switch off, the API warns at startup if `data/archive` still has files; delete them with `rm -r data/archive`. The directory stays on the API machine and is not served to the browser.

### Backup and restore

As `ladder`, take a daily snapshot and another before migrations. Run from `/opt/ladder/current` with the API online:

```bash
umask 077
backups=/opt/ladder/shared/backups
mkdir -p "$backups"
snapshot="$backups/ladder-$(date -u +%Y%m%dT%H%M%SZ).db"
.venv/bin/python scripts/backup.py /opt/ladder/shared/data/ladder.db "$snapshot"
```

The script opens the source read-only, uses SQLite's online backup API (including committed WAL changes), checks integrity and core tables, then publishes a single mode `0600` file. It refuses to overwrite an existing database or reuse a path with SQLite sidecars. Never copy the live file directly or archive the directory. Exclude `.env`, keys, `blobs/`, `archive/` and `logs/`: uploads and debug files can contain unredacted text. No API key is needed.

Snapshots still contain sensitive account data, password and session hashes, notes and redacted résumés. Keep them outside the checkout on encrypted storage. After a successful run, encrypt and transfer **only the snapshot** to restricted off-host storage with separate key management. Verify receipt, remove local staging copies and expire off-host copies after 30 days. Alert on failure or a missed daily backup. Scheduling, transfer and expiry are operator tasks; the script runs locally only.

**Restore drill:** in a development checkout, run `uv run --frozen pytest -q tests/test_backup.py` to check two versions, match counts, Elo and category ratings with a fake judge in temporary directories. Periodically retrieve and decrypt a trusted off-host snapshot into a private location. Set `snapshot` to that file and restore into an empty directory, never the live data path:

```bash
drill=$(mktemp -d /opt/ladder/shared/drill.XXXXXXXX) &&
  .venv/bin/python scripts/backup.py "$snapshot" "$drill/ladder.db"
```

Check the exit status and compare version and rating counts with expectations offline. Don't start the API for a drill: startup can resume scoring. Remove drill copies when done.

**Disaster recovery:**

1. Pause `ladder-update.timer`, wait for any update to finish, stop `ladder.service` and keep traffic blocked. Restore the latest verified snapshot into a fresh drill directory as above. Changes since that snapshot may be lost.
2. A restore can resurrect deleted data. Reconcile later account and version deletions against surviving tombstones or a separate protected deletion record. Reapply them on the isolated copy with `Store.delete_account` and `Store.delete_resume`. If deletion history is uncertain, keep the restore offline until reconciled.
3. Clear restored sessions (`DELETE FROM sessions;`), commit and verify deletions and `PRAGMA integrity_check` again. Close all connections. Move the old data directory aside intact, including any SQLite sidecars. Install the verified directory as `/opt/ladder/shared/data` owned by `ladder` (directory `0700`, database `0600`).
4. Restart the service, check `/health`, version history and ratings, then reopen traffic and restart the timer. Dispose of superseded local copies securely.

### Logging and analytics

The API writes one access line per request (`GET /versions 200 12ms`) and the site writes `[site]` lines for page loads and proxied calls. Query strings are not logged, so a people search does not put a name in the log. uvicorn's own access log is off for that reason. `GET /health` is skipped. A `GET /versions` slower than 500ms is logged as `slow` and, at most once a minute, stored as `request.slow`.

Product counts live in the `events` table of `ladder.db`: page and section views, signups, uploads, placements (pool, status, match count, age), compares, and judge errors. A row is a name plus short labels. It does not store résumé text, file names, emails, passwords, or search queries. Deleting an account deletes the rows tied to it. Rows older than 90 days are deleted, and the table keeps at most 100,000. The browser sends page and section views to `POST /events` and skips that when Do Not Track or Global Privacy Control is set. The Content Security Policy stays on this origin.

Read the counts on the machine:

```bash
python -m resume_ab.analytics          # last 7 days, JSON on stdout
python -m resume_ab.analytics --days 30
```

`placements` reports median queue wait, execution, total time from enqueue to finish, and cumulative refit time per job (including lock wait). Before this change `medianAgeMs` excluded queue wait; older rows do not contribute to the new breakdown. Resumed work starts a new timing interval. `judgeErrors` groups failures by kind. Run `uv run --frozen pytest -q -s tests/test_placement_load.py` in development for a repeatable four-upload test with a paced fake judge.

Set `LADDER_ANALYTICS_TOKEN` to at least 16 characters to also open `GET /analytics` on the API port (`127.0.0.1` only). Call it with `Authorization: Bearer <token>`. The site proxy does not forward that header. A missing or short token leaves the route as a 404. The JSON includes request timings for the current API process; those reset on restart, and the access log is the history.

### Limits and the proxy in front

- Files are capped at 20 MB, and the API refuses any request body more than 1 MiB over that before reading it. PDFs over 5 pages, `.docx` archives that expand past 50 MB, and text sources over a million characters are rejected. The size limit is `MAX_UPLOAD_MB` in `resume_ab/api.py` and in `web/lib/brand.ts`; change both together.
- Rate limits are per process and reset on restart: 30 login attempts per IP every 5 minutes, 10 failed logins per email every 15 minutes, 10 signups per IP an hour, and, per account per hour, 30 uploads, 60 lab comparisons and 30 discipline ratings. A limited request gets `429` with `Retry-After`.
- Across all accounts, the API reserves at most `LADDER_DAILY_COMPARISONS` comparisons per rolling 24 hours (default 2500). A publication plans up to 17 comparisons: 8 overall, 8 major and 1 category pass, each in two reading orders. Cache hits are free. Each new attempt is recorded in `judge_attempts` before contacting Jev, so a failure or restart does not refund it. The first upgrade seeds the window from recent cached results. A crash between the external call and saving its result can require a new paid attempt. Past the ceiling, Lab returns `503`; failed placements can be retried after capacity frees up. The API logs warnings at 80% and at the ceiling. Set a spending limit on the Jev account as well.
- Per-IP limits read the client address from the last `X-Forwarded-For` entry that Next.js sees. `scripts/start.sh` listens on port 3000 with `scripts/address-gate.mjs` in front of Next.js, and Next.js itself listens on `127.0.0.1` at `LADDER_NEXT_PORT` (default 3001). Do not publish that port. The gate keeps the last forwarded address when the connection comes from loopback, which is the one HTTPS proxy, and replaces the header with the socket address for any other connection. A client who can open port 3000 cannot choose the limit address. Exactly one HTTPS proxy belongs in front of port 3000, it must connect from loopback, and it must put the address it saw in `X-Forwarded-For`. `deploy/Caddyfile` and `deploy/nginx.conf` do; nginx needs `proxy_set_header X-Forwarded-For $remote_addr;`, and also `Host`, `client_max_body_size` and a longer read timeout, or writes, uploads or lab comparisons fail. Without the address every visitor shares one login budget; with `LADDER_SECURE_COOKIES=1` the API logs a warning the first time a sign-in arrives from a loopback address. To check a deployment, send 31 bad logins from one machine: the last should get `429`, and a login from another network should still get `401`. A second hop, such as a CDN in front of that proxy, still attributes the limit to that hop. Teaching `clientAddress` in `web/app/api/ladder/[...path]/route.ts` to skip a hop has to name that proxy's addresses; skipping by position would trust an earlier entry the client can set.
- The interactive API docs (`/docs`, `/redoc`, `/openapi.json`) are off. The site sends a nonce-based Content Security Policy from `web/proxy.ts` and the other security headers from `web/next.config.ts`.

## Caching

The API caches both reading orders in SQLite. Overall placement and the six-question Lab use separate keys; old `overall` entries are reused only for matching question sets. Simultaneous requests for an equivalent pair share a successful call. A Lab comparison never writes a ladder match.

The standalone CLI uses `matches.jsonl` instead, outside the API budget. Pass `--no-cache` to force fresh CLI calls.

See [deployment and scaling notes](docs/next-steps.md) for the current architecture and historical product proposals.
