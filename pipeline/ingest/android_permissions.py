"""Extract Android permission protection levels from the official Manifest.permission page.

Source: https://developer.android.com/reference/android/Manifest.permission
The page is cached in data/raw/android/; delete it to re-fetch. Output:
data/interim/android_protection_levels.csv (permission, protection_level).
"""

from __future__ import annotations

import csv
import html
import re
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
URL = "https://developer.android.com/reference/android/Manifest.permission"
RAW = ROOT / "data" / "raw" / "android" / "manifest_permission.html"
OUT = ROOT / "data" / "interim" / "android_protection_levels.csv"


def parse(page: str) -> dict[str, str]:
    levels: dict[str, str] = {}
    anchors = list(re.finditer(r'<h3 class="api-name" id="([A-Z_0-9]+)"', page))
    for a, nxt in zip(anchors, anchors[1:] + [None], strict=False):
        block = page[a.end() : nxt.start() if nxt else len(page)]
        text = html.unescape(re.sub(r"<[^>]+>", " ", block))
        m = re.search(r"Protection level:\s*([a-zA-Z|]+)", text)
        if m:
            levels[a.group(1)] = m.group(1).split("|")[0]
    return levels


def main() -> None:
    if not RAW.exists():
        RAW.parent.mkdir(parents=True, exist_ok=True)
        RAW.write_text(requests.get(URL, timeout=60).text)
    levels = parse(RAW.read_text())
    if len(levels) < 100:
        raise SystemExit(f"only parsed {len(levels)} permissions; page layout changed?")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["permission", "protection_level"])
        w.writerows(sorted(levels.items()))
    print(f"{len(levels)} permissions -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
