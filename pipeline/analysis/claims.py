"""Write every number the site shows to web/static/data/claims.json, plus the site's data files.

Each claim: {id, value, unit, n, description, source_file, computed_by}. The copy in
web/src/lib/copy/story.json refers to claims only by id.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from pipeline.analysis import metrics, network
from pipeline.analysis.metrics import CATEGORIES, SENSITIVE_GROUPS
from pipeline.ingest import app_list

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
WEB = ROOT / "web" / "static" / "data"
ME = "pipeline/analysis/claims.py"


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


class Claims:
    def __init__(self):
        self.rows: list[dict] = []

    def add(self, id_, value, unit, n, description, source_file, computed_by=ME):
        if any(r["id"] == id_ for r in self.rows):
            raise ValueError(f"duplicate claim id {id_}")
        if isinstance(value, float):
            value = int(value) if value.is_integer() else round(value, 4)
        self.rows.append(
            {
                "id": id_,
                "value": value,
                "unit": unit,
                "n": n,
                "description": description,
                "source_file": source_file,
                "computed_by": computed_by,
            }
        )


def short_name(app_name: str) -> str:
    return re.split(r"\s*[:\-–|]\s*", app_name)[0].strip()


def main() -> None:
    m = pl.read_parquet(PROC / "app_metrics.parquet")
    tr = pl.read_parquet(PROC / "app_trackers.parquet")
    perm = pl.read_parquet(PROC / "app_permissions.parquet")
    stats = json.loads((PROC / "category_stats.json").read_text())
    owners = json.loads((PROC / "owner_share.json").read_text())
    prev = json.loads((PROC / "permission_prevalence.json").read_text())
    net = json.loads((PROC / "network.json").read_text())
    owner_csv = pl.read_csv(ROOT / "data" / "curated" / "tracker_owner.csv")
    catalogue = json.loads((ROOT / "data/raw/exodus/_trackers.json").read_text())["trackers"]
    rbi = json.loads((ROOT / "data" / "curated" / "rbi_quotes.json").read_text())

    rep = m.filter("has_report")
    n_rep = rep.height
    c = Claims()

    # --- coverage
    c.add("apps_in_list", m.height, "count", None, "Apps selected by rule", "data/app_list.csv")
    c.add("apps_with_report", n_rep, "count", m.height, "Apps with an Exodus report",
          "data/processed/reports.parquet")  # fmt: skip
    c.add("apps_without_report", m.height - n_rep, "count", m.height,
          "Apps with no Exodus report", "data/processed/reports.parquet")  # fmt: skip
    for cat in CATEGORIES:
        c.add(f"n_{cat}", stats["tracker_count"][cat]["n"], "count", None,
              f"{cat} apps with a report", "data/processed/category_stats.json")  # fmt: skip
    dates = rep["report_date"].sort()
    c.add("report_date_min", dates[0], "date", n_rep, "Oldest Exodus report used",
          "data/processed/reports.parquet")  # fmt: skip
    c.add("report_date_max", dates[-1], "date", n_rep, "Newest Exodus report used",
          "data/processed/reports.parquet")  # fmt: skip
    # report age matters: an older report describes an older version of the app
    for cat in CATEGORIES:
        days = rep.filter(pl.col("category") == cat)["report_date"].str.to_date().cast(pl.Int32)
        median_day = date(1970, 1, 1) + timedelta(days=int(days.median()))  # lower-middle day
        c.add(f"median_report_date_{cat}", median_day.isoformat(), "date", days.len(),
              f"Median Exodus report date, {cat} apps",
              "data/processed/reports.parquet")  # fmt: skip
    c.add("access_date", rbi["accessed"], "date", None, "Date sources were accessed",
          "data/curated/rbi_quotes.json")  # fmt: skip

    # --- method constants, so the copy never types a number
    ing, ana = "pipeline/ingest/app_list.py", "pipeline/analysis/"
    method = [
        ("n_finance_terms", len(app_list.FINANCE_TERMS), "count", "Finance search terms",
         ing, "len(FINANCE_TERMS)"),
        ("n_baseline_terms", len(app_list.BASELINE_TERMS), "count", "Non-finance search terms",
         ing, "len(BASELINE_TERMS)"),
        ("min_installs", app_list.MIN_INSTALLS, "installs", "Minimum install bucket",
         ing, "MIN_INSTALLS"),
        ("loan_target", app_list.TARGET["loan"], "count", "Loan apps selected",
         ing, "TARGET['loan']"),
        ("loan_small_draw", app_list.LOAN_SMALL_DRAW, "count",
         "Loan apps drawn from smaller half", ing, "LOAN_SMALL_DRAW"),
        ("n_boot", metrics.N_BOOT, "count", "Bootstrap resamples",
         ana + "metrics.py", "N_BOOT"),
        ("ci_level", metrics.CI_LEVEL, "percent", "Confidence level",
         ana + "metrics.py", "CI_LEVEL"),
        ("twin_jaccard", network.TWIN_JACCARD, "percent", "Jaccard threshold for SDK twins",
         ana + "network.py", "TWIN_JACCARD"),
        ("twin_min_trackers", network.TWIN_MIN_TRACKERS, "count", "Min trackers for SDK twins",
         ana + "network.py", "TWIN_MIN_TRACKERS"),
        ("small_n", metrics.SMALL_N, "count", "Groups below this n are flagged as small samples",
         ana + "metrics.py", "SMALL_N"),
        ("n_sensitive_groups", len(SENSITIVE_GROUPS), "count", "Sensitive permission groups",
         ana + "metrics.py", "len(SENSITIVE_GROUPS)"),
    ]  # fmt: skip
    for id_, v, unit, desc, src, const in method:
        c.add(id_, v, unit, None, desc, src, f"constant {const} in {src}")

    # --- Q1 tracker counts
    distinct = tr.filter(pl.col("package_id").is_in(rep["package_id"].to_list()))
    c.add("distinct_trackers", distinct["tracker_id"].n_unique(), "trackers", n_rep,
          "Distinct tracker signatures found across all apps with a report",
          "data/processed/app_trackers.parquet")  # fmt: skip
    c.add("total_tracker_hits", distinct.height, "count", n_rep,
          "App-tracker pairs (sum of tracker counts)",
          "data/processed/app_trackers.parquet")  # fmt: skip
    for metric, unit, tag in (
        ("tracker_count", "trackers", "trackers"),
        ("sensitive_group_count", "permission groups", "sensgroups"),
    ):
        for cat in CATEGORIES:
            s = stats[metric][cat]
            for k in ("median", "ci_low", "ci_high", "max"):
                c.add(f"{k}_{tag}_{cat}", s[k], unit, s["n"],
                      f"{k} of {metric} among {cat} apps (CI: bootstrap 95%, 1,000 resamples)",
                      "data/processed/category_stats.json",
                      "pipeline/analysis/metrics.py")  # fmt: skip
        for cat, d in stats[metric]["loan_minus"].items():
            c.add(f"diff_{tag}_loan_{cat}", d["diff"], unit, None,
                  f"median {metric}: loan minus {cat}", "data/processed/category_stats.json",
                  "pipeline/analysis/metrics.py")  # fmt: skip
            c.add(f"diff_{tag}_loan_{cat}_ci_low", d["ci_low"], unit, None,
                  f"95% CI low of loan minus {cat}", "data/processed/category_stats.json",
                  "pipeline/analysis/metrics.py")  # fmt: skip
            c.add(f"diff_{tag}_loan_{cat}_ci_high", d["ci_high"], unit, None,
                  f"95% CI high of loan minus {cat}", "data/processed/category_stats.json",
                  "pipeline/analysis/metrics.py")  # fmt: skip
    top = rep.sort(["tracker_count", "app_name"], descending=[True, False]).row(0, named=True)
    c.add("max_trackers_app", short_name(top["app_name"]), "app", None,
          "App with the most tracker signatures", "data/processed/app_metrics.parquet")  # fmt: skip
    c.add("max_trackers", top["tracker_count"], "trackers", None,
          "Most tracker signatures in one app", "data/processed/app_metrics.parquet")  # fmt: skip
    zero = rep.filter(pl.col("tracker_count") == 0).height
    c.add("apps_zero_trackers", zero, "count", n_rep, "Apps with no tracker signatures",
          "data/processed/app_metrics.parquet")  # fmt: skip

    # --- Q2 owners (top 10: every company the owners chart and hook name has claims)
    hits = (
        tr.filter(pl.col("package_id").is_in(rep["package_id"].to_list()))
        .group_by("tracker_name").len()
        .join(owner_csv, on="tracker_name")
        .sort(["len", "tracker_name"], descending=[True, False])
    )  # fmt: skip
    for i, o in enumerate(owners[:10], 1):
        src = hits.filter(pl.col("parent_company") == o["parent_company"])["source_url"][0]
        c.add(f"owner{i}_source", src, "url", None,
              f"Source for owner #{i}: cited page for its most common tracker",
              "data/curated/tracker_owner.csv")  # fmt: skip
        c.add(f"owner{i}_name", o["parent_company"], "company", None,
              f"Parent company ranked #{i} by apps containing its code",
              "data/processed/owner_share.json", "pipeline/analysis/metrics.py")  # fmt: skip
        c.add(f"owner{i}_apps", o["apps"], "count", o["n"], f"Apps with code from owner #{i}",
              "data/processed/owner_share.json", "pipeline/analysis/metrics.py")  # fmt: skip
        c.add(f"owner{i}_share", o["share"], "percent", o["n"], f"Share of apps, owner #{i}",
              "data/processed/owner_share.json", "pipeline/analysis/metrics.py")  # fmt: skip
        for cat in CATEGORIES:
            b = o["by_category"][cat]
            c.add(f"owner{i}_apps_{cat}", b["apps"], "count", b["n"],
                  f"Number of {cat} apps with code from owner #{i}",
                  "data/processed/owner_share.json", "pipeline/analysis/metrics.py")  # fmt: skip
            c.add(f"owner{i}_share_{cat}", b["share"], "percent", b["n"],
                  f"Share of {cat} apps with code from owner #{i}",
                  "data/processed/owner_share.json", "pipeline/analysis/metrics.py")  # fmt: skip
    c.add("n_owners", len(owners), "count", None, "Distinct parent companies",
          "data/processed/owner_share.json", "pipeline/analysis/metrics.py")  # fmt: skip

    # --- Q3 permissions
    for p in prev:
        c.add(f"perm_{slug(p['sensitive_group'])}_{p['category']}", p["share"], "percent", p["n"],
              f"Share of {p['category']} apps requesting {p['sensitive_group']}",
              "data/processed/permission_prevalence.json",
              "pipeline/analysis/metrics.py")  # fmt: skip
        c.add(f"permn_{slug(p['sensitive_group'])}_{p['category']}", p["apps"], "count", p["n"],
              f"Number of {p['category']} apps requesting {p['sensitive_group']}",
              "data/processed/permission_prevalence.json",
              "pipeline/analysis/metrics.py")  # fmt: skip

    # --- Q4 twins
    twins = net["twins"]
    c.add("twin_groups", len(twins), "count", n_rep, "Groups of SDK twins",
          "data/processed/network.json", "pipeline/analysis/network.py")  # fmt: skip
    c.add("twin_apps", sum(len(t["apps"]) for t in twins), "count", n_rep,
          "Apps that belong to an SDK-twin group", "data/processed/network.json",
          "pipeline/analysis/network.py")  # fmt: skip
    for i, t in enumerate(twins[:3], 1):
        c.add(f"twin{i}_size", len(t["apps"]), "count", None, f"Apps in twin group {i}",
              "data/processed/network.json", "pipeline/analysis/network.py")  # fmt: skip
        c.add(f"twin{i}_developers", len(t["developers"]), "count", None,
              f"Distinct developers in twin group {i}", "data/processed/network.json",
              "pipeline/analysis/network.py")  # fmt: skip
        c.add(f"twin{i}_shared", len(t["shared_trackers"]), "trackers", None,
              f"Trackers shared by every app in twin group {i}", "data/processed/network.json",
              "pipeline/analysis/network.py")  # fmt: skip
        tcats = dict(tr.select("tracker_name", "tracker_categories").unique().iter_rows())
        n_ads = sum("advertisement" in tcats[x] for x in t["shared_trackers"])
        c.add(f"twin{i}_ads", n_ads, "trackers", None,
              f"Shared trackers in twin group {i} that Exodus classes as advertisement",
              "data/processed/network.json")  # fmt: skip
        c.add(f"twin{i}_names", ", ".join(short_name(x) for x in t["names"]), "apps", None,
              f"Apps in twin group {i}", "data/processed/network.json",
              "pipeline/analysis/network.py")  # fmt: skip
    c.add("max_jaccard_loan_pairs", net["max_jaccard_loan_pairs"], "percent", None,
          "Highest tracker-set overlap (Jaccard) between any two loan apps",
          "data/processed/network.json", "pipeline/analysis/network.py")  # fmt: skip
    if net["top_cooccurring_pairs"]:
        p = net["top_cooccurring_pairs"][0]
        c.add("top_pair", f"{p['a']} + {p['b']}", "pair", None, "Most common tracker pair",
              "data/processed/network.json", "pipeline/analysis/network.py")  # fmt: skip
        c.add("top_pair_apps", p["apps"], "count", n_rep, "Apps containing the top pair",
              "data/processed/network.json", "pipeline/analysis/network.py")  # fmt: skip

    # ---------- site data files ----------
    WEB.mkdir(parents=True, exist_ok=True)
    (WEB / "claims.json").write_text(json.dumps(c.rows, indent=1, ensure_ascii=False))
    # the page bundles only what it renders: id, value, unit (full provenance stays above)
    slim = [{k: r[k] for k in ("id", "value", "unit")} for r in c.rows]
    (WEB / "claims.min.json").write_text(json.dumps(slim, ensure_ascii=False))

    owner_of = {r["tracker_name"]: r for r in owner_csv.iter_rows(named=True)}
    tr_apps = dict(distinct.group_by("tracker_id").len().iter_rows())
    trackers = {}
    tr_info = tr.select("tracker_id", "tracker_name", "tracker_categories")
    for tid, name, cats in tr_info.unique("tracker_id").sort("tracker_id").iter_rows():
        o = owner_of[name]
        trackers[tid] = {
            "id": tid,
            "name": name,
            "owner": o["parent_company"],
            "country": o["country"],
            "categories": [x for x in cats.split("|") if x],
            "apps": tr_apps.get(tid, 0),
            "exodus_has_entry": str(tid) in catalogue,
        }

    sens = perm.filter("is_sensitive")
    apps = []
    for r in m.sort(["category", "app_name"]).iter_rows(named=True):
        pid = r["package_id"]
        apps.append(
            {
                "id": pid,
                "name": r["app_name"],
                "category": r["category"],
                "developer": r["developer"],
                "has_report": r["has_report"],
                "version": r["app_version"],
                "report_date": r["report_date"],
                "tracker_count": r["tracker_count"],
                "sensitive_group_count": r["sensitive_group_count"],
                "trackers": sorted(tr.filter(pl.col("package_id") == pid)["tracker_id"].to_list()),
                "sensitive": sorted(
                    set(sens.filter(pl.col("package_id") == pid)["sensitive_group"].to_list())
                ),
                "sensitive_perms": sorted(
                    sens.filter(pl.col("package_id") == pid)["short_name"].to_list()
                ),
            }
        )
    (WEB / "apps.json").write_text(json.dumps(apps, ensure_ascii=False))
    (WEB / "trackers.json").write_text(json.dumps(trackers, ensure_ascii=False))
    summary = {
        "n_apps_with_report": n_rep,
        "category_stats": {k: {cat: stats[k][cat] for cat in CATEGORIES} for k in stats},
        "owners": owners,
        "permissions": prev,
        "sensitive_groups": SENSITIVE_GROUPS,
        "rbi": {k: v for k, v in rbi.items() if k != "raw_copy"},
    }
    (WEB / "summary.json").write_text(json.dumps(summary, ensure_ascii=False))
    (WEB / "network.json").write_text(
        json.dumps({k: net[k] for k in ("nodes", "links", "twins")}, ensure_ascii=False)
    )
    print(f"{len(c.rows)} claims; wrote {sorted(p.name for p in WEB.iterdir())}")


if __name__ == "__main__":
    main()
