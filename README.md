# What's Inside Your Loan App?

An X-ray of the tracker code and phone permissions packed inside India's finance apps, and how
instant-loan apps compare with banks.

**Live site: https://inside-your-loan-app.vercel.app** <!-- TODO(owner): confirm after deploy -->

![The story's opening screen: a phone drawn as an X-ray, with tracker companies shown as chips inside](docs/screenshot.png)

## Why I built this

<!-- The owner's own words from the kickoff; only capitalisation and apostrophes fixed. -->
> Well, what made me curious is what all it tracks and how especially loan apps work. I was
> looking at a problem statement for a hackathon and it made me curious to research about it. And
> man, money money. Who doesn't wanna know how a loan app works or what's inside it. (gen-z core)

## The question

Do Indian instant-loan apps contain more third-party tracker code, and ask for more sensitive
permissions, than bank, payments, investing and everyday non-finance apps?

## Key findings

Numbers below are copied from `web/static/data/claims.json`; brackets are bootstrap 95% intervals.

1. **Loan apps contain code from more trackers than bank apps.** Median 9 trackers
   [7–12] across 12 loan apps vs 5 [2.5–7] across 12 bank apps; the
   difference of 4 has an interval of 1–8, which excludes zero. Against payments
   apps the interval (-1.5 to 7) crosses zero, so those are "similar". Caveat: the median loan
   report is from 2023-06-09, the median bank report from 2026-07-14. ([Chapter 1](https://inside-your-loan-app.vercel.app/#ch1))
2. **A few companies are inside almost everything.** Google code appears in 47 of the
   52 apps with a report. Meta code is in 9 of 12 loan apps but 1 of 12 bank apps.
   ([Chapter 2](https://inside-your-loan-app.vercel.app/#ch2))
3. **On permissions the picture flips.** Bank apps declare a median of 8 sensitive permission
   groups, loan apps 5. Contacts: 12/12 bank apps vs 4/12 loan apps; call log: 0/12 loan
   apps. RBI's 2025 digital-lending directions tell lending apps to desist from accessing files and
   media, contact lists, call logs and telephony functions (para 12(i)).
   ([Chapter 3](https://inside-your-loan-app.vercel.app/#ch3))

## How it works

```mermaid
flowchart LR
  A[Google Play search<br/>country=in] -->|rules, frozen| B[data/app_list.csv]
  B --> C[Exodus report pages<br/>30 s apart, cached]
  D[Exodus tracker catalogue] --> E
  C --> E[parse + validate<br/>pandera]
  F[Android docs:<br/>protection levels] --> E
  G[curated:<br/>tracker → company] --> H
  E --> H[metrics + bootstrap CIs<br/>network + SDK twins]
  H --> I[claims.json<br/>+ site data]
  I --> J[SvelteKit static site<br/>on Vercel]
  K[RBI directions<br/>2 quotes] --> I
```

## Data sources

| Source | What | Licence / terms | Accessed |
|---|---|---|---|
| [Exodus Privacy](https://reports.exodus-privacy.eu.org) | Static-analysis reports: tracker signatures and declared permissions per app version, plus the tracker catalogue | Public reports from a non-profit; read at their robots.txt rate (30 s); credited and linked per app | 2026-12-07 |
| Google Play (via [`google-play-scraper`](https://github.com/JoMingyu/google-play-scraper)) | Search results and public listing metadata, used only to pick apps by rule | Public metadata; only titles, developer (company) names, install buckets and ratings are kept | 2026-12-07 |
| [Android Manifest.permission reference](https://developer.android.com/reference/android/Manifest.permission) | Protection level of each permission | CC BY 2.5 | 2026-12-07 |
| [RBI (Digital Lending) Directions, 2025](https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12848) | Para 12(i) on phone-resource access, quoted | Public regulatory text | 2026-12-07 |
| `data/curated/tracker_owner.csv` | Tracker → parent company, one source URL per row | Mine, CC BY 4.0 | 2026-12-07 |

Full details, row counts at each step and the apps with no report are in
[data/SOURCES.md](data/SOURCES.md).

## Methods and validation

- **Selection** is rule-based and frozen in `data/app_list.csv` (rules in PLAN.md, code in
  `pipeline/ingest/app_list.py`, every exclusion logged with a reason). Category comes from the
  app's own Play title; nothing is hand-sorted.
- **Parsing** is checked twice: pandera schemas on every table, and each report's parsed tracker
  and permission counts must equal the counts printed in the report's header.
- **Uncertainty:** medians come with percentile-bootstrap 95% intervals (1000 resamples,
  seed 42); differences use independent resampling of both groups. Overlapping or zero-crossing
  intervals are written as "similar". Every category has n < 30, and the site flags it.
- **No hand-typed numbers:** the site copy uses `{claim:id}` tokens only. A test fails on any
  digit outside a token, any unknown token, and any claim without a source file and function.
  Charts draw from `web/static/data/summary.json` and `apps.json`, which the same script
  (`pipeline/analysis/claims.py`) writes from the same processed files. Every company a chart
  names also has its own claims (top 10 owners).
- **Reproducibility:** fixed seeds, sorted outputs; `make all` twice gives byte-identical files,
  and CI fails if the committed outputs differ from a fresh run.
- **Inter-rater agreement:** not applicable; no item is labelled by hand except the
  tracker → company table, which carries one source URL per row.
- **Independent verification:** a separate agent with fresh context checked the repo against
  the brief's checklist and wrote its own code in `verify/` (report: [VERIFY_REPORT.md](VERIFY_REPORT.md)).
  - Its own parser of the raw Exodus pages reproduces 151 of 151 claims exactly, and
    `make verify` re-runs that check.
  - A fresh re-scrape of 5 apps matched the cached reports.
  - The app selection re-derives exactly from the rules.
  - 57 of 62 company sources load and name the parent. The other 5 block automated clients
    and were checked by hand.
  - Round 1 found real bugs: wrong report links, personal data in raw files, weak sources and
    unreadable mobile text. All were fixed in rounds 2–3.
- **Lighthouse (mobile):** Performance 94–95 · Accessibility 100 · Best Practices 100 · SEO 100
  (Lighthouse 12, mobile preset, three runs on the gzip-served production build, 2026-12-08).
  CLS 0.02, TBT ≤ 20 ms. Initial JS is about 120 KB gzipped including GSAP; `3d-force-graph`
  loads only when a reader asks for 3D. LCP is 2.6 s, just over the 2.5 s target (see Limitations).

## Run it yourself

You need Python 3.11+, [uv](https://docs.astral.sh/uv/), Node 22 and `make`. Rebuilding everything
from the raw files in the repo takes about a minute. No network or API keys needed.

```bash
git clone https://github.com/Ashmitareddy/inside-your-loan-app.git
```

```bash
cd inside-your-loan-app && uv sync
```

```bash
make all
```

```bash
cd web && npm ci && npm run dev
```

Open http://localhost:5173. `make all` rebuilds `data/processed/` and `web/static/data/` from
`data/raw/` and runs the tests. To re-fetch the raw data, run `make fetch`. That takes about
35 minutes because Exodus asks for 30 seconds between requests.

## Project structure

```
pipeline/
  ingest/     app_list.py (Play search, rules), exodus.py (reports), android_permissions.py
  clean/      parse_reports.py (HTML → validated parquet)
  analysis/   metrics.py (medians, CIs, shares), network.py (graph, SDK twins), claims.py
  tests/
data/
  raw/        as fetched: play/, exodus/, android/, rbi/
  curated/    tracker_owner.csv, sensitive_permissions.csv, rbi_quotes.json
  interim/    processed/   app_list.csv   SOURCES.md
verify/       the independent verifier's own code
web/          SvelteKit site (copy in src/lib/copy/story.json, data in static/data/)
```

## Limitations and ethics

- **Code is not behaviour.** Exodus finds tracker *code signatures* by static analysis. That a
  library is packaged in an app does not show that it runs, what it collects, or where data goes.
  The site always says "contains code from", never "tracks you".
- **Declared is not granted.** Permissions come from the manifest. Dangerous permissions still
  need the user to tap Allow.
- **Sampling bias.** Apps come from Google Play search results (India, English, one day). Search
  ranking decides the pool, and bigger apps are favoured by design. Android only, Play Store only.
- **Coverage gaps.** Exodus analyses an app only after someone asks for it, so smaller lenders are
  much more likely to have no report. Those apps are listed as "no report" and never filled in.
  Reports are dated: each app's version and scan date are shown, and some reports are years old.
- **Measurement error.** Obfuscated or in-house trackers can be missed. Exodus's signature list is
  a curated catalogue, not everything that exists.
- **Small n.** Every category has fewer than 30 apps with reports. Percentages always come with
  their n, and medians come with bootstrap 95% intervals. Where intervals overlap, the site says
  "similar".
- **Categories come from titles.** A lender that titles itself "UPI, Personal Loans" counts as
  payments. The rule is mechanical on purpose (no hand-sorting), so read categories as "how the
  app describes itself".
- **Page speed.** Simulated mobile LCP is 2.6 s against a 2.5 s target, even though nothing
  blocks rendering: the headline is in the first 14 KB of HTML and its font is preloaded. The
  rest is the simulated slow-4G time to download the page's JavaScript and fonts.
- **Ethics.** No personal data is collected: only app and company metadata. No app or company is
  accused of anything. The site describes what is packaged in each app and links the primary
  source. The RBI directions are quoted, not interpreted as a legal finding about any app. Nothing
  here is legal or financial advice.

## Tech stack

Python 3.12, uv, polars, pandera, networkx, numpy, BeautifulSoup, pytest, ruff ·
SvelteKit (static), TypeScript, D3 modules, Scrollama, GSAP ScrollTrigger, 3d-force-graph
(lazy-loaded) · Newsreader, Instrument Sans, JetBrains Mono (self-hosted) · Vercel Hobby ·
GitHub Actions.

## Credits, licence, author

Code: MIT ([LICENSE](LICENSE)). Data keeps its source licence. See [CREDITS.md](CREDITS.md).
Built by Ashmita Reddy · [Portfolio](https://ashmitareddy.vercel.app) <!-- TODO(owner): confirm URL --> ·
LinkedIn: TODO(owner)
