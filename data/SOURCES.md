# Data sources

All access dates are 2026-12-07 (UTC). Raw responses are kept unchanged in `data/raw/`.

## 1. Google Play (app selection only)

- **Access:** `google-play-scraper` (Python), `search(term, lang="en", country="in", n_hits=30)`
  then `app(package_id, lang="en", country="in")`, 1.5 s between calls.
- **Terms:** finance: instant loan, personal loan, loan app, bank, mobile banking, net banking,
  UPI, UPI payment app, recharge and bill payment, stock trading app, mutual fund app, demat
  account. Baseline: news, weather, calculator, education app, file manager.
- **Kept fields:** search results keep only package id and title, in rank order (full results
  include app descriptions, which can contain developers' personal e-mail addresses). Details keep
  package id, title, genre, developer (company) name, install bucket and rating. Nothing about any
  user is fetched or stored.
- **Raw:** `data/raw/play/search/*.json`, `data/raw/play/details/*.json`.
- **Output:** `data/app_list.csv` (frozen), `data/interim/app_list_excluded.csv` (every excluded
  app with its reason). Rules: see PLAN.md, "Selection rules".
- **Terms of use:** public listing metadata, used for research and not republished in bulk.
  Only app names and developers appear on the site.

## 2. Exodus Privacy reports

- **URL pattern:** `https://reports.exodus-privacy.eu.org/en/reports/<package_id>/latest/`
  (public HTML). The JSON API needs a token for report lookups, so it isn't used.
  Tracker catalogue: `https://reports.exodus-privacy.eu.org/api/trackers` (public JSON).
- **Rate:** one request every 30 s, as `robots.txt` asks (`Crawl-delay: 30`). User-Agent names
  the project. Every request is logged in `data/raw/exodus/_fetch_log.csv`.
- **What a report contains:** app version, report date, source store, tracker signatures found
  (name, Exodus id, categories) and permissions declared in the manifest.
- **Terms:** Exodus is a non-profit that publishes these reports for the public. Each app on the
  site links to its report.
- **Raw:** `data/raw/exodus/<package_id>.html`, or `<package_id>.missing` if Exodus returned 404.
  Each page is saved as fetched except for the "Signed by" block (APK signing certificate), which
  is removed before saving because its issuer and subject fields can name individual developers.

### Apps with no Exodus report ("no report")

Exodus returned 404 for these 12 of the 64 listed apps. Nothing is filled in for them.

| package | app | category |
|---|---|---|
| `com.balancehero.truebalance` | True Balance - Loan App & UPI | loan |
| `in.hanafintech` | PayRupik Instant Personal Loan | loan |
| `com.pocketly` | Pocketly Instant Personal Loan | loan |
| `in.rebase.app` | Olyv: Loans & Credit Score | loan |
| `app.oolka.com` | Oolka AI: Credit Score & Loans | loan |
| `money.gocredit.ai` | GoCredit Instant Personal Loan | loan |
| `com.ltfs.d2c` | L&T Finance : PLANET Loan App | loan |
| `in.loanfront.android` | LoanFront - Personal Loan App | loan |
| `com.incred.customer` | Instant Personal Loan : InCred | loan |
| `com.boi.ua.android` | BOI Mobile | bank |
| `com.hdfcbank.payzapp` | PayZapp UPI Wallet, Pixel Card | bank |
| `money.super.payments` | super.money - UPI by Flipkart | payments |

### Replacements (selection rule 7)

Only 48 of the 60 rule-selected apps had a report, below the 50 floor, so each app without a report was
replaced by the next-largest app in its category's pool that has one. Originals stay listed.
Baseline apps are not topped up.

| package | app | category | replaces |
|---|---|---|---|
| `co.tslc.cashe.android` | CASHe: Quick Personal Loan App | loan | com.balancehero.truebalance |
| `com.kotak.bank.mobile` | Kotak Bank | bank | com.boi.ua.android |
| `com.hdfcbank.android.now` | HDFC Bank App: Banking & Cards | bank | com.hdfcbank.payzapp |
| `com.tatadigital.tcp` | Tata Neu: UPI, Cards, Rewards | payments | money.super.payments |

The loan pool ran out after one replacement: these further loan candidates were checked and also
have no Exodus report: `com.buddyloan.vls`, `com.fatakpay`, `com.finnable.customer`, `com.hdbfs.myportal`, `com.inditab.inditab`, `com.portal.hcin`, `in.bajajfinservmarkets.app`, `in.dmifinance.app`, `io.attabot.app.paymeindia`. One bank candidate,
`com.bbl.mobilebanking` (Bangkok Bank), was fetched and then excluded as not Indian (rule 4);
its page was deleted.

## 3. Tracker → parent company (curated)

`data/curated/tracker_owner.csv`: one row per tracker that actually appears in the data, with a
source URL (the tracker's own site or its Exodus page) and a note where ownership or
headquarters needs explaining (acquisitions, India-founded companies headquartered abroad).

## 4. Android permission protection levels

- **URL:** https://developer.android.com/reference/android/Manifest.permission (CC BY 2.5)
- **Raw:** `data/raw/android/manifest_permission.html`; parsed by
  `pipeline/ingest/android_permissions.py` into `data/interim/android_protection_levels.csv`.
- **Sensitive groups:** `data/curated/sensitive_permissions.csv` maps the permissions that matter
  here (contacts, SMS, call log, precise location, camera, microphone, storage/media,
  installed-apps list, phone state) to the nine groups shown on the site. All are "dangerous" in
  Android's docs except `QUERY_ALL_PACKAGES` (normal, but restricted by Google Play policy) and
  `MANAGE_EXTERNAL_STORAGE` (signature|appop).

## 5. RBI

- **Document:** Reserve Bank of India (Digital Lending) Directions, 2025, RBI/2025-26/36,
  DOR.STR.REC.19/21.07.001/2025-26, dated 8 May 2025.
- **URL:** https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12848
- **Raw:** `data/raw/rbi/directions_2025.html`. Two sentences from para 12(i) are quoted
  verbatim in `data/curated/rbi_quotes.json`.

## Row counts through cleaning

| step | rows |
|---|---|
| Play search hits (17 terms × up to 30) | see `data/raw/play/search/` |
| Apps listed (`data/app_list.csv`) | 64 (60 by rule + replacements) |
| Excluded with a logged reason | see `data/interim/app_list_excluded.csv` |
| Apps with an Exodus report | 52 |
| App–tracker rows parsed → after de-duplication on (package_id, tracker_id) | 412 → 412 |
| App–permission rows parsed → after normalising `android.Manifest.permission.X` to `android.permission.X` and de-duplicating on (package_id, permission) | 1882 → 1880 |

Every parsed report is checked against the counts printed in the report's own header. A
mismatch stops the pipeline. Exact numbers are regenerated in `data/processed/cleaning_log.json`.
