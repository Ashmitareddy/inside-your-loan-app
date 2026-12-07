# PLAN: What's Inside Your Loan App?

## Core question
Do Indian instant-loan apps contain more third-party tracker code, and ask for more sensitive
permissions, than bank, payments, investing and non-finance apps?

## Sub-questions
- **Q1.** How many tracker signatures does each app contain? Median by category, bootstrap 95% CI.
- **Q2.** Which companies own those trackers? Share of apps containing at least one tracker from each.
- **Q3.** Which sensitive permissions (contacts, SMS, call log, precise location, camera,
  microphone, storage/media, installed-apps list, phone state) appear, by category?
- **Q4.** Do some apps share near-identical tracker sets ("SDK twins")? Reported as an observation.
- **Q5.** What do the RBI's Digital Lending Directions, 2025 say about access to phone resources?

## Data sources
| # | Source | Access | Licence / terms |
|---|---|---|---|
| 1 | Google Play search + app details (country=in, lang=en) | `google-play-scraper`, 1.5 s between calls, cached | Public metadata, used for app selection only. Only titles, developer names (companies), install buckets and ratings are stored |
| 2 | Exodus Privacy reports | Public HTML report pages, **30 s between requests** (robots.txt `Crawl-delay: 30`), cached. The API needs a token, so we don't use it | Exodus is a non-profit; reports are public. Cited and linked per app |
| 3 | Tracker → parent company | Hand-curated, `data/curated/tracker_owner.csv`, one source URL per row | Our own work (CC BY 4.0) |
| 4 | Android permission protection levels | developer.android.com Manifest.permission page, cached and parsed | Android docs: CC BY 2.5 (text) |
| 5 | RBI Digital Lending Directions, 2025 | rbi.org.in page, cached. Two short quotes | Public regulatory text, quoted with link and date |

## Selection rules (Source 1), implemented in `pipeline/ingest/app_list.py`
1. Search Play (India, English) for 12 fixed finance terms and 5 non-finance terms, 30 hits each.
2. Keep apps with ≥100,000 installs. Finance pool = Play genre "Finance"; baseline pool = any other genre.
3. Category: if the developer name contains "bank", the app is **bank** (published by a bank or a
   bank's subsidiary). Otherwise the category is the **first** category keyword in the app's Play
   title (how the app describes itself): loan words (loan, EMI, credit line, cash) → **loan**;
   UPI/pay/wallet/recharge/bills → **payments**; stocks/trading/mutual fund/demat/IPO/invest →
   **investing**. Apps with no keyword are dropped (logged).
4. Excluded and logged with a reason: providers that don't serve Indian users (foreign banks,
   global crypto/charting sites) and preinstalled phone-maker apps.
5. Take the largest apps by install bucket (tie → search rank). For **loan**, 15 largest + 5 drawn
   at random (seed 20261207) from the smaller half of the remaining pool, so smaller lenders are in.
6. Baseline: top 2 by installs for each of news, weather, calculator, education app, file manager.
7. The list is frozen in `data/app_list.csv` (2026-12-07). Apps without an Exodus report stay
   listed as "no report". They are not replaced unless fewer than 50 apps have reports.

Known side effect of rule 3: some lenders title themselves with "UPI" first (e.g. Moneyview), so
they count as payments. We kept the rule rather than override it by hand.

## Schemas
- `app_trackers.parquet`: package_id, tracker_id (int), tracker_name, tracker_categories (str, `|`-joined)
- `app_permissions.parquet`: package_id, permission (full name), short_name, protection_level, is_sensitive, sensitive_group
- `reports.parquet`: package_id, report_id, app_version, report_date_utc, source, n_trackers, n_permissions

## Analysis plan
- Per app: tracker_count, sensitive_permission_count (distinct sensitive groups, 0–9).
- Category medians with bootstrap 95% CIs (1,000 resamples, seed 42). Write "similar" when CIs overlap substantially.
- Owner share: share of apps with ≥1 tracker from each parent company, overall and by category.
- Permission × category prevalence (share of apps per group), with n.
- Network: bipartite app–tracker graph, tracker co-occurrence projection, Jaccard between apps' tracker
  sets, "SDK twins" = connected groups of apps with Jaccard ≥ 0.9 and ≥ 5 trackers each. Precomputed 2D layout.
- Every published number → `web/static/data/claims.json`.

## Story outline (hypotheses, not conclusions)
Hook (X-ray phone, distinct trackers found) → Ch1 count them (beeswarm + CIs) → Ch2 who's inside
(parent companies) → Ch3 what they can ask for (heat grid + RBI box) → Ch4 the twins (network) →
Ch5 check yours (search) → What this means → Methodology & limitations.

## Risks + fallbacks
- Small apps lack Exodus reports → list as "no report"; replace only if <50 reports.
- n per category is small (8–20) → wide CIs; say so, and grey out any group with n < 30 in
  percentage charts. With n < 30 in every category, we show the percentages but always print n and
  put "small sample" next to them, rather than hide everything.
- Exodus report versions differ by date → show version + scan date per app.
- 3D network may be slow → 2D canvas fallback using the precomputed layout.

## Simplicity choices
- Parse HTML reports instead of asking for an API token (no secrets needed at all).
- polars + pandera (polars backend) only; no pandas/duckdb.
- No labelling task in this project, so the kappa item (C) does not apply.

## Time plan
Data + analysis: day 1. Site: day 1–2. Verification + deploy: day 2.
