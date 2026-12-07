"""Extra check: every tracker_owner.csv row against (a) its own source URL, fetched live,
and (b) the Exodus tracker catalogue already cached in data/raw/exodus/_trackers.json
(website + "Ownership" section).

Non-Exodus sites only (the one Exodus page is fetched by verify/rescrape.py at 31 s spacing).
1.5 s between requests, descriptive UA, pages saved to argv[1] (temp folder).

Run: uv run python -m verify.owner_sources /path/to/tmpdir
"""

from __future__ import annotations

import csv
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
UA = "inside-your-loan-app-verifier/0.1 (independent source check; 1 req per 1.5 s)"

cat = json.loads((ROOT / "data/raw/exodus/_trackers.json").read_text())["trackers"]
by_name = {t["name"]: t for t in cat.values()}
rows = list(csv.DictReader((ROOT / "data/curated/tracker_owner.csv").open()))
res = []
for r in rows:
    url = r["source_url"]
    t = by_name.get(r["tracker_name"])
    own = ""
    if t:
        m = re.search(r"## Ownership\s*(.+?)(\n##|\Z)", t["description"] or "", re.S)
        own = re.sub(r"\s+", " ", m.group(1))[:160] if m else ""
    cat_site = urlparse(t["website"]).netloc.removeprefix("www.") if t and t.get("website") else ""
    src_host = urlparse(url).netloc.removeprefix("www.")
    status, final, mentions = None, None, None
    if "exodus-privacy" not in url:
        try:
            resp = requests.get(url, headers={"User-Agent": UA}, timeout=25, allow_redirects=True)
            status, final = resp.status_code, resp.url
            body = resp.text.lower()
            co = r["parent_company"].split(" (")[0].lower()
            mentions = {
                "company": co in body,
                "tracker": r["tracker_name"].split(" (")[0].lower() in body,
            }
        except Exception as e:  # noqa: BLE001
            status = f"ERR {type(e).__name__}"
        time.sleep(1.5)
    res.append(
        {
            "tracker": r["tracker_name"],
            "company": r["parent_company"],
            "url": url,
            "status": status,
            "final_url": final,
            "mentions": mentions,
            "in_exodus_catalogue": bool(t),
            "catalogue_site": cat_site,
            "same_host_as_catalogue": bool(cat_site)
            and cat_site.split(".")[-2:] == src_host.split(".")[-2:],
            "exodus_ownership": own,
        }
    )
    print(json.dumps(res[-1]), flush=True)
(OUT / "owner_sources.json").write_text(json.dumps(res, indent=1))
