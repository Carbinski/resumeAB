# Ladder (web)

Frontend for the resume ELO tool in the parent repo. One editorial page covering:

1. Upload a resume (drag anywhere, or browse) and see its overall ELO.
2. ELO over time, scrubbable, with a per-quality breakdown.
3. Score lens: Overall, plus the major on the account (software, aerospace, biomedical, mechanical, electrical, civil, chemical, or computer).
4. A/B lab: compare two versions on a balance scale, with a verdict, six quality duels and a left/right position check.
5. People: friends chart with job prestige or college ranking on the y-axis.

Ratings come from the Python service in the parent package (`python -m resume_ab.api` on port 8000). The browser calls `/api/ladder`, which proxies that service and forwards the session cookie.

## Run it

```bash
cd web
npm install
npm run dev      # http://localhost:3000
npm run lint
npm run build
```

Start the API first, with `TYPESAFE_API_KEY` set. Without it the page still loads, and uploads fail when a matchup is actually judged.

## Where data comes from

All data flows through [`lib/api.ts`](lib/api.ts). Shapes live in [`lib/types.ts`](lib/types.ts). `OrderResult` matches `resume_ab/compare.py`, and the Elo constants in [`lib/elo.ts`](lib/elo.ts) match `resume_ab/rating.py`.

| Function | What it does |
| --- | --- |
| `getHistory()` | The signed-in user's published versions |
| `uploadResume(file, opts)` | Stores the file, redacts contact details, and rates it against the pool |
| `compareVersions(a, b, role)` | Two-order comparison, including the six quality questions |

### Categories

The six quality categories (Impact, Technical depth, Leadership, Role fit, Trajectory, Signal clarity) live in [`lib/categories.ts`](lib/categories.ts). Personal comparisons ask each one in the same Jev request as the headline choice. Pool matchups stay headline-only.

## Security headers

[`proxy.ts`](proxy.ts) sets a per-request nonce Content Security Policy on every page: scripts must carry the nonce, and fetches, images and fonts stay on this origin. A third-party script, font or analytics endpoint needs its origin added there first. Page views and section views are first-party: [`components/SiteAnalytics.tsx`](components/SiteAnalytics.tsx) posts them to `/api/ladder/events`, which stays inside `connect-src 'self'`. Browsers that send Do Not Track or Global Privacy Control skip that beacon. [`next.config.ts`](next.config.ts) sends the static headers (HSTS in production, `nosniff`, `X-Frame-Options: DENY`, referrer and permissions policies) and turns off the image optimizer, which the page does not use.

[`proxy.ts`](proxy.ts) and the ladder route log one `[site]` line per request. The path has no query string, and résumé ids in the API path are written as `:id`. Next.js's own development request log is off (`logging.incomingRequests` in [`next.config.ts`](next.config.ts)) because it includes the query string.

The `/api/ladder` route refuses cross-site writes, caps uploads just over the 20 MB file limit (`MAX_UPLOAD_MB` in [`lib/brand.ts`](lib/brand.ts), which must match `resume_ab/api.py`), and passes the client address to the API from the last `X-Forwarded-For` entry. `scripts/address-gate.mjs` is what makes that entry the visitor for a direct connection. See the root README for what the HTTPS proxy in front must send.

## Design notes

- Palette sampled from the Decimals reference; tokens are in [`app/globals.css`](app/globals.css). `clay` is the only derived color.
- Type: Instrument Serif for display and ELO numerals, Geist for UI, Geist Mono for small figures.
- No component library. Charts are hand-built SVG (`d3-scale` and `d3-shape` for math only) and motion uses `motion`.
- Rename the product by editing `BRAND` in [`lib/brand.ts`](lib/brand.ts).
- Respects `prefers-reduced-motion`: smooth scrolling is disabled and animations are reduced.
