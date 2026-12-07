# Verification report

Independent verifier pass, round 1, 2026-12-07. The verifier did not build the project and
did not import any pipeline code. All verifier code is in `verify/`:

| file | what it does |
|---|---|
| `verify/recompute.py` | Parses `data/raw/exodus/*.html` with its own regexes and recomputes 151 claims (`make verify`) |
| `verify/claims_audit.py` | Checks claim tokens and claim provenance, looks for hand-typed digits, scans for banned words |
| `verify/selection.py` | Re-derives `data/app_list.csv` from `data/raw/play/` using the rules as written in PLAN.md |
| `verify/frontend.mjs` | Playwright run: 4 viewports, overflow, text size, tap targets, console, reduced motion, JS weight, "Check yours" for all 64 apps |
| `verify/rescrape.py`, `verify/versions.py`, `verify/linkcheck.py` | Live Exodus re-check, 31 s between requests, written to a temp folder |
| `verify/owner_sources.py` | Fetches every `tracker_owner.csv` source URL and checks it against the cached Exodus catalogue |

Outputs from the run are in `verify/out/` and screenshots are in `verify/screens/`. Both
folders are gitignored.

## Summary

| item | result |
|---|---|
| A. Data audit | **PASS** |
| B. Claims audit | **FAIL** |
| C. Labels audit | **N/A (PASS)**: the project has no labelling task |
| D. Simplicity review | **FAIL** (minor) |
| E. Frontend review | **FAIL** |
| F. Repo + README | **FAIL** |
| G. Ethics + privacy | **FAIL** (repo raw files only; the site itself is clean) |
| X1. Live re-scrape of 5 apps | **PASS** |
| X2. tracker_owner.csv against its sources | **FAIL** |
| X3. App selection follows the rules | **PASS** |
| X4. Banned words | **PASS** |

---

## A. Data audit: PASS

Command: `uv run python -m verify.recompute` (exit 0; full output in `verify/out/recompute.txt`).

- I wrote a separate regex parser for the 52 cached report pages. For every page, the parsed
  tracker and permission counts equal the counts printed in the page's own header badges.
- **151 of 151 comparable claims match exactly.** That covers counts, medians, maxima, owner
  ranks and counts, all 45 permission-by-category counts, twins, top pair and report dates.
  There are no mismatches. The five most important published numbers:

  | claim | published | recomputed |
  |---|---|---|
  | `distinct_trackers` (hook) | 62 across 52 apps | 62 across 52 |
  | `median_trackers_loan` / `_bank` (Ch1 headline) | 9 / 5 | 9 / 5 |
  | `owner1_apps` Google (Ch2 headline) | 47 of 52 | 47 of 52 |
  | `owner3_apps_loan` / `_bank` Meta | 9/12 vs 1/12 | 9/12 vs 1/12 |
  | `median_sensgroups_bank` / `_loan` (Ch3 headline), contacts 12/12 vs 4/12, call log 0/12 | 8 / 5, 12, 4, 0 | 8 / 5, 12, 4, 0 |

- **Bootstrap CIs.** I used my own implementation (numpy, seed 7, 1,000 resamples). Every
  bound is within 0.5 of the published value. Every conclusion drawn in the copy is the same
  under both runs:
  - loan − bank trackers: published [1, 8], mine [1, 8]. Excludes 0.
  - loan − payments: [−1.5, 7] vs [−1.5, 6.5]. Crosses 0, so "similar" is correct.
  - loan − bank sensitive groups: [−4, −1] vs [−4, −1.5]. Excludes 0.
- Row counts in `data/SOURCES.md` reproduce: 1,882 permission rows become 1,880 after
  de-duplication.
- Observations, not failures:
  - `ci_high_sensgroups_baseline` = 4.012499999999989 is an interpolation artefact. It is not
    shown on the site, but it should be rounded.
  - The sensitive-group map leaves out some "dangerous" permissions:
    `READ_MEDIA_VISUAL_USER_SELECTED` (2 apps), `ACCESS_MEDIA_LOCATION` (4) and
    `ANSWER_PHONE_CALLS` (1). The brief's 9 groups arguably cover them. A short note in the
    methodology would help.

## B. Claims audit: FAIL

Command: `uv run python -m verify.claims_audit` (output in `verify/out/claims_audit.txt`).

What passes:
- All 63 claim ids used in `web/src/lib/copy/story.json` exist. The only digits outside
  tokens are the chapter kickers "01".."05", "CC BY 2.5" and "para 12(i)", which is fine.
- No Svelte markup has hand-typed statistics.
- Each chapter headline is supported by its chart:
  - Ch1: the beeswarm shows medians and CIs.
  - Ch2: the bar is 47/52.
  - Ch3: the heat grid has bank rows nearly full and loan rows sparse.
  - Ch4: the network labels the HideU + Public twin.
- The RBI quotes match `data/raw/rbi/directions_2025.html` verbatim, and so do the reference
  number and date.

Failures:
1. **The "Open the full report" link on every app card points to a different app's report.**
   - `pipeline/clean/parse_reports.py:57` takes `report_id` from the icon URL
     (`/reports/<id>/icon/`). On Exodus the icon id is not the report id.
   - `web/src/lib/data.ts:105-108` then links `/en/reports/<icon id>/`.
   - Live check (`verify/out/linkcheck.txt`):
     - Kotak811's link (`/en/reports/801353/`) opens the report for `com.sakusaku3939.datranslator`.
     - KreditBee's link (`/en/reports/182513/`) opens the report for `com.wasdindia.esports`.
   - On all 5 versions pages I fetched (`verify/out/versions.txt`), the site's id is the
     icon id of the right entry, and the real report id is different (for example icon 801353
     vs report 801371).
   - So the per-app source link, which is how claims about named apps are cited, is wrong for
     all 52 apps with a report.
   - The raw `/latest/` pages do not contain the real report id. Fix: either link
     `https://reports.exodus-privacy.eu.org/en/reports/<package_id>/latest/` (what was
     fetched) or `/en/reports/search/<package_id>/` alongside the version/date, or resolve
     true ids from the search pages.
   - Also rename or remove the misleading `report_id` column in `reports.parquet` and
     `apps.json`.
2. **11 claims have no traceable producer.** These are `n_finance_terms`, `n_baseline_terms`,
   `min_installs`, `loan_target`, `loan_small_draw`, `n_boot`, `ci_level`, `twin_jaccard`,
   `twin_min_trackers`, `small_n` and `n_sensitive_groups`. Each has
   `source_file: "pipeline/"` and `computed_by: "module constants in pipeline/"`. Point each
   one at the actual file and constant (for example
   `pipeline/ingest/app_list.py::MIN_INSTALLS`). Also, `ci_level` is a literal 0.95 typed into
   `pipeline/analysis/claims.py:104`, not read from the metrics module.
3. **Claims about named companies on the site have no source link.** Ch2 describes AppsFlyer
   ("a marketing-attribution company…"), Meta's SDK and CleverTap ("a mobile-marketing
   platform"). The only citation is the plain text `data/curated/tracker_owner.csv`, which a
   reader of the deployed site can't open. Link each company (or the chart's source line) to
   its `source_url` or Exodus tracker page.
4. Minor: some numbers on the page come from `summary.json`, not from claims.json ids. These
   are the hook chips "in 9 of 52 apps" (IAB Tech Lab) and "in 8 of 52 apps" (MoEngage), and
   the Owners chart's n labels for owners ranked 7–10. They agree with my recomputation
   (IAB 9, MoEngage 8), but the brief asks for every shown number to be a claim. Either add
   them to claims.json or state in the README that chart labels come from the chart data
   files.

## C. Labels audit: N/A (PASS)

No text is labelled. `data/labels/` is empty and PLAN.md ("Simplicity choices") says so. The
one hand-curated table, tracker→company, is checked under X2.

## D. Simplicity review: FAIL (minor)

- Files over 300 lines:
  - `web/src/lib/components/Network.svelte` (347)
  - `web/src/routes/+page.svelte` (327; about 140 of those lines are `<style>`)

  Splitting the 3D path out of Network.svelte and moving the page styles to a CSS file would
  fix both.
- The palette is defined twice. It lives in CSS variables in `global.css` but is re-typed as
  hex literals in `Network.svelte:10-16,106,188,196` and `Hook.svelte:66-72,158-176`. Read
  the CSS variables (`getComputedStyle`) in canvas code instead.
- Clean:
  - Every Python dependency (requests, bs4, polars, pandera, networkx, numpy,
    google-play-scraper) and every JS dependency (3d-force-graph, d3-scale, d3-selection,
    d3-zoom, gsap, scrollama) is imported somewhere.
  - No Python function is defined without being used.
  - `uv run ruff check .` and `ruff format --check .` are clean.
- Cosmetic: there is an indentation slip at `Network.svelte:18` (`\t\tlet canvas`).

## E. Frontend review: FAIL

Command: `node verify/frontend.mjs` against the freshly rebuilt `web/build` on
http://localhost:4175 (`verify/out/frontend.json`; screenshots in `verify/screens/`).

What passes:
- Horizontal overflow is 0 px at 360×800, 390×844, 768×1024 and 1440×900, with no element
  past the right edge.
- There are no console errors or warnings, page errors or failed requests at any viewport.
- Body text is 17 px on mobile and 19 px on desktop.
- Reduced motion works:
  - The static "already X-rayed" hook renders.
  - The GSAP chunk is never requested.
  - No running animations, and no text left at opacity 0.
  - Screenshot: `verify/screens/reduced-top.png`.
- Lighthouse 12.8.2, mobile, 3 runs:

  | metric | result |
  |---|---|
  | Performance | 94 / 95 / 93 |
  | Accessibility | 100 |
  | Best Practices | 100 |
  | SEO | 100 |
  | CLS | 0.021 |
  | TBT | ≤ 20 ms |

  (`verify/out/lighthouse_summary.json`)
- Initial JS is 112 KB gzipped, including GSAP after first paint. Every data file is
  ≤ 6 KB gzipped.
- The 2D network canvas appears 123 ms after Ch4 scrolls into view on a 360 px viewport.
- The 3D view opens without errors and ran at 60 fps (rAF over 3 s, headless Chromium on
  this Mac; indicative only).
- "Check yours" works for **64 of 64** apps on a 360 px touch viewport:
  - typing each name and tapping the result opens the right card;
  - the tracker count matches `apps.json`;
  - the 12 apps without a report say "no report".

Failures:
1. **Text in the hook is unreadable on mobile.** These are SVG text scaled by the viewBox.
   At 360 px the rendered sizes are:
   - `.chip-sub` ("in 47 of 52 apps"): **5.9 px**
   - chip company names: 7.8 px
   - "SCAN · STATIC ANALYSIS": 6.9 px

   See `Hook.svelte:164-174` and `verify/screens/360-hook-1200.png`. They need to be about
   12 px or more after scaling. Use HTML labels or bigger SVG font sizes.
2. **Tap targets are under 44 px.** All 52 beeswarm dots have a 22×22 px hit area
   (`Beeswarm.svelte:109`, `r={11}`). Use nearest-dot hit-testing (Voronoi or a pointer
   handler on the SVG) so that any tap picks the closest dot. Inline text links are exempt.
3. **The LCP budget is missed:** 2.6–2.9 s against the < 2.5 s target. The LCP element is the
   hook `h1`. `index.html` is 278 KB raw (28 KB gzipped) because SvelteKit inlines four data
   files into the HTML (`data-sveltekit-fetched`):
   - claims.json, 71 KB
   - apps.json, 35 KB
   - summary.json
   - trackers.json

   Load `apps.json` and `trackers.json` when Ch5 approaches, and ship only the claims the copy
   uses.
4. Label collisions:
   - The Owners chart's x-axis title overlaps the source line at 1440 px
     (`verify/screens/1440x900-ch2.png`, `Owners.svelte:52`).
   - In the beeswarm, the "Payments / UPI" row label runs into that row's median tick at
     1440 px (`verify/screens/1440x900-ch1.png`).
   - On mobile, the Ch1 step card covers the bottom ("Non-finance") row of the beeswarm
     (`verify/screens/360x800-ch1.png`). The brief asks for graphic on top and text card
     below.
5. The wrong "Open the full report" links (see B1) break the Ch5 promise of "a link to the
   full Exodus report".

## F. Repo + README: FAIL

What passes:
- A fresh `git clone` of the repo into a temp folder, then `uv sync` and `make all`, took
  **10 s**. All tests pass (16), and `git status` was clean afterwards, so the outputs are
  byte-identical to the committed ones.
- `cd web && npm ci && npm run check && npm run build` took 8 s with 0 errors and 0 warnings.
- `make lint` is clean (verified after formatting my own `verify/` files to the repo's ruff
  rules).
- No secrets are tracked: `.env.example` has an empty `EXODUS_TOKEN=`. The cached Exodus
  pages contain anonymous Django CSRF form tokens, which are harmless.
- No junk is tracked: no `.DS_Store`, `node_modules`, caches, notebooks or `.env`.
- README sections are in the required order. The owner's "why" is in their own words.

Failures:
1. **"CI green" can't be shown.** The repo has no git remote and has never been pushed, so
   `.github/workflows/ci.yml` has never run. Push and link a green run, or record this in
   Limitations.
2. **A stranger can't follow the README exactly.** The clone command is
   `git clone https://github.com/TODO-owner/inside-your-loan-app.git` (README.md:97), the
   live-site URL is unconfirmed, and README.md:85 still reads `VERIFIER_SUMMARY`. Fill these
   in after deploy. The placeholders are expected at this stage, but the item can't pass
   while they remain.
3. `verify/` is untracked (the verifier must not commit). The builder should commit it,
   without `verify/out/` and `verify/screens/`, which are already gitignored.

## G. Ethics + privacy: FAIL (repo raw files)

What passes:
- **The site and the processed data have no personal identifiers.**
  - `web/static/data/*.json` and `data/processed/*` contain app and company names only.
  - Developer fields are companies.
  - No certificate data is carried through.
- Wording is careful:
  - It uses "contains code from" and "declares", never "tracks you".
  - The RBI note says "We don't assess whether any app complies".
  - It never accuses a named company. The twin pair is described as "fits a shared
    ad-mediation toolkit. The data can't say more."

Failures (personal data stored in git):
1. **Names of individual people are committed in `data/raw/exodus/*.html`.** Each Exodus page
   includes the APK signing certificate ("Signed by" with Subject and Issuer). In 5 cached pages
   the certificate Common Name looks like a private individual's full name, apparently an
   employee or developer at the app company. One more page has a lone first name.
   - Check: `grep -o 'Common Name: [^,]*' data/raw/exodus/*.html | sort -u`
   - I am not repeating the names here.
   - Fix: strip the `Signed by` and APK-fingerprint blocks at fetch time before writing to
     `data/raw/exodus/`. Document that in SOURCES.md, or keep raw pages gitignored and commit
     a redacted copy. The parser doesn't use that block.
2. **Full Play search responses are committed in `data/raw/play/search/*.json`.** They hold
   the full `description`/`descriptionHTML`, screenshots and video URLs, and those
   descriptions contain 103 contact e-mail addresses. Nine are personal-mailbox domains
   (gmail), at least one of which looks like an individual's address.
   - This contradicts `data/SOURCES.md` ("Kept fields: package id, title, genre, developer
     (company) name, install bucket, rating").
   - Fix: trim the search cache to `appId`, `title` and rank, as was already done for
     `details/`.

## X1. Re-scrape 5 random apps from Exodus: PASS

`uv run python -m verify.rescrape <tmp>` uses seed 9137, a 31 s gap between requests, a
descriptive User-Agent, and writes only to a temp folder. robots.txt (re-read live) says
`Crawl-delay: 30`.

| app | live version (created) | live trackers | processed | same ids |
|---|---|---|---|---|
| com.kotak811mobilebankingapp… | 5.6.8 (22 Nov 2026) | 6 | 6 | yes |
| com.phonepe.app | 26.10.23.0 (22 Nov 2026) | 9 | 9 | yes |
| com.citrus.citruspay | 11.3.1 (6 Sep 2024) | 5 | 5 | yes |
| com.mobikwik_new | 23.26.0 (28 Dec 2024) | 7 | 7 | yes |
| com.freecharge.android | 20.19.2 (11 Dec 2025) | 9 | 9 | yes |

For all five, the version list (`/reports/search/<pkg>/`) shows that `/latest/` really is
the newest report. So the old loan-app report dates come from Exodus coverage, not from a
fetch error.

## X2. tracker_owner.csv against its sources: FAIL

`uv run python -m verify.owner_sources <tmp>` fetched each URL at 1.5 s spacing. All 62
trackers exist in the cached Exodus catalogue. The AppsFlyer Exodus page confirms "Israel".
**50 of 62** source URLs loaded and mention the stated parent company. These rows don't
support their row as written:

| tracker | row says | problem |
|---|---|---|
| UserExperior | UserExperior, IN, "Based in Mumbai" | `userexperior.com` now redirects to an unrelated site, so the source is dead. Ownership is unverified (check whether it has since been acquired) |
| Appodeal Stack | Appodeal | source URL returns 404 |
| ChartBoost | Chartboost (self-owned) | source returns 404. Chartboost was acquired by Zynga (now part of Take-Two); please re-check the parent |
| Flurry | Yahoo | source returns 404 (the parent is right; replace the URL) |
| Ogury Presage | Ogury | `presage.io` doesn't resolve |
| Pangle | ByteDance | the page doesn't mention ByteDance |
| SuperAwesome | Epic Games | the page doesn't mention Epic Games; re-check current ownership |
| Branch | Branch Metrics | the page doesn't use the name "Branch Metrics" (minor) |
| Appdynamics | Cisco | redirects to Splunk's "AppDynamics joins Splunk" page (Splunk is Cisco's), so the URL should say that |
| Adjust, Adobe Experience Cloud | AppLovin, Adobe | couldn't verify: HTTP 429 and a timeout for an automated client |

Fix: replace dead or unsupportive URLs with pages that state the ownership (the Exodus
tracker page's "Ownership" section, or the parent's acquisition announcement). Re-check
Chartboost, SuperAwesome and UserExperior.

## X3. App selection followed the documented rules: PASS

`uv run python -m verify.selection` (`verify/out/selection.txt`) re-implements PLAN.md's
rules from the cached Play responses without the pipeline.
- It reproduces the **60 rule-selected apps and their categories exactly**, including the
  seeded draw of 5 smaller loan apps.
- The 4 replacements follow "next largest in the same pool that has a report". For example,
  CASHe comes after `com.buddyloan.vls`, which had no report. The 9 further loan candidates
  are all cached as `.missing`.
- The manual exclusions (7 named and 5 phone-maker apps) are all foreign or global services
  or preinstalled apps, and each is logged with a reason.

Notes:
- `com.bbl.mobilebanking` was excluded after its report was fetched. This is disclosed in
  SOURCES.md.
- A UK bank (`com.rbs.mobile.android.natwest`) is still in the bank pool and was not
  excluded. That is inconsistent with rule 4 but did not change the selection.

## X4. Banned words: PASS

I searched the copy, all `.svelte` files and the built page text for spy, steal, illegal,
fraud, scam and dangerous. The only hit is "dangerous", in quotation marks, as Android's
protection-level name (method section). Android's Manifest.permission reference is cited in
Ch3's source line, so it is justified.

---

## Fixes needed (for the builder)

1. **B1/E5:** Fix the Exodus report links. The `report_id` taken from the icon URL points to
   other apps' reports. Link `/en/reports/<package_id>/latest/` or resolve the real ids.
2. **B2:** Give the 11 "module constants" claims a real `source_file` and `computed_by`, and
   read `ci_level` from code.
3. **B3:** Add source links for named companies on the site (Ch2 and the owner chart).
4. **B4 (minor):** Add claims for hook-chip and chart-label numbers, or document the
   exception.
5. **D:** Bring `Network.svelte` and `+page.svelte` under 300 lines, and use the CSS palette
   variables instead of hex duplicates.
6. **E1–E4:**
   - Readable hook chip text on mobile (≥ 12 px rendered).
   - ≥ 44 px effective tap targets on beeswarm dots.
   - LCP < 2.5 s (stop inlining all four data files).
   - Fix the axis-title/source-line overlap, the beeswarm label collision and the mobile step
     card covering the chart.
7. **F:** Push, get CI green, replace the `TODO-owner` clone URL and the `VERIFIER_SUMMARY`
   placeholder, and commit `verify/`.
8. **G:** Strip certificate "Signed by" blocks from committed Exodus HTML, trim the Play search
   cache to the needed fields, and update SOURCES.md.
9. **X2:** Replace or repair the 10 weak `tracker_owner.csv` sources, and re-check the
   Chartboost, SuperAwesome and UserExperior parents.

---

# Round 2 (2026-12-08, HEAD `ecc1ed8`)

This round re-checks only the items that failed in round 1: B, D, E, F, G and X2. As a
regression check I also re-ran `make verify`. It still gives 151 of 151 exact matches and
exits 0 (`verify/out/recompute_r2.txt`), so the raw-file edits did not change any number.

New verifier code this round:
- `verify/round2.mjs`: behavioural beeswarm taps, rendered SVG text sizes, text collisions,
  and the "Check yours" link for each app.

I also cut `verify/recompute.py` to 299 lines so my own code meets the 300-line rule.

| item | round 1 | round 2 |
|---|---|---|
| B. Claims audit | FAIL | **PASS** |
| D. Simplicity review | FAIL | **FAIL** (trivial: one file is 3 lines over) |
| E. Frontend review | FAIL | **FAIL** (LCP budget; one label collision at 360 px) |
| F. Repo + README | FAIL | **PASS (local)**. A CI run on GitHub is pending the first push |
| G. Ethics + privacy | FAIL | **PASS (working tree)**. The history rewrite is pending |
| X2. tracker_owner.csv sources | FAIL | **PASS** |

## B. Claims audit, round 2: PASS

- **B1 (report links) is fixed.**
  - `web/src/lib/data.ts:103-106` now links
    `https://reports.exodus-privacy.eu.org/en/reports/<package_id>/latest/`.
  - The icon-derived `report_id` is gone from `pipeline/` and `apps.json`
    (`grep -rn report_id pipeline web/src` returns nothing).
  - `verify/round2.mjs` opened the card for each of the 64 apps at 360 px. All 52 apps with a
    report link exactly their own `/latest/` URL. That is the page X1 showed holds the newest
    report and the same tracker ids.
  - The 12 apps with no report show the "no report" text and no link.
  - Result: `checkYoursLinks: {tested: 64, bad: []}`.
- **B2 is fixed.** All 11 parameter claims now give the real file and constant, for example
  `constant MIN_INSTALLS in pipeline/ingest/app_list.py`.
  - I checked that each named constant is defined in the named file and that its value equals
    the claim.
  - `ci_level` is now read from `metrics.CI_LEVEL` (`pipeline/analysis/claims.py:111`).
  - The "computed_by missing" lines in `verify/out/claims_audit_r2.txt` are a limit of my
    path parser on the new "constant X in file" format, not a defect.
- **B3 is fixed.** In Ch2, AppsFlyer, Meta and CleverTap now link to `{claim:ownerN_source}`.
  These resolve to the Exodus AppsFlyer page, the Facebook Android SDK docs and
  clevertap.com. The source line says each company name links to its cited page.
- **B4 is fixed.**
  - The hook chips are now built from `{claim:ownerN_name}` and `{claim:ownerN_apps}` for
    ranks 1 to 8 (`+page.svelte:37-40`).
  - Claims now cover the top 10 owners, and the README (lines 81-83) says charts draw from
    `summary.json` and `apps.json`, which the same script writes.
- Still fine:
  - All 66 claim ids used in the copy exist.
  - No digits sit outside claim tokens apart from kicker numbering, "CC BY 2.5" and
    "para 12(i)".
  - `claims.min.json` (337 entries) matches `claims.json` value for value.
  - `ci_high_sensgroups_baseline` is now 4.0.

## D. Simplicity review, round 2: FAIL (trivial)

What is fixed:
- `Network.svelte` is down from 347 to 277 lines and `+page.svelte` from 327 to 274. The 3D
  code moved to `net3d.ts`, and the legend and closing sections are now components.
- The palette now lives only in `global.css`. Canvas and WebGL code reads it at runtime
  through `web/src/lib/palette.ts`. The only remaining hex literal in `web/src` is the
  required `<meta name="theme-color">` at `+page.svelte:80`.

What is still wrong:
1. `pipeline/analysis/claims.py` grew from 279 to **303 lines**. Trim 3 lines, or move the
   parameter-claim table into its own small module.
2. Minor: in `exodusUrl` (`data.ts`), the `/reports/search/<id>/` branch for apps with no
   report is never reached. `CheckYours.svelte` renders the link only when `has_report` is
   true. Either delete that branch, or show a "request a report" link for those 12 apps.

## E. Frontend review, round 2: FAIL

Commands:
- `node verify/frontend.mjs` (`verify/out/frontend.json`)
- `node verify/round2.mjs` (`verify/out/round2.json`)
- Lighthouse 12 mobile, run 3 times (`verify/out/lighthouse_r2.json`)

All runs used a fresh `npm run build`.

What is fixed or still passing:
- **E1 (unreadable hook text) is fixed.** No SVG text renders below 12 px at 360, 390, 768
  or 1440 (`tiny: {}` at every width). The hook chips read clearly at 360 px
  (`verify/screens/360-hook-1200.png`).
- **E2 (tap targets) is fixed, checked by behaviour.**
  - I tapped at 15–20 px offsets from every dot's centre and compared the selection with the
    dot nearest the tap point:
    - At 360 px (touch, 3 offsets per dot): 151 of 152 taps matched.
    - At 1440 px (mouse, 6 offsets): 290 of 308 matched.
  - Every mismatch is a tie (two dots exactly equidistant, for example 14.4 px apart) or a
    tap at exactly the 18 px boundary of the scaled 24-unit radius. No dot is unreachable.
  - The effective target is a circle of about 48 px across, wherever the dots aren't packed
    closer than that.
- **E4 is mostly fixed.**
  - The Owners axis title no longer overlaps the source line.
  - The beeswarm row labels clear the median ticks (`verify/screens/1440x900-ch1.png`).
  - On mobile the Ch1 step card no longer covers the chart (`verify/screens/360x800-ch1.png`).
- Unchanged and passing:
  - 0 px horizontal overflow at all 4 widths.
  - No console errors.
  - Reduced motion works and loads no GSAP.
  - "Check yours" works for 64 of 64 apps.
  - The 2D network appears in 125 ms.
  - Initial JS is 121.6 KB gzipped (budget 150).
  - `index.html` is 113 KB raw and 13.6 KB gzipped, down from 278 KB and 28 KB.
  - Lighthouse scores: Performance 91 / 94 / 95, Accessibility 100, Best Practices 100,
    SEO 100, CLS 0.024, TBT ≤ 10 ms.

What is still failing:
1. **The LCP budget is still missed: 2.6 s, 2.8 s and 3.1 s against < 2.5 s.**
   - The LCP element is still the hook `h1`.
   - Lighthouse splits the time as TTFB 0.45 s and **render delay 2.3 s**. FCP is 2.2 s, so
     the whole first paint is late, not just the headline.
   - Render-blocking CSS: 3 stylesheets, about 0.16 s of estimated savings. One of them is
     `Network.DQ7FW5jp.css`, which belongs to the lazy-loaded Ch4 component.
   - Fonts: `newsreader-var.woff2` (54 KB) and `instrument-sans-var.woff2` (30 KB) are both
     preloaded.
   - Suggested fixes:
     - set `kit.inlineStyleThreshold` so the small CSS is inlined;
     - keep the Network CSS out of the first page;
     - consider `font-display: optional`, or a size-adjusted fallback, for Newsreader on the
       `h1`.
   - If it still misses after round 3, record it in README Limitations. The README already
     reports LCP honestly.
2. **One label collision at 360 px.** The Ch2 Meta annotation ("9/12 loan apps, 1/12 bank
   apps") overlaps the Meta row's "21/52" n label and its loan dot
   (`verify/screens/360x800-ch2.png`; `round2.json`, `render_360.overlaps`).
   - At the same width, the Ch1 "Public: 33" annotation overlaps the "Non-finance n=10 ·
     median 6" row label.
   - 390, 768 and 1440 px are clean.

## F. Repo + README, round 2: PASS (local). The GitHub CI run is pending the first push

I ran the CI workflow's commands locally on a fresh `git clone` of HEAD `ecc1ed8`:
- **pipeline job:**
  - `uv sync --frozen` succeeds.
  - `make lint`: ruff check and ruff format are clean (28 files).
  - `make all`: 16 tests pass.
  - `git diff --exit-code -- web/static/data data/processed/*.json` shows no diff.
  - Total time: 10 s.
- **web job:** `npm ci`, then `npm run check` (0 errors, 0 warnings), then `npm run build`.
  Total time: 8 s.
- The workflow triggers on pushes to `main`, and the local branch is `main`.

Other checks:
- `verify/` is now committed.
- The README clone URL is now `https://github.com/Ashmitareddy/inside-your-loan-app.git`.

Still open, by design: `VERIFIER_SUMMARY` (README.md:88) is filled in after this round, and
the live-site URL is confirmed after deploy. I can't confirm a green run on GitHub until the
repo is pushed, so the builder should check the first Actions run.

## G. Ethics + privacy, round 2: PASS on the working tree. History rewrite pending

Exodus pages:
- `pipeline/ingest/exodus.py:58-64` strips the "Signed by" certificate block before saving.
- In the working tree no cached page contains "Common Name", "Issuer", "Subject" or
  "Serial".
- `git grep` at HEAD finds none of the individual names seen in round 1.

Play cache:
- Search files now keep only `appId` and `title`, and details files only the 7 listed fields.
- No e-mail address remains in `data/raw/play/`.
- No tracked file contains a gmail, yahoo or hotmail address. The only "yahoo" hits are
  developer.yahoo.com and aim.yahoo.com URLs.
- `data/SOURCES.md` describes both trims ("Kept fields" and the "Signed by" note at line 34).

History:
- The old raw files are still in git history: `git log --all -S "Common Name"` lists 4
  commits.
- The builder plans to squash history into one fresh commit before the first push. **G only
  holds if that rewrite happens before anything is pushed.** Check with
  `git log --all -S "Common Name"` (it should print nothing).

## X2. tracker_owner.csv sources, round 2: PASS

I re-ran `uv run python -m verify.owner_sources <tmp>` at 1.5 s spacing.
- **57 of 62** source URLs load and mention the stated parent company, up from 50.
- All 10 rows flagged in round 1 were changed. The new rows read:

| tracker | parent | new source | result |
|---|---|---|---|
| UserExperior | UserExperior (parent and HQ marked unverified) | Exodus tracker page 435 | The catalogue entry exists (`_trackers.json`). The note says honestly that the company domain is dead |
| Appodeal Stack | Appodeal | appodeal.com | loads, names Appodeal |
| ChartBoost | Take-Two Interactive | Business Wire release on Zynga closing the deal (Aug 2021) | Blocked for automated clients (HTTP 403 / timeout), so it can't be machine-verified. The ownership chain Zynga → Take-Two is correct to my knowledge |
| Flurry | Yahoo | Wikipedia "Flurry (company)" | loads, names Yahoo |
| Ogury Presage | Ogury | ogury.com/company | loads |
| Pangle | ByteDance | pangleglobal.com/terms | loads, names ByteDance |
| SuperAwesome | SuperAwesome (independent again) | SuperAwesome blog post on the buyout from Epic Games | loads, names Epic Games |
| Branch | Branch | branch.io/about | loads |
| Appdynamics | Cisco | Cisco newsroom: acquisition completed | loads |

Bot-blocked, not dead:
- `adjust.com` returned HTTP 429.
- `adobe.com/experience-cloud.html` returned HTTP 301 to business.adobe.com, then a timeout or
  403 for an automated client.

Both parents (AppLovin, Adobe) are uncontroversial, so I don't count these as failures.

---

## Round 2: remaining fixes

1. **D:** Trim `pipeline/analysis/claims.py` (303 lines) to ≤ 300. Optionally remove the
   unreached `/reports/search/` branch of `exodusUrl`.
2. **E1 (LCP):**
   - Get mobile LCP under 2.5 s: inline the critical CSS (`kit.inlineStyleThreshold`), keep
     `Network.*.css` out of the initial page, and review how the Newsreader font loads for
     the hook `h1`.
   - Otherwise, record the miss in README Limitations (the brief allows this after round 3).
3. **E2 (360 px collisions):**
   - Move the Ch2 Meta annotation off the "21/52" label at narrow widths. For example, put it
     under the row or hide the n label for that row.
   - Move the Ch1 "Public: 33" annotation off the "Non-finance" row label.
4. **F/G follow-through, not failures yet:**
   - Squash history before the first push and confirm `git log --all -S "Common Name"` is
     empty.
   - Push and confirm the first GitHub Actions run is green.
   - Fill in `VERIFIER_SUMMARY`.
