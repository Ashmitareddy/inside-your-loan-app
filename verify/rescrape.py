"""Extra check: re-fetch 5 random apps' Exodus reports live and compare tracker counts with
data/processed/app_trackers.parquet. Also fetches each app's "other versions" list to see
whether /latest/ really is the newest report, and the one Exodus tracker page cited in
tracker_owner.csv.

Polite: one request every 31 s (robots.txt asks for Crawl-delay: 30), descriptive UA.
Writes only to the folder given as argv[1] (a temp folder), never to data/raw.

Run: uv run python -m verify.rescrape /path/to/tmpdir
"""

from __future__ import annotations

import csv
import json
import random
import re
import sys
import time
from pathlib import Path

import polars as pl
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
UA = "inside-your-loan-app-verifier/0.1 (independent re-check of a research project; 1 req/31s)"
HOST = "https://reports.exodus-privacy.eu.org"
SEED = 9137
_last = [0.0]


def get(url: str, name: str) -> str:
    wait = 31 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    r = requests.get(url, headers={"User-Agent": UA}, timeout=60)
    _last[0] = time.time()
    (OUT / name).write_text(r.text)
    print(f"{r.status_code} {url}", flush=True)
    return r.text


robots = get(f"{HOST}/robots.txt", "robots.txt")
print(robots)

with_report = sorted(p.stem for p in (ROOT / "data/raw/exodus").glob("*.html"))
listed = {r["package_id"] for r in csv.DictReader((ROOT / "data/app_list.csv").open())}
pool = [p for p in with_report if p in listed]
picks = random.Random(SEED).sample(pool, 5)
print("picked:", picks)

trk = pl.read_parquet(ROOT / "data/processed/app_trackers.parquet")
rx = re.compile(r'href="/en/trackers/(\d+)/">')
results = []
for pid in picks:
    h = get(f"{HOST}/en/reports/{pid}/latest/", f"{pid}.latest.html")
    t0 = h.find('id="trackers"')
    t1 = h.find('id="permissions"')
    live = sorted({int(x) for x in rx.findall(h[t0:t1])})
    ver = re.search(r"Version (.+?) -", h)
    created = re.search(r"Report created on ([^<\n]+)", h)
    processed = sorted(trk.filter(pl.col("package_id") == pid)["tracker_id"].to_list())
    hs = get(f"{HOST}/en/reports/search/{pid}/", f"{pid}.versions.html")
    results.append(
        {
            "package_id": pid,
            "live_version": ver.group(1).strip() if ver else None,
            "live_created": created.group(1).strip() if created else None,
            "live_count": len(live),
            "processed_count": len(processed),
            "same_ids": live == processed,
            "versions_page_chars": len(hs),
        }
    )

# the one Exodus page cited as a source in tracker_owner.csv
for r in csv.DictReader((ROOT / "data/curated/tracker_owner.csv").open()):
    if "exodus-privacy" in r["source_url"]:
        h = get(r["source_url"], f"tracker_{r['tracker_name']}.html")
        results.append({"tracker_page": r["source_url"], "mentions_israel": "Israel" in h})

(OUT / "results.json").write_text(json.dumps(results, indent=1))
print(json.dumps(results, indent=1))
