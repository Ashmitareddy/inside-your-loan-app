"""Re-derive data/app_list.csv from the cached Play responses using the rules as written in
PLAN.md ("Selection rules"), without importing pipeline code.

Run: uv run python -m verify.selection
"""

from __future__ import annotations

import csv
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAY = ROOT / "data/raw/play"
FIN = [
    "instant loan",
    "personal loan",
    "loan app",
    "bank",
    "mobile banking",
    "net banking",
    "UPI",
    "UPI payment app",
    "recharge and bill payment",
    "stock trading app",
    "mutual fund app",
    "demat account",
]  # fmt: skip  (PLAN.md / SOURCES.md list)
BASE = ["news", "weather", "calculator", "education app", "file manager"]
LOAN_RX = r"\b(loans?|emi|credit line|cash)\b"
PAY_RX = r"\b(upi|pay|payments?|wallet|recharge|bills?)\b"
INV_RX = r"\b(stocks?|trading|mutual funds?|demat|ipo|invest\w*)\b"

excluded_logged = {
    r["package_id"]: r["reason"]
    for r in csv.DictReader((ROOT / "data/interim/app_list_excluded.csv").open())
}
listed = list(csv.DictReader((ROOT / "data/app_list.csv").open()))


def details(pid):
    p = PLAY / "details" / f"{pid}.json"
    if not p.exists():
        return "nofile"
    d = json.loads(p.read_text())
    return None if "error" in d else d


def category(d):
    if "bank" in (d["developer"] or "").lower():
        return "bank"
    found = []
    for cat, rx in (("loan", LOAN_RX), ("payments", PAY_RX), ("investing", INV_RX)):
        m = re.search(rx, d["title"], re.I)
        if m:
            found.append((m.start(), cat))
    return min(found)[1] if found else None


def pool(terms, finance):
    out, manual = {}, []
    for t in terms:
        hits = json.loads((PLAY / "search" / f"{t.replace(' ', '_')}.json").read_text())
        for rank, h in enumerate(hits):
            pid = h["appId"]
            if pid in out:
                continue
            d = details(pid)
            if d in (None, "nofile"):
                continue
            if (d.get("minInstalls") or 0) < 100_000:
                continue
            if (d["genre"] == "Finance") != finance:
                continue
            if pid in excluded_logged and excluded_logged[pid] != "no category keyword in title":
                manual.append((pid, d["title"], excluded_logged[pid]))
                continue
            out[pid] = {**d, "term": t, "rank": rank}
    return out, manual


def size_key(d):
    return (-d["minInstalls"], d["rank"], d["appId"])


fin, manual_fin = pool(FIN, True)
mine = {}
for cat, n in (("loan", 20), ("bank", 12), ("payments", 10), ("investing", 8)):
    apps = sorted((d for d in fin.values() if category(d) == cat), key=size_key)
    k = 5 if cat == "loan" else 0
    big = apps[: n - k]
    rest = apps[n - k :]
    smaller_half = rest[len(rest) // 2 :] if len(rest) >= 2 * k else rest
    drawn = random.Random(20261207).sample(smaller_half, min(k, len(smaller_half))) if k else []
    for d in big + drawn:
        mine[d["appId"]] = cat
    print(f"{cat}: pool {len(apps)}; picked {len(big)} big + {len(drawn)} drawn")
    if cat == "loan":
        print("   loan pool (size order):", [(d["appId"], d["installs"]) for d in apps])
base, manual_base = pool(BASE, False)
for t in BASE:
    for d in sorted((d for d in base.values() if d["term"] == t), key=size_key)[:2]:
        mine[d["appId"]] = "baseline"

orig = {
    r["package_id"]: r["category"]
    for r in listed
    if not r["selection_reason"].startswith("replacement")
}
print("\nrule-derived:", len(mine), "listed (non-replacement):", len(orig))
print("in mine not listed:", sorted(set(mine) - set(orig)))
print("listed not in mine:", sorted(set(orig) - set(mine)))
print(
    "category differences:",
    [(p, orig[p], mine[p]) for p in orig if p in mine and orig[p] != mine[p]],
)
print("\nmanual exclusions that actually removed an app from a pool:")
for x in manual_fin + manual_base:
    print("  ", x)

# replacements: next largest in same category pool with an Exodus report
raw = ROOT / "data/raw/exodus"
print("\nreplacement check:")
used = set(orig)
for r in listed:
    if not r["selection_reason"].startswith("replacement"):
        continue
    cat = r["category"]
    cands = [
        d
        for d in sorted((d for d in fin.values() if category(d) == cat), key=size_key)
        if d["appId"] not in orig
    ]
    seq = []
    for d in cands:
        st = (
            "html"
            if (raw / f"{d['appId']}.html").exists()
            else "missing"
            if (raw / f"{d['appId']}.missing").exists()
            else "not fetched"
        )
        seq.append((d["appId"], d["installs"], st))
    print(f"  {r['package_id']} ({cat}) {r['selection_reason'][:45]}")
    print("     candidates in order:", seq[:8])
