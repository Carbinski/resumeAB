# What to build next

This is a proposal for the maintainer. It does not change how ratings work. The site is a Next.js app in `web/` that proxies to one FastAPI process in `resume_ab/`. Accounts, redacted résumé text, sessions, and Elo live in one SQLite file. Uploaded files are deleted once their text is extracted.

## 1. Deploying, and what a crowd would hit

### How a request runs today

`python -m resume_ab.api` starts one uvicorn process. `build_default_app` in `resume_ab/api.py` binds `127.0.0.1:8000` unless `LADDER_HOST` / `LADDER_PORT` say otherwise, opens `LADDER_DATA` (default `data/`), and builds one `Store` on `data/ladder.db` plus `data/blobs`. There is no worker flag. A second uvicorn worker would be a second process with its own memory and its own view of in-flight jobs.

The browser only talks to Next.js. `web/app/page.tsx` is `force-dynamic` and loads `/versions` and `/me` through `web/lib/server-api.ts`. Everything else goes to `/api/ladder/...`, which `web/app/api/ladder/[...path]/route.ts` forwards to `LADDER_API_ORIGIN` (default `http://127.0.0.1:8000`). The proxy keeps the `ladder_session` cookie, marks it `HttpOnly` and `SameSite=Lax`, and adds `Secure` when the public request is HTTPS. It refuses cross-site writes (by `Sec-Fetch-Site`, then `Origin`), caps upload bodies just over the 20 MB file limit, and returns `504` if the API takes longer than three minutes. The API sets the same cookie for 30 days (`create_session` in `resume_ab/store.py`). The session row stores a hash of the token, not the token.

Publishing a résumé rates it outside the HTTP request. `_start_ladders` inserts a membership in `overall` and in `field:{discipline}`, and `spawn` starts a daemon thread for each. The thread runs `place_resume`. Category scores run only on the major pool. The browser polls: `uploadResume` in `web/lib/api.ts` checks every 1.5s for up to 10 minutes, and `LadderProvider` polls every 2s while any version is still `placing` or `provisional`.

### Where the eight matchups go

`MATCH_BUDGET` in `resume_ab/cohort.py` is 8. `place_resume` in `resume_ab/place.py` plays opponents chosen by `select_opponents` until that budget is used, the pool runs out, or the early stop hits (4 matchups played, and the last three win probabilities sit within 0.08). Status becomes `provisional` after 2.

Each matchup is one `compare_resumes` call. That function in `resume_ab/compare.py` makes two sequential Jev requests (`jev-latest`, both reading orders) so position bias can be averaged. A published résumé then gets one more categorized comparison (the six questions in `resume_ab/categories.py`) against the previous version, or against one calibration anchor. Role tracks do not repeat that category pass.

Publishing starts two pools. `overall` is shared by every major and the judge prompt names no major. The major pool id is `field:{discipline}` (`field_pool`), for software, aerospace, biomedical, mechanical, electrical, civil, chemical, and computer. Interns and new grads share both. Another discipline can still be started with `POST /versions/{id}/fields/{field}`; `overall` uses that same route.

The A/B lab is a different path. `POST /compare` runs on the request thread and returns only after both Jev calls finish. It writes the `comparisons` table, keyed by the discipline id or by `jd:{hash}` when a job description is pasted. Placement writes `matches` and caches under `overall` and `field:{discipline}`. A lab result is not reused when that discipline is later rated, and a lab run does not spend the matchup budget.

Ten software intern résumés and ten software new-grad résumés in `resume_ab/anchors.py` are seeded at Elo 1000 on the `intern` and `newgrad` rows. Those rows are the calibration home, not a user ladder. `ensure_pool_anchors` copies every one of them into a field pool the first time that pool is used. They are opponents only. `present.py` keeps them off the public neighbor cards. A non-software field is still scored against those software documents until that field has its own ordered set.

### The first production shape

One machine, one disk. The API, Next.js, and the address gate are the processes.

- Terminate HTTPS in front of the address gate (`scripts/start.sh` on `127.0.0.1:3000`) with `deploy/Caddyfile` or `deploy/nginx.conf`, and no CDN in front of that proxy. The gate keeps the last `X-Forwarded-For` entry when the proxy connects from loopback, and replaces the header with the socket address otherwise. Next.js listens on `127.0.0.1` at `LADDER_NEXT_PORT` (default 3001); leave that port unpublished. With `LADDER_SECURE_COOKIES=1` the API warns once if a sign-in arrives from loopback, which means the proxy is not sending the visitor address. Point `LADDER_API_ORIGIN` at `http://127.0.0.1:8000`.
- Install with `uv sync --frozen --no-dev` so the box runs the versions in `uv.lock`, then run the API as `.venv/bin/python -m resume_ab.api` (`scripts/start.sh` does) on `127.0.0.1` only. Leave it as one process. Set `LADDER_SECURE_COOKIES=1` and `TYPESAFE_API_KEY` in that process's environment.
- Put `LADDER_DATA` on a persistent disk (`ladder.db`, `blobs/`, `logs/`, and `archive/` when parsed copies are kept). Back up `ladder.db`. The judge reads `redacted_text` in SQLite, and each account keeps the text of its newest 20 versions. The uploaded file (at most 20 MB) only exists in `blobs/incoming/` while it is being read, mode `0600`. Opening a database from before this change deletes the originals older versions kept in `blobs/`.
- Leave the résumé text log off (the default) and delete any `data/logs/resume-text.log*` left from testing before launch; the API warns at startup while they exist. With `LADDER_TEXT_LOG=1`, `resume_ab/textlog.py` appends the extracted text, before redaction, and the redacted text on every upload. The file rotates at 8 MiB and keeps three older files, all mode 600. It is a copy of someone's résumé with their contact details, so turn it on only to debug extraction, and never ship that directory to a log service. Deleting a version or an account rewrites those files without its records. Records written before they carried `user=` and `id=` fields can only be removed by deleting the files.
- Leave parsed-copy saving off (the default). With `LADDER_KEEP_PARSED=1`, `resume_ab/archive.py` writes the parser's plain text, before redaction, to `archive/<user id>/<resume id>.txt` (mode 600) after a résumé is stored. The original upload is still deleted. New copies stop once they would pass `LADDER_KEEP_PARSED_BYTES` (default 64 MiB); the upload and its rating still succeed, and copies already there stay. Deleting a version or an account removes its files and frees the space, including when the switch is off. With the switch off, the API warns at startup if those files remain; delete them with `rm -r data/archive`. The directory stays on this machine. It is not a log to ship.
- `spawn` in `create_app` skips a duplicate `(resume_id, pool_id)` and runs at most `LADDER_MAX_PLACEMENTS` placement threads (default 2, never more than 32). Further uploads stay `placing` and start in order when a slot frees. Raise the number on the box if the queue, not judge errors, is what people wait on. Restarting still picks up memberships left in `placing` or `provisional`, including ones that were only waiting in memory.

Restarting the API is safe for in-progress ratings: `resume_jobs=True` calls `incomplete_jobs` and respawns memberships still in `placing` or `provisional`. Sessions survive because they are rows, not memory. Daemon threads do not survive the process, which is why that restart scan exists.

### What breaks first

**Judge latency and cost break first.** The matchup budget caps work per résumé per pool. `LADDER_MAX_PLACEMENTS` caps how many of those placements call Jev at once. Each published résumé starts two placements. Each occupies its thread for up to 16 Jev calls (8 matchups × 2 orders), often fewer because of the early stop, and the major pool adds 2 more calls for category scores. Rating all three current roles adds up to 16 calls each, with no category pass. A lab comparison adds 2 calls and holds the single API process's request until Jev returns. The lab path is not part of the placement cap. Each account may run 60 lab comparisons, start 30 discipline ratings and upload 30 files an hour (`resume_ab/limits.py`). Those counters live in memory and reset on restart. Across all accounts, `LADDER_DAILY_COMPARISONS` (default 2500 comparisons, 5000 Jev requests, per rolling 24 hours; `resume_ab/budget.py`) refuses further judge calls; it is seeded from the `comparisons` table, so a restart does not reset it. The visible failure is `standing.status = "error"` ("The judge could not score this résumé.") and `502` on `/compare`, or, past the daily ceiling, "Ladder has reached its scoring limit for today" and `503`. The bill moves with how high those caps are set. Set a spending limit or alert on the Jev account as well; the in-app ceiling cannot see what Jev actually charges.

**The process-wide store lock is the next bottleneck, and it shows up as a slow site while ratings are running.** `Store` uses one SQLite connection and one `RLock`. Writes cannot corrupt each other. `refit` runs after every match. It copies the pool's Elo and matches under that lock, runs Bradley–Terry (`resume_ab/rating.py`) outside it under a per-pool lock, starting from the stored Elo, and takes the lock again to write the result. A 1,000-résumé pool refits in about half a second. Password hashing (scrypt with N=2^14, r=8, p=5, about 140 ms; older p=1 hashes are rewritten at the next login) runs outside the lock. The polls from every waiting browser still take the lock for each read. SQLite itself is not the first thing to fall over. This lock is.

**One disk is the durability limit.** Accounts, session hashes, redacted text, and Elo are all in `LADDER_DATA/ladder.db`. Losing the disk loses the product. Filling the disk is unlikely before the judge fan-out. The résumé text log is capped by rotation, and it stays off any shared log drain. The parsed archive, off unless `LADDER_KEEP_PARSED=1`, stops at `LADDER_KEEP_PARSED_BYTES` (default 64 MiB) and stays on this disk.

**Session hosting breaks when a second API process appears.** The cookie is valid only for the database that stored its hash. Two Next.js processes are fine: they are stateless and proxy to one origin. Two API processes are not, with the code as it stands.

### What to change only after real traffic

Leave SQLite in place through the first production box. Leave sessions in the `sessions` table. A hosted Postgres or a shared session store pays for itself when you intentionally run a second API process, because that is when one file stops being a store.

Measure three things on the first box: placement age (upload time to `rated`), Jev errors, and how long `/versions` takes while placements are in flight. Those are recorded. `placement.finished` stores pool, status, match count, and age. `judge.error` stores a kind (`placement`, `category`, `compare`, or `budget`). The access log times every request except `/health`, and a `GET /versions` over 500ms is logged as `slow` and sampled into `request.slow` at most once a minute. `python -m resume_ab.analytics` summarizes the table; `GET /analytics` on the API adds the timings for the current process. If Jev errors or placement age dominate, the concurrency cap and the existing budget of 8 are the levers. Raising `MATCH_BUDGET` spends more judge calls to move the same Elo. If `/versions` gets slow in step with `refit`, refit once per placement instead of once per match, or open a second read-only SQLite connection for the polls. That is still SQLite. If a lab comparison and a later role rating are clearly double-charging the same pair, teach placement to read the `comparisons` row. Do that after the multi-track lab exists, because today the two caches use different keys on purpose: a pasted job description must not become a ladder match.

## 2. How it should feel after sign-in

An account stores email, a scrypt password hash, the name printed on the résumé, level (`intern` or `newgrad`), industry (the ten ids in `resume_ab/cohort.py`), and an optional company. `user_payload` returns all of those except the password. The name is used for redaction (`redact(..., name=user.name_on_resume)`). It is not shown as a greeting.

Uploading copies level, industry, and company onto the résumé row (`add_resume`). `PATCH /me` updates the user row only. A profile edit applies to the next upload, not to a version already placed. `version_payload` returns the level and not the industry or company, so the rating page cannot name the snapshot that was actually stored. Neighbors already use that snapshot: same level, same industry, widened to the whole level when fewer than three other real résumés share the industry (`INDUSTRY_COHORT = 3` in `neighbors_for`).

The signed-in page is still the marketing page. `Hero` never reads `user`. The empty score card says "Create an account and upload a resume." even when the account exists. "View sample history" stays up, and sample history replaces the real list (`history = demo ? SAMPLE_HISTORY : liveHistory` in `LadderProvider`). The rating header is "Your ELO, over time." The lab header talks about "your current resume" with no level on it. The account card is the only place that says the industry matters.

Keep the section order. Change four surfaces.

**Home.** In `web/components/sections/Hero.tsx`, when `user` is set and sample history is off, replace the paragraph under the headline with the ladder they joined: level label, industry label, and company when they typed one (`levelLabel` / `industryLabel` in `web/lib/cohort.ts`). Example: "Intern · Software · Northwind. Your score is against other interns." If they already have a version, the primary button scrolls to `#rating` and the upload button stays secondary. Hide "View sample history" once a real version exists, so the demo cannot cover their ladder. When they are signed in and have no version yet, the score card should say to upload onto that intern or new-grad ladder, not to create an account they already have.

**Rating.** In `web/components/sections/Rating.tsx`, the header names this version's pool: "Intern · Software" using the résumé's own level and industry, once `version_payload` includes industry. The chart and the overall number stay the level-wide Elo. That number is not an industry Elo, and the header should not imply that it is. In `web/components/sections/Standing.tsx`, the lead sentence names the industry, and the existing `widened` flag stays the explanation when the row had to open up. Add one line for the company they will show on other people's cards ("Your card shows Northwind" or "Your card has no company"). That uses the company stored on the résumé, not a company they typed after the upload.

**Lab.** In `web/components/sections/Lab.tsx`, the header states the level ("two intern résumés") and that a run judges this pair without moving the ladder. Elo changes when they keep a draft, which publishes it and starts the overall pool. The "Judge for" control already shares `role` with the chart through `LadderProvider`. Leave that one control. When section 3 filters tracks, this control and the role rungs should read the same list.

**Remember, and stop there.** Remember the account, the résumé snapshot (level, industry, company), the version list, and the selected role. Do not add a dashboard, a feed, or a second home route. Do not re-place old résumés when the profile changes.

## 3. More comparison-based features

The role pools in the proposal below (`intern`, `newgrad`, `ai`, `cloud`, `fullstack`, and the extra tracks) are not the current ladders. The site now has one pool per discipline, shared by interns and new grads. What is still open is calibration text for the fields that are not software.

### What is already a ladder

There are two different ideas in the code, and only one of them is Elo.

- **Overall Elo** is one Bradley–Terry fit per level. Pool ids are `intern` and `newgrad`. Every industry shares that fit. `refit` never sees `industry`.
- **Industry** is the neighbor filter and the signup list (`INDUSTRIES` in `resume_ab/cohort.py`, mirrored in `web/lib/cohort.ts`). It does not create a pool.
- **Role Elo** is a separate fit. Pool id `intern:ai` shares no match rows with `intern` or with `intern:cloud`. The description sent to Jev is `ROLE_DESCRIPTIONS` in `resume_ab/categories.py`. The screen list is `ROLES` in `web/lib/roles.ts`. Rating is opt-in, one role at a time, same budget of 8, same `place_resume`.
- **The six categories** (impact, depth, leadership, fit, trajectory, clarity) are a single comparison stored in `category_scores`. The lab already draws them as six win/loss rows (`Duels` in `web/components/Results.tsx`). They are not sub-industry ladders.

The current three roles are all software: AI & ML, Cloud Ops, Full-stack. They are the computer-science tracks. Keep their ids (`ai`, `cloud`, `fullstack`) so existing `memberships` rows stay valid.

### Three groups, eight tracks

The groups are degree families. The industry field is the kind of company. Those are different facts: a CS major can type Aerospace as the industry and still need the CS tracks. Add one account field, `focus`, with three values:

| Focus | Who it is for | Tracks to show |
| --- | --- | --- |
| `cs` | Computer science majors | `ai`, `cloud`, `fullstack` (already shipped) |
| `mee` | Mechanical, electrical, and aerospace engineers | `embedded`, `mechanical`, `flight` |
| `bme` | Biomedical engineers | `devices`, `biodata` |

Suggest the focus from the industry at signup, and let them change it: `software` → `cs`; `aerospace`, `manufacturing`, `automation` → `mee`; `biotech`, `healthcare` → `bme`. Leave `defense`, `robotics`, `consulting`, and `finance` unset until they pick. Those industries hire across the three groups, and a wrong default would hide the tracks they actually want. People with no focus see Overall only.

New track ids and the sentence Jev should see:

- `embedded` — Embedded and electronics engineer, internship or new grad. Firmware, circuits, boards, and test equipment.
- `mechanical` — Mechanical engineer, internship or new grad. Mechanisms, CAD, manufacturing, and hardware test.
- `flight` — Aerospace engineer, internship or new grad. Structures, flight systems, guidance, and vehicles. The id is `flight` so it does not collide with the industry id `aerospace`.
- `devices` — Biomedical devices engineer, internship or new grad. Instrumentation, implants, and imaging hardware.
- `biodata` — Biomedical data engineer, internship or new grad. Lab or clinical data, analysis pipelines, and bioinformatics.

That is the whole set. A one-off posting still uses the job-description box in `web/components/sections/Roles.tsx` (`AddRole`), which calls `/compare` with a pasted description and does not open a pool. New industries do not each get an Elo.

Wire-up is the lists that already exist, not a new scheduler. Add the ids to `ROLE_IDS`, the blurbs to `ROLE_DESCRIPTIONS`, and the labels to `ROLES`. `place_resume` already looks up the description from the pool id. `rate_role` already rejects unknown ids. Extend `RoleRatings` in `web/lib/types.ts` and the `ratings` object in `version_payload`. `web/lib/sampleHistory.ts` stays a software intern: the new keys are `null`, and `ai` stays the rated sample. `Roles` and the lab segmented control render Overall plus the tracks for `user.focus`, not all eight.

### Overall score and per-track score

Publishing still starts only the overall pool (`_start_overall`). That Elo stays the headline: how this résumé does against the intern pool or the new-grad pool, with no role description. Category scores stay attached to that pass.

A track score is the membership on `{level}:{track}`. The person spends it by pressing the existing "Rate your latest resume" button, which runs another budget of 8 against that pool's opponents, including the calibration résumés copied in at 1000. The fits are independent, so the same document can be 1210 overall, 1280 on `embedded`, and 1010 on `flight`. Do not auto-rate every track on upload. For the CS focus that would triple the judge calls (up to 48 extra Jev requests) on top of the overall placement.

`Roles.tsx` currently says a track "beats the average résumé" using distance from 1000. That sentence is the center of the fit, which includes the calibration documents. For the new tracks, say "against the calibration set" until those documents are rewritten. The percentile in Standing is computed only on the overall level pool (`rounded_percentile` in `version_payload`). Leave it there. A track with one real résumé and ten CS anchors is not a percentile of aerospace or biomedical résumés.

### Win one track and lose another

The lab already judges one role per run. `Verdict` in `web/components/Results.tsx` says "B is stronger for AI & ML" from a single `pB`. A result within five percentage points of 50% is a tie (`TIE_BAND = 0.05` in `web/lib/elo.ts`). `/compare` accepts `overall` and each id in `ROLE_IDS`, and caches each pool key separately. A new track works once its id is in that tuple.

Add one action on the lab result: run the same pair once per track in the person's focus (two or three calls to the existing `/compare`). Draw a strip of verdicts, reusing `verdictFor`. A CS major might see "Full-stack: B wins · AI & ML: A wins · Cloud Ops: too close." An aerospace-focused major might see "Flight systems: B wins · Embedded: A wins." The six quality rows stay under the track they just opened; they are not a substitute for the strip.

Show an Elo delta on a strip row only when that track is `provisional` or `rated`. `comparison_payload` falls back to the overall Elo when `ratings[role]` is null, so an unrated track would display the overall gap and can contradict the pairwise winner. The pairwise percent is the result that matters until they rate the track. Say in the strip that these calls do not move either ladder. Publishing the challenger still starts overall placement only. Track Elo moves when they rate that track.

### Calibration résumés

`ensure_pool_anchors` will put the current ten intern and ten new-grad documents into every new pool. Those documents are computer-science résumés (coursework, product internships, infrastructure). That is good enough to keep a new pool from being empty, and it is a poor ruler for mechanical, flight, or biomedical devices work, because the opponent text is still a CS résumé even when the question names another job. Ship the tracks with that known bias, and rewrite the anchor text per focus before treating a `flight` or `devices` number as something to show a stranger. The comment at the top of `resume_ab/anchors.py` already says the scale is those documents.

## Order of work

1. **One box.** Next.js in front, the API on localhost, `LADDER_DATA` on a persistent disk, text log kept local, one API process. `scripts/start.sh` is that pair. The placement cap and the text-log rotation are already in the process. No new database.
2. **Signed-in copy.** Hero, rating header, standing, and lab, using the account and the résumé snapshot. Add industry and company to `version_payload` so the words match the row that was placed.
3. **Focus.** One field, defaulted from industry, editable. CS-focused people see the three roles that already exist. Everyone else still has Overall.
4. **Five new tracks.** `embedded`, `mechanical`, `flight`, `devices`, `biodata`, through the existing role lists and the existing rate button. Still opt-in. Still a budget of 8 per track.
5. **Lab strip.** One `/compare` per track in the focus, with Elo deltas only after that track has been rated.
6. **Anchors per focus.** Replace the calibration text before quoting a non-CS track as a standing among peers.

Steps 1–3 are useful if step 4 slips. Step 4 without step 6 is still a real head-to-head; it is a weak cohort percentile, which is why the percentile stays on the overall pool.
