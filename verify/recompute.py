"""Independent recomputation of the published numbers, straight from data/raw.

Written by the verifier. Imports nothing from pipeline/. Parses the cached Exodus HTML
with regexes (a different method from the pipeline's BeautifulSoup parser), rebuilds the
per-app tables, recomputes the headline numbers and compares them with
web/static/data/claims.json.

Run: uv run python -m verify.recompute     (exit code 1 on any mismatch)
"""

from __future__ import annotations

import csv
import html
import itertools
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "exodus"
CLAIMS = {c["id"]: c for c in json.loads((ROOT / "web/static/data/claims.json").read_text())}
CATS = ["loan", "bank", "payments", "investing", "baseline"]

TRACKER_RX = re.compile(r'href="/en/trackers/(\d+)/">([^<]+)</a>')
PERM_RX = re.compile(r'<span data-toggle="tooltip" data-placement="top" title="([^"]+)">')
BADGE_RX = re.compile(r'badge-\w+ reports">(\d+)</span>\s*<b>(trackers?|permissions?)</b>')
DATE_RX = re.compile(r"Report created on ([A-Z][a-z]+\.? \d+, \d{4})")
VERSION_RX = re.compile(r"Version (.+?) -")


def parse(path: Path) -> dict:
    h = path.read_text()
    # tracker section sits between the trackers anchor and the permissions anchor
    t_start = h.find('id="trackers"')
    p_start = h.find('id="permissions"')
    trackers = {int(i): html.unescape(n).strip() for i, n in TRACKER_RX.findall(h[t_start:p_start])}
    perms = set()
    n_rows = 0
    for full in PERM_RX.findall(h[p_start:]):
        if full.startswith("Protection level"):
            continue
        n_rows += 1
        full = full.replace("android.Manifest.permission.", "android.permission.")
        perms.add(full)
    badges = {}
    for n, kind in BADGE_RX.findall(h):
        badges.setdefault(kind.rstrip("s") + "s", int(n))
    m = DATE_RX.search(h)
    return {
        "trackers": trackers,
        "perms": perms,
        "n_perm_rows": n_rows,
        "badge_trackers": badges.get("trackers"),
        "badge_perms": badges.get("permissions"),
        "created": m.group(1) if m else None,
        "version": (VERSION_RX.search(h) or [None, None])[1],
    }


def boot_ci(x, seed=7, b=1000):
    rng = np.random.default_rng(seed)
    x = np.asarray(x, float)
    meds = np.median(rng.choice(x, (b, len(x)), replace=True), axis=1)
    return float(np.percentile(meds, 2.5)), float(np.percentile(meds, 97.5))


def boot_diff(x, y, seed=7, b=1000):
    rng = np.random.default_rng(seed)
    x, y = np.asarray(x, float), np.asarray(y, float)
    d = np.median(rng.choice(x, (b, len(x))), axis=1) - np.median(
        rng.choice(y, (b, len(y))), axis=1
    )
    return float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))


def main() -> int:
    apps = list(csv.DictReader((ROOT / "data/app_list.csv").open()))
    sens_map = {
        r["permission"]: r["sensitive_group"]
        for r in csv.DictReader((ROOT / "data/curated/sensitive_permissions.csv").open())
    }
    owner = {
        r["tracker_name"]: r["parent_company"]
        for r in csv.DictReader((ROOT / "data/curated/tracker_owner.csv").open())
    }

    rep = {}
    header_mismatch = []
    for a in apps:
        p = RAW / f"{a['package_id']}.html"
        if p.exists():
            r = parse(p)
            r["category"] = a["category"]
            r["name"] = a["app_name"]
            rep[a["package_id"]] = r
            if r["badge_trackers"] != len(r["trackers"]):
                header_mismatch.append(
                    (a["package_id"], "trackers", r["badge_trackers"], len(r["trackers"]))
                )
            if r["badge_perms"] != r["n_perm_rows"]:
                header_mismatch.append(
                    (a["package_id"], "perms", r["badge_perms"], len(r["perms"]))
                )

    out: dict[str, object] = {}
    notes: list[str] = []
    out["apps_in_list"] = len(apps)
    out["apps_with_report"] = len(rep)
    out["apps_without_report"] = len(apps) - len(rep)
    for c in CATS:
        out[f"n_{c}"] = sum(r["category"] == c for r in rep.values())

    all_t = set()
    for r in rep.values():
        all_t |= set(r["trackers"])
    out["distinct_trackers"] = len(all_t)
    out["total_tracker_hits"] = sum(len(r["trackers"]) for r in rep.values())

    tc = {pid: len(r["trackers"]) for pid, r in rep.items()}

    def groups(r):
        g = set()
        for full in r["perms"]:
            if full.startswith("android.permission."):
                short = full.rsplit(".", 1)[1]
                if short in sens_map:
                    g.add(sens_map[short])
        return g

    def groups_by_short(r):  # what you get if you match on the short name only
        return {
            sens_map[f.rsplit(".", 1)[1]] for f in r["perms"] if f.rsplit(".", 1)[1] in sens_map
        }

    sg = {pid: len(groups(r)) for pid, r in rep.items()}
    sg_short = {pid: len(groups_by_short(r)) for pid, r in rep.items()}
    diff_short = {pid for pid in rep if sg[pid] != sg_short[pid]}
    if diff_short:
        notes.append(f"short-name vs full-name sensitive mapping differs for {sorted(diff_short)}")

    by_cat = {c: [pid for pid, r in rep.items() if r["category"] == c] for c in CATS}
    for metric, vals in (("trackers", tc), ("sensgroups", sg)):
        for c in CATS:
            xs = [vals[p] for p in by_cat[c]]
            out[f"median_{metric}_{c}"] = median(xs)
            out[f"max_{metric}_{c}"] = max(xs)
            lo, hi = boot_ci(xs)
            out[f"ci_low_{metric}_{c}"] = lo
            out[f"ci_high_{metric}_{c}"] = hi
        for c in CATS[1:]:
            xs = [vals[p] for p in by_cat["loan"]]
            ys = [vals[p] for p in by_cat[c]]
            out[f"diff_{metric}_loan_{c}"] = median(xs) - median(ys)
            lo, hi = boot_diff(xs, ys)
            out[f"diff_{metric}_loan_{c}_ci_low"] = lo
            out[f"diff_{metric}_loan_{c}_ci_high"] = hi

    mx = max(tc.values())
    out["max_trackers"] = mx
    out["max_trackers_app"] = [rep[p]["name"] for p in tc if tc[p] == mx]
    out["apps_zero_trackers"] = sum(v == 0 for v in tc.values())

    # owners
    unmapped = sorted({n for r in rep.values() for n in r["trackers"].values()} - set(owner))
    if unmapped:
        notes.append(f"trackers with no owner row: {unmapped}")
    unused = sorted(set(owner) - {n for r in rep.values() for n in r["trackers"].values()})
    if unused:
        notes.append(f"owner rows for trackers not in data: {unused}")
    own_apps = defaultdict(set)
    for pid, r in rep.items():
        for n in r["trackers"].values():
            own_apps[owner.get(n, f"UNMAPPED:{n}")].add(pid)
    ranked = sorted(own_apps.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    out["n_owners"] = len(own_apps)
    for i, (co, s) in enumerate(ranked[:6], 1):
        out[f"owner{i}_name"] = co
        out[f"owner{i}_apps"] = len(s)
        out[f"owner{i}_share"] = len(s) / len(rep)
        for c in CATS:
            out[f"owner{i}_apps_{c}"] = sum(rep[p]["category"] == c for p in s)
    ties = [(co, len(s)) for co, s in ranked[:8]]
    notes.append(f"owner ranking top 8: {ties}")

    # permissions by category
    for c in CATS:
        cnt = Counter()
        for p in by_cat[c]:
            cnt.update(groups(rep[p]))
        for g in sorted(set(sens_map.values())):
            key = g.lower().replace(" & ", "_").replace("-", "_").replace(" ", "_")
            out[f"permn_{key}_{c}"] = cnt[g]

    # twins
    sets = {p: frozenset(r["trackers"]) for p, r in rep.items()}
    edges = []
    best_loan = 0.0
    for a, b in itertools.combinations(sorted(sets), 2):
        u = sets[a] | sets[b]
        j = len(sets[a] & sets[b]) / len(u) if u else 0.0
        if rep[a]["category"] == rep[b]["category"] == "loan":
            best_loan = max(best_loan, j)
        if j >= 0.9 and len(sets[a]) >= 5 and len(sets[b]) >= 5:
            edges.append((a, b))
    comp: dict[str, set] = {}
    for a, b in edges:
        s = comp.get(a, {a}) | comp.get(b, {b})
        for x in s:
            comp[x] = s
    twin_groups = {frozenset(s) for s in comp.values()}
    out["twin_groups"] = len(twin_groups)
    out["twin_apps"] = sum(len(g) for g in twin_groups)
    out["max_jaccard_loan_pairs"] = round(best_loan, 3)
    if twin_groups:
        g = sorted(twin_groups, key=len, reverse=True)[0]
        out["twin1_size"] = len(g)
        out["twin1_names"] = ", ".join(
            sorted(re.split(r":| - ", rep[p]["name"])[0].strip() for p in g)
        )
        out["twin1_shared"] = len(frozenset.intersection(*[sets[p] for p in g]))
        devs = {a["developer"] for a in apps if a["package_id"] in g}
        out["twin1_developers"] = len(devs)
    pair = Counter()
    for r in rep.values():
        names = sorted(set(r["trackers"].values()))
        pair.update(itertools.combinations(names, 2))
    (p1, p2), pc = pair.most_common(1)[0]
    out["top_pair"] = f"{p1} + {p2}"
    out["top_pair_apps"] = pc
    out["top_pair_runner_up"] = pair.most_common(3)

    from datetime import datetime

    def iso(d):
        d = d.replace("Sept.", "Sep.").replace(".", "")
        for fmt in ("%b %d, %Y", "%B %d, %Y"):
            try:
                return datetime.strptime(d, fmt).date()
            except ValueError:
                pass
        raise ValueError(d)

    dates = {p: iso(r["created"]) for p, r in rep.items()}
    out["report_date_min"] = min(dates.values()).isoformat()
    out["report_date_max"] = max(dates.values()).isoformat()
    for c in CATS:
        ds = sorted(dates[p].toordinal() for p in by_cat[c])
        n = len(ds)
        mid = ds[n // 2] if n % 2 else (ds[n // 2 - 1] + ds[n // 2]) // 2
        out[f"median_report_date_{c}"] = datetime.fromordinal(mid).date().isoformat()

    # ---------------- compare ----------------
    exact_ok, exact_bad, ci_rows = [], [], []
    for k, v in out.items():
        if k not in CLAIMS:
            continue
        pub = CLAIMS[k]["value"]
        if (
            k.startswith(("ci_", "diff_"))
            and k.endswith(("_ci_low", "_ci_high"))
            or k.startswith("ci_")
        ):
            ci_rows.append((k, pub, round(v, 3)))
            continue
        if isinstance(v, list):
            ok = any(str(pub) == x for x in v) or str(pub) in ", ".join(v) or ", ".join(v) == pub
            ok = ok or sorted(str(pub).split(", ")) == sorted(v)
        elif isinstance(v, float) and isinstance(pub, (int, float)):
            ok = abs(v - pub) < 0.005 + 1e-9 if "share" in k else abs(v - pub) < 1e-9
        else:
            ok = v == pub
        (exact_ok if ok else exact_bad).append((k, pub, v))

    print(f"apps with report: {len(rep)}; header-count mismatches: {header_mismatch or 'none'}")
    print(f"\nexact matches: {len(exact_ok)}")
    for k, pub, v in exact_ok:
        print(f"  OK   {k}: published={pub!r} recomputed={v!r}")
    print(f"\nMISMATCHES: {len(exact_bad)}")
    for k, pub, v in exact_bad:
        print(f"  BAD  {k}: published={pub!r} recomputed={v!r}")
    print("\nbootstrap intervals (different seed/implementation, so only approximate):")
    for k, pub, v in ci_rows:
        flag = "" if abs(float(pub) - v) <= 1.0 else "   <-- differs by >1"
        print(f"  {k}: published={pub} verifier={v}{flag}")
    print("\nnotes:")
    for n in notes:
        print("  -", n)
    print("  - top 3 tracker pairs:", out["top_pair_runner_up"])
    print("  - report created dates by category:")
    for c in CATS:
        print(f"      {c}: {sorted(rep[p]['created'] for p in by_cat[c])}")
    not_in_claims = sorted(k for k in out if k not in CLAIMS)
    print("  - recomputed but not a claim id:", not_in_claims)
    (ROOT / "verify/out").mkdir(exist_ok=True)
    (ROOT / "verify/out/recomputed.json").write_text(json.dumps(out, indent=1, default=str))
    return 1 if exact_bad or header_mismatch else 0


if __name__ == "__main__":
    sys.exit(main())
