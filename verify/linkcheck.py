"""Fetch the report pages the site's "Open the full report" link points to for a few apps and
say which app/version each one actually shows. 31 s between requests (Exodus Crawl-delay 30).

Run: uv run python -m verify.linkcheck /path/to/tmpdir pkg1 pkg2 ...
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1])
UA = "inside-your-loan-app-verifier/0.1 (independent re-check of a research project; 1 req/31s)"
apps = {a["id"]: a for a in json.loads((ROOT / "web/static/data/apps.json").read_text())}
time.sleep(31)  # spacing from any earlier Exodus request
for i, pid in enumerate(sys.argv[2:]):
    if i:
        time.sleep(31)
    a = apps[pid]
    url = f"https://reports.exodus-privacy.eu.org/en/reports/{a['report_id']}/"
    r = requests.get(url, headers={"User-Agent": UA}, timeout=60)
    (OUT / f"link_{a['report_id']}.html").write_text(r.text)
    title = re.search(r"<title>(.*?)</title>", r.text, re.S)
    handle = re.search(r"Handle:</[^>]+>\s*<[^>]+>([^<]+)", r.text)
    print(
        f"{pid} (site shows v{a['version']}) -> {url} -> HTTP {r.status_code}; page title: "
        f"{title.group(1).strip() if title else None!r}; handle: "
        f"{handle.group(1).strip() if handle else None}"
    )
