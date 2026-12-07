"""Analyse pages saved by verify/rescrape.py: does /latest/ give the newest report, and does
the report id the site links to (taken from the icon URL) match the real report id?

Run: uv run python -m verify.versions /path/to/tmpdir
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(sys.argv[1])
apps = {a["id"]: a for a in json.loads((ROOT / "web/static/data/apps.json").read_text())}

for vp in sorted(TMP.glob("*.versions.html")):
    pid = vp.name.removesuffix(".versions.html")
    page = vp.read_text()
    rows = re.findall(
        r'/reports/(\d+)/icon".*?href="/en/reports/(\d+)/".*?Version (.+?) - (\w+)', page, re.S
    )
    a = apps[pid]
    rid0 = a["report_id"]
    print(f"\n{pid}: site links report_id={rid0} (v{a['version']}, {a['report_date']})")
    print("  Exodus version list (icon_id, report_id, version, source), newest first:")
    for icon, rid, ver, src in rows[:6]:
        mark = " <- site's id is this entry's ICON id" if int(icon) == a["report_id"] else ""
        mark += " <- site's id is this REPORT" if int(rid) == a["report_id"] else ""
        print(f"    icon={icon} report={rid} v{ver.strip()} {src}{mark}")
    real = any(int(r) == rid0 for _, r, _, _ in rows)
    print(f"  site id appears as a real report id on the list: {real}")
