"""Per-app metrics, category medians with bootstrap CIs, owner shares, permission prevalence.

Outputs (data/processed/): app_metrics.parquet, category_stats.json, owner_share.json,
permission_prevalence.json. The site files are written by pipeline.analysis.claims.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
CATEGORIES = ["loan", "bank", "payments", "investing", "baseline"]
SENSITIVE_GROUPS = [
    "Contacts", "SMS", "Call log", "Precise location", "Camera", "Microphone",
    "Storage & media", "Installed-apps list", "Phone state",
]  # fmt: skip
N_BOOT = 1000
CI_LEVEL = 0.95
_TAIL = round((1 - CI_LEVEL) / 2 * 100, 6)  # 2.5 percentile on each side
SEED = 42
SMALL_N = 30  # groups below this n are flagged as small samples on the site


def bootstrap_median_ci(values: np.ndarray, n_boot: int = N_BOOT, seed: int = SEED):
    """Percentile bootstrap 95% CI for the median."""
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(values), size=(n_boot, len(values)))
    meds = np.median(values[idx], axis=1)
    return float(np.percentile(meds, _TAIL)), float(np.percentile(meds, 100 - _TAIL))


def bootstrap_median_diff_ci(a: np.ndarray, b: np.ndarray, n_boot: int = N_BOOT, seed: int = SEED):
    """95% CI for median(a) - median(b), resampling each group independently."""
    rng = np.random.default_rng(seed)
    ia = rng.integers(0, len(a), size=(n_boot, len(a)))
    ib = rng.integers(0, len(b), size=(n_boot, len(b)))
    diffs = np.median(a[ia], axis=1) - np.median(b[ib], axis=1)
    return float(np.percentile(diffs, _TAIL)), float(np.percentile(diffs, 100 - _TAIL))


def app_metrics() -> pl.DataFrame:
    apps = pl.read_csv(ROOT / "data" / "app_list.csv")
    rep = pl.read_parquet(PROC / "reports.parquet")
    perm = pl.read_parquet(PROC / "app_permissions.parquet")
    sens = (
        perm.filter("is_sensitive")
        .group_by("package_id")
        .agg(
            pl.col("sensitive_group").n_unique().alias("sensitive_group_count"),
            pl.col("short_name").n_unique().alias("sensitive_permission_count"),
        )
    )
    out = (
        apps.select("package_id", "app_name", "category", "developer", "installs_bucket")
        .join(rep.drop("category"), on="package_id", how="left")
        .join(sens, on="package_id", how="left")
        .with_columns(
            pl.when("has_report").then(pl.col("sensitive_group_count").fill_null(0)),
            pl.when("has_report").then(pl.col("sensitive_permission_count").fill_null(0)),
        )
        .rename({"n_trackers": "tracker_count"})
    )
    return out


def category_stats(m: pl.DataFrame) -> dict:
    stats = {}
    for metric in ("tracker_count", "sensitive_group_count"):
        stats[metric] = {}
        for cat in CATEGORIES:
            v = m.filter(pl.col("category") == cat, pl.col("has_report"))[metric].to_numpy()
            lo, hi = bootstrap_median_ci(v.astype(float))
            stats[metric][cat] = {
                "n": int(len(v)),
                "median": float(np.median(v)),
                "ci_low": lo,
                "ci_high": hi,
                "min": int(v.min()),
                "max": int(v.max()),
            }
        loan = m.filter(pl.col("category") == "loan", pl.col("has_report"))[metric].to_numpy()
        stats[metric]["loan_minus"] = {}
        for cat in CATEGORIES[1:]:
            other = m.filter(pl.col("category") == cat, pl.col("has_report"))[metric].to_numpy()
            lo, hi = bootstrap_median_diff_ci(loan.astype(float), other.astype(float))
            stats[metric]["loan_minus"][cat] = {
                "diff": float(np.median(loan) - np.median(other)),
                "ci_low": lo,
                "ci_high": hi,
                "excludes_zero": bool(lo > 0 or hi < 0),
            }
    return stats


def owner_share(m: pl.DataFrame) -> list[dict]:
    tr = pl.read_parquet(PROC / "app_trackers.parquet")
    owners = pl.read_csv(ROOT / "data" / "curated" / "tracker_owner.csv")
    unmapped = set(tr["tracker_name"]) - set(owners["tracker_name"])
    if unmapped:
        raise ValueError(f"trackers missing from tracker_owner.csv: {sorted(unmapped)}")
    unused = set(owners["tracker_name"]) - set(tr["tracker_name"])
    if unused:
        raise ValueError(f"tracker_owner.csv rows for trackers not in the data: {sorted(unused)}")
    with_report = m.filter("has_report").select("package_id", "category")
    n_total = with_report.height
    n_cat = dict(with_report.group_by("category").len().iter_rows())
    j = (
        tr.join(owners, on="tracker_name")
        .join(with_report, on="package_id")
        .select("package_id", "category", "parent_company", "country")
        .unique()
    )
    rows = []
    for (company, country), g in j.group_by(["parent_company", "country"]):
        by_cat = dict(g.group_by("category").len().iter_rows())
        rows.append(
            {
                "parent_company": company,
                "country": country,
                "apps": g.height,
                "n": n_total,
                "share": g.height / n_total,
                "by_category": {
                    c: {
                        "apps": by_cat.get(c, 0),
                        "n": n_cat[c],
                        "share": by_cat.get(c, 0) / n_cat[c],
                    }
                    for c in CATEGORIES
                },
            }
        )
    return sorted(rows, key=lambda r: (-r["apps"], r["parent_company"]))


def permission_prevalence(m: pl.DataFrame) -> list[dict]:
    perm = pl.read_parquet(PROC / "app_permissions.parquet").filter("is_sensitive")
    with_report = m.filter("has_report").select("package_id", "category")
    n_cat = dict(with_report.group_by("category").len().iter_rows())
    j = (
        perm.join(with_report, on="package_id")
        .select("package_id", "category", "sensitive_group")
        .unique()
    )
    grouped = j.group_by(["category", "sensitive_group"]).len()
    counts = {(c, g): k for c, g, k in grouped.iter_rows()}
    return [
        {
            "sensitive_group": g,
            "category": c,
            "apps": counts.get((c, g), 0),
            "n": n_cat[c],
            "share": counts.get((c, g), 0) / n_cat[c],
        }
        for g in SENSITIVE_GROUPS
        for c in CATEGORIES
    ]


def main() -> None:
    m = app_metrics()
    m.write_parquet(PROC / "app_metrics.parquet")
    (PROC / "category_stats.json").write_text(json.dumps(category_stats(m), indent=1))
    (PROC / "owner_share.json").write_text(json.dumps(owner_share(m), indent=1))
    (PROC / "permission_prevalence.json").write_text(json.dumps(permission_prevalence(m), indent=1))
    print(json.dumps(category_stats(m)["tracker_count"], indent=1))


if __name__ == "__main__":
    main()
