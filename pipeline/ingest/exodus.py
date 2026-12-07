"""Fetch Exodus Privacy reports for every app in data/app_list.csv.

Exodus's API needs a token for report lookups, so by default this reads the public
HTML report pages. The site's robots.txt asks for `Crawl-delay: 30`, so we wait 30 s
between every request. Each response is cached in data/raw/exodus/ and never fetched
twice, so the script is resumable: kill it and run it again.

  <package_id>.html     the "latest report" page, as served
  <package_id>.missing  written when Exodus has no report (HTTP 404)
  _trackers.json        the public tracker catalogue (GET /api/trackers)
  _fetch_log.csv        url, status, fetched_at_utc for every request
"""

from __future__ import annotations

import csv
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "exodus"
BASE = "https://reports.exodus-privacy.eu.org"
CRAWL_DELAY_S = 30  # from https://reports.exodus-privacy.eu.org/robots.txt
UA = (
    "inside-your-loan-app/0.1 (non-commercial data-journalism project; "
    "github.com/Ashmitareddy/inside-your-loan-app)"
)

_last_request = 0.0


def polite_get(url: str) -> requests.Response:
    global _last_request
    wait = CRAWL_DELAY_S - (time.monotonic() - _last_request)
    if wait > 0:
        time.sleep(wait)
    resp = requests.get(url, headers={"User-Agent": UA}, timeout=60, allow_redirects=False)
    _last_request = time.monotonic()
    with (RAW / "_fetch_log.csv").open("a", newline="") as f:
        csv.writer(f).writerow([url, resp.status_code, datetime.now(UTC).isoformat()])
    return resp


def fetch_catalogue() -> None:
    path = RAW / "_trackers.json"
    if path.exists():
        return
    resp = polite_get(f"{BASE}/api/trackers")
    resp.raise_for_status()
    path.write_bytes(resp.content)


_SIGNED_BY = re.compile(r"(<h4>Signed by</h4>).*?(</small>)", re.S)


def strip_certificate(html: str) -> str:
    """Drop the APK signing-certificate block before saving. Its issuer/subject fields can
    name individual developers, and nothing in this project uses them."""
    return _SIGNED_BY.sub(r"\1<!-- signing certificate removed before saving -->", html)


def fetch_report(package_id: str) -> str:
    html_path = RAW / f"{package_id}.html"
    missing_path = RAW / f"{package_id}.missing"
    if html_path.exists():
        return "cached"
    if missing_path.exists():
        return "cached-missing"
    url = f"{BASE}/en/reports/{package_id}/latest/"
    for _ in range(3):  # follow at most a couple of redirects, each one rate-limited
        resp = polite_get(url)
        if resp.status_code in (301, 302) and "location" in resp.headers:
            url = requests.compat.urljoin(url, resp.headers["location"])
            continue
        break
    if resp.status_code == 404:
        missing_path.write_text(f"404 at {datetime.now(UTC).isoformat()}\n")
        return "missing"
    resp.raise_for_status()
    html_path.write_text(strip_certificate(resp.text))
    return "fetched"


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    with (ROOT / "data" / "app_list.csv").open() as f:
        packages = [r["package_id"] for r in csv.DictReader(f)]
    fetch_catalogue()
    for i, pid in enumerate(packages, 1):
        status = fetch_report(pid)
        print(f"[{i}/{len(packages)}] {pid}: {status}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
