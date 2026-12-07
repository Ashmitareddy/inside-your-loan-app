"""Build the frozen app list from Google Play search results (country=in, lang=en).

Selection is rule-based (PLAN.md, "Selection rules"). Nothing is hand-picked: change a
rule here, re-run with --refresh, and the diff shows in git. The only manual input is
EXCLUDE (apps from providers that do not serve Indian users, or preinstalled phone-maker
apps), and every entry there carries its reason.

Raw search + detail responses are cached in data/raw/play/, so a re-run fetches nothing.
Once data/app_list.csv exists the script exits early unless --refresh is passed.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import time
from datetime import UTC, datetime
from pathlib import Path

from google_play_scraper import app as play_app
from google_play_scraper import search as play_search

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "raw" / "play"
OUT = ROOT / "data" / "app_list.csv"
EXCLUDED_OUT = ROOT / "data" / "interim" / "app_list_excluded.csv"
SEED = 20261207
MIN_INSTALLS = 100_000
DELAY_S = 1.5

FINANCE_TERMS = [
    "instant loan", "personal loan", "loan app",
    "bank", "mobile banking", "net banking",
    "UPI", "UPI payment app", "recharge and bill payment",
    "stock trading app", "mutual fund app", "demat account",
]  # fmt: skip
BASELINE_TERMS = ["news", "weather", "calculator", "education app", "file manager"]

# Rule 3: a finance app's category is the first of these keywords that appears in its
# Play Store title (how the app describes itself). Developer names containing "bank"
# are always "bank" (rule 2).
TITLE_KEYWORDS = [
    ("loan", re.compile(r"\b(loans?|emi|credit line|cash)\b", re.I)),
    ("payments", re.compile(r"\b(upi|pay|payments?|wallet|recharge|bills?)\b", re.I)),
    ("investing", re.compile(r"\b(stocks?|trading|mutual funds?|demat|ipo|invest\w*)\b", re.I)),
]

TARGET = {"loan": 20, "bank": 12, "payments": 10, "investing": 8, "baseline": 10}
LOAN_SMALL_DRAW = 5  # rule 5: 5 of the 20 loan apps come from the smaller half of the pool
BASELINE_PER_TERM = 2

# Rule 4: providers that do not serve Indian users, and preinstalled phone-maker apps
# (these are not installed from Play in the usual way). Reason is published.
EXCLUDE = {
    "com.infonow.bofa": "US bank (Bank of America); not an Indian provider",
    "id.co.bankbkemobile.digitalbank": "Indonesian bank (SeaBank Indonesia)",
    "com.sbg.mobile.phone": "South African bank (Standard Bank / Stanbic)",
    "com.bbl.mobilebanking": "Thai bank (Bangkok Bank)",
    "com.rbs.mobile.android.natwest": "UK bank (NatWest)",
    "com.binance.dev": "global crypto exchange, not an Indian broker",
    "com.tradingview.tradingviewapp": "global charting service, not an Indian broker",
    "com.fusionmedia.investing": "global market-news site, not a broker",
}
OEM_PREFIXES = ("com.coloros.", "com.miui.", "com.sec.android.", "com.samsung.", "com.oppo.")


def _cache_json(path: Path, fetch):
    if path.exists():
        return json.loads(path.read_text())
    data = fetch()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, default=str, indent=1))
    time.sleep(DELAY_S)
    return data


def cached_search(term: str) -> list[dict]:
    path = CACHE / "search" / f"{term.replace(' ', '_')}.json"
    # only id and title are kept: full hits carry descriptions with developers' contact e-mails
    hits = _cache_json(
        path,
        lambda: [
            {"appId": h["appId"], "title": h.get("title")}
            for h in play_search(term, lang="en", country="in", n_hits=30)
        ],
    )
    return [{"appId": h["appId"], "rank": i} for i, h in enumerate(hits)]


DETAIL_FIELDS = ("appId", "title", "genre", "developer", "installs", "minInstalls", "score")


def cached_details(package_id: str) -> dict | None:
    path = CACHE / "details" / f"{package_id}.json"

    def fetch():
        try:
            d = play_app(package_id, lang="en", country="in")
        except Exception as exc:  # app removed / not available in India
            return {"appId": package_id, "error": type(exc).__name__}
        return {k: d.get(k) for k in DETAIL_FIELDS}

    d = _cache_json(path, fetch)
    return None if "error" in d else d


def classify(d: dict) -> str | None:
    if "bank" in (d.get("developer") or "").lower():
        return "bank"
    hits = []
    for cat, rx in TITLE_KEYWORDS:
        m = rx.search(d["title"])
        if m:
            hits.append((m.start(), cat))
    return min(hits)[1] if hits else None


def build_pool(terms: list[str], finance: bool, excluded: list[dict]) -> dict[str, dict]:
    pool: dict[str, dict] = {}
    for term in terms:
        for hit in cached_search(term):
            pid = hit["appId"]
            if pid in pool:
                continue
            d = cached_details(pid)
            if d is None:
                continue
            if (d.get("minInstalls") or 0) < MIN_INSTALLS:
                continue
            if (d["genre"] == "Finance") != finance:
                continue
            if pid in EXCLUDE or pid.startswith(OEM_PREFIXES):
                reason = EXCLUDE.get(pid, "preinstalled phone-maker app")
                excluded.append({"package_id": pid, "app_name": d["title"], "reason": reason})
                continue
            pool[pid] = {**d, "term": term, "rank": hit["rank"]}
    return pool


def by_size(apps: list[dict]) -> list[dict]:
    return sorted(apps, key=lambda d: (-d["minInstalls"], d["rank"], d["appId"]))


def select_finance(cat: str, apps: list[dict]) -> list[dict]:
    ranked = by_size(apps)
    n = TARGET[cat]
    n_small = LOAN_SMALL_DRAW if cat == "loan" else 0
    big = [{**d, "why": "largest install bucket in pool"} for d in ranked[: n - n_small]]
    rest = ranked[n - n_small :]
    small_half = rest[len(rest) // 2 :] if len(rest) >= 2 * n_small else rest
    drawn = random.Random(SEED).sample(small_half, min(n_small, len(small_half)))
    return big + [{**d, "why": "seeded random draw from smaller half of pool"} for d in drawn]


def select_baseline(pool: dict[str, dict]) -> list[dict]:
    out = []
    for term in BASELINE_TERMS:
        mine = by_size([d for d in pool.values() if d["term"] == term])[:BASELINE_PER_TERM]
        out += [{**d, "why": f"top {BASELINE_PER_TERM} by installs for this term"} for d in mine]
    return out


def to_row(d: dict, cat: str, reason: str, today: str) -> dict:
    return {
        "package_id": d["appId"],
        "app_name": d["title"],
        "category": cat,
        "developer": d["developer"],
        "installs_bucket": d["installs"],
        "play_rating": round(d["score"], 2) if d.get("score") else "",
        "selection_reason": reason,
        "date_selected": today,
    }


MIN_WITH_REPORT = 50


def replace_missing() -> None:
    """Rule 7: if fewer than 50 listed apps have an Exodus report, replace each app without one
    by the next-largest app in the same category's pool that has a report. Originals stay
    listed (as 'no report'); replacements are appended and labelled."""
    from pipeline.ingest import exodus

    with OUT.open() as f:
        rows = list(csv.DictReader(f))
    raw = exodus.RAW
    # the trigger looks only at the original rule-based list, so re-runs are deterministic
    original = [r for r in rows if not r["selection_reason"].startswith("replacement")]
    has_report = [r for r in original if (raw / f"{r['package_id']}.html").exists()]
    missing = [r for r in original if (raw / f"{r['package_id']}.missing").exists()]
    print(f"{len(has_report)} of {len(original)} originally selected apps have reports")
    if len(has_report) >= MIN_WITH_REPORT:
        return
    fin = build_pool(FINANCE_TERMS, finance=True, excluded=[])
    listed = {r["package_id"] for r in rows}
    today = datetime.now(UTC).date().isoformat()
    for miss in missing:
        tag = f"replacement for {miss['package_id']}"
        if any(r["selection_reason"].startswith(tag) for r in rows):
            continue
        cat = miss["category"]
        if cat == "baseline":
            continue  # baseline is a comparison group; not topped up
        for d in by_size([d for d in fin.values() if classify(d) == cat]):
            if d["appId"] in listed:
                continue
            listed.add(d["appId"])
            status = exodus.fetch_report(d["appId"])
            print(f"  {cat}: candidate {d['appId']}: {status}")
            if (raw / f"{d['appId']}.html").exists():
                reason = (
                    f"replacement for {miss['package_id']} (no Exodus report): "
                    "next largest in pool with a report"
                )
                rows.append(to_row(d, cat, reason, today))
                break
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"app list now {len(rows)} rows")


def main(refresh: bool) -> None:
    if OUT.exists() and not refresh:
        print(f"{OUT.relative_to(ROOT)} is frozen; pass --refresh to rebuild")
        return
    today = datetime.now(UTC).date().isoformat()
    excluded: list[dict] = []
    fin = build_pool(FINANCE_TERMS, finance=True, excluded=excluded)
    chosen: list[dict] = []
    for cat in ("loan", "bank", "payments", "investing"):
        apps = [d for d in fin.values() if classify(d) == cat]
        picked = select_finance(cat, apps)
        print(f"{cat}: pool={len(apps)} chosen={len(picked)}")
        chosen += [{**d, "category": cat} for d in picked]
    unclassified = [d for d in fin.values() if classify(d) is None]
    excluded += [
        {"package_id": d["appId"], "app_name": d["title"], "reason": "no category keyword in title"}
        for d in unclassified
    ]
    base = select_baseline(build_pool(BASELINE_TERMS, finance=False, excluded=excluded))
    chosen += [{**d, "category": "baseline"} for d in base]
    print(f"baseline: chosen={len(base)}")

    rows = [
        to_row(d, d["category"], f"{d['why']} (search term: '{d['term']}')", today) for d in chosen
    ]
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    EXCLUDED_OUT.parent.mkdir(parents=True, exist_ok=True)
    with EXCLUDED_OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["package_id", "app_name", "reason"])
        w.writeheader()
        w.writerows({d["package_id"]: d for d in excluded}.values())
    print(f"wrote {len(rows)} apps -> {OUT.relative_to(ROOT)}; {len(excluded)} exclusions logged")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--replace-missing", action="store_true")
    args = ap.parse_args()
    if args.replace_missing:
        replace_missing()
    else:
        main(args.refresh)
