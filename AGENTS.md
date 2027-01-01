# Agent notes

Before you finish a change, run the same verify steps CI runs:

```bash
uv sync --frozen          # once, or after a lockfile change
cd web && npm ci          # once, or after a lockfile change
cd .. && scripts/check.sh
```

`scripts/check.sh` checks `uv.lock`, runs Ruff (`ruff check` and `ruff format --check`), runs pytest, then runs the address-gate tests and the site unit tests, and lints, builds, and type-checks the site. Type-checking runs after the build because Next generates route types then. The script uses whatever Python `uv` has installed. GitHub Actions (`.github/workflows/ci.yml`) runs those same steps on Python 3.11 and 3.12. It audits both dependency trees in their own jobs, so a new advisory does not hide a test or build failure. Dependabot opens one grouped pull request a week for GitHub Actions, the site's npm lockfile, and `uv.lock`.

Tests use the fake judge in `tests/fakes.py`. They do not need `TYPESAFE_API_KEY`. Do not commit `.env`, and do not add `TYPESAFE_API_KEY` or `LADDER_*` as GitHub Actions secrets. `scripts/check-secrets.sh` fails if `.env` is tracked or a workflow reads one of those secrets. `scripts/smoke.sh` sets a dummy key.

`tests/test_web_contract.py` reads the TypeScript for the upload cap, the majors, the six judge prompts, and the Elo scale. Change both sides together. Field blurbs in `web/lib/fields.ts` and `FIELD_DESCRIPTIONS` in `resume_ab/categories.py` are separate sentences and stay out of that test.

`web/lib/payloads.ts` is the account, version, and compare JSON from the fake judge. `tests/test_payload_contract.py` fails when the API returns something else. The `satisfies` checks in that file fail the site type-check when `web/lib/types.ts` disagrees. Update the fixture and the types together.

`scripts/smoke.sh` builds the site and runs `scripts/start.sh` with a dummy `TYPESAFE_API_KEY`. It checks `/health`, the homepage security headers, and that a cross-site `POST /api/ladder/compare` is refused. CI runs it. It does not call Jev. Run it after changing `web/proxy.ts`, `web/next.config.ts`, `web/app/api/ladder/[...path]/route.ts`, or `scripts/start.sh`.
