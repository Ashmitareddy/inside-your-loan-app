"""Parse cached Exodus report pages into tidy, validated tables.

Inputs : data/app_list.csv, data/raw/exodus/*.html|*.missing, data/raw/exodus/_trackers.json,
         data/interim/android_protection_levels.csv, data/curated/sensitive_permissions.csv
Outputs: data/processed/reports.parquet, app_trackers.parquet, app_permissions.parquet,
         data/processed/cleaning_log.json (row counts at each step)
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

import pandera.polars as pa
import polars as pl
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "exodus"
OUT = ROOT / "data" / "processed"

CATEGORIES = ["loan", "bank", "payments", "investing", "baseline"]


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s).strip()


def normalise_permission(full: str) -> str:
    """Exodus sometimes prints `android.Manifest.permission.X`.

    Android's own name is `android.permission.X`.
    """
    full = full.strip()
    return re.sub(r"^android\.Manifest\.permission\.", "android.permission.", full)


def parse_report_date(text: str) -> str:
    """'Report created on Nov. 22, 2026, 6:44 a.m.' -> '2026-11-22'.

    Date only: the page does not state a time zone.
    """
    m = re.search(r"Report created on ([A-Z][a-z]+)\.? (\d{1,2}), (\d{4})", text)
    if not m:
        raise ValueError("no report date found")
    month = m.group(1)[:3]
    return datetime.strptime(f"{month} {m.group(2)} {m.group(3)}", "%b %d %Y").date().isoformat()


def parse_report(html: str, package_id: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    text = re.sub(r"\s+", " ", soup.get_text(" "))
    version = re.search(r"Version (.+?) - see other versions", text)
    source = re.search(r"Source: (Google Play|F-Droid)", text)

    trackers = []
    tr_anchor = soup.find("a", id="trackers")
    perm_anchor = soup.find("a", id="permissions")
    # trackers listed between the two anchors
    for a in tr_anchor.find_all_next("a", href=re.compile(r"^/en/trackers/\d+/$")):
        if perm_anchor in a.find_all_previous("a", id="permissions"):
            break
        badges_p = a.find_parent("p").find_next_sibling("p")
        cats = [nfkc(b.get_text()) for b in badges_p.find_all("span", class_="badge")]
        trackers.append(
            {
                "tracker_id": int(re.search(r"/trackers/(\d+)/", a["href"]).group(1)),
                "tracker_name_raw": a.get_text().strip(),
                "tracker_name": nfkc(a.get_text()),
                "tracker_categories": "|".join(sorted(cats)),
            }
        )

    permissions = []
    for p in perm_anchor.find_all_next("p", class_="text-truncate"):
        span = p.find("span", title=re.compile(r"\."))
        if span is None:
            continue
        permissions.append({"permission_raw": span["title"]})

    claimed = re.search(r"(\d+)\s*trackers\s*(\d+)\s*permissions", text)
    return {
        "package_id": package_id,
        "app_version": nfkc(version.group(1)) if version else None,
        "report_date": parse_report_date(text),
        "source": source.group(1) if source else None,
        "claimed_trackers": int(claimed.group(1)) if claimed else None,
        "claimed_permissions": int(claimed.group(2)) if claimed else None,
        "trackers": trackers,
        "permissions": permissions,
    }


# ---------- schemas ----------
REPORTS = pa.DataFrameSchema(
    {
        "package_id": pa.Column(str, unique=True),
        "category": pa.Column(str, pa.Check.isin(CATEGORIES)),
        "has_report": pa.Column(bool),
        "app_version": pa.Column(str, nullable=True),
        "report_date": pa.Column(str, pa.Check.str_matches(r"^\d{4}-\d{2}-\d{2}$"), nullable=True),
        "source": pa.Column(str, nullable=True),
        "n_trackers": pa.Column(pl.Int64, pa.Check.ge(0), nullable=True),
        "n_permissions": pa.Column(pl.Int64, pa.Check.ge(0), nullable=True),
    }
)
APP_TRACKERS = pa.DataFrameSchema(
    {
        "package_id": pa.Column(str),
        "tracker_id": pa.Column(pl.Int64, pa.Check.gt(0)),
        "tracker_name": pa.Column(str, pa.Check.str_length(min_value=1)),
        "tracker_name_raw": pa.Column(str),
        "tracker_categories": pa.Column(str),
    },
    unique=["package_id", "tracker_id"],
)
APP_PERMISSIONS = pa.DataFrameSchema(
    {
        "package_id": pa.Column(str),
        "permission": pa.Column(str, pa.Check.str_contains(r"\.")),
        "short_name": pa.Column(str),
        "protection_level": pa.Column(str),
        "is_sensitive": pa.Column(bool),
        "sensitive_group": pa.Column(str, nullable=True),
    },
    unique=["package_id", "permission"],
)


def build(app_list: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, dict]:
    levels = dict(pl.read_csv(ROOT / "data/interim/android_protection_levels.csv").iter_rows())
    sensitive = dict(pl.read_csv(ROOT / "data/curated/sensitive_permissions.csv").iter_rows())
    log: dict = {"apps_in_list": app_list.height}

    reports, tr_rows, perm_rows = [], [], []
    for pid, cat in app_list.select("package_id", "category").iter_rows():
        html_path = RAW / f"{pid}.html"
        if not html_path.exists():
            if not (RAW / f"{pid}.missing").exists():
                raise FileNotFoundError(
                    f"{pid}: neither fetched nor marked missing; run `make fetch`"
                )
            reports.append({"package_id": pid, "category": cat, "has_report": False})
            continue
        r = parse_report(html_path.read_text(), pid)
        tr_rows += [{"package_id": pid, **t} for t in r.pop("trackers")]
        perm_rows += [{"package_id": pid, **p} for p in r.pop("permissions")]
        reports.append({**r, "category": cat, "has_report": True})

    log["apps_with_report"] = sum(r["has_report"] for r in reports)
    log["apps_without_report"] = [r["package_id"] for r in reports if not r["has_report"]]

    # trackers: de-duplicate on (package_id, tracker_id)
    tr = pl.DataFrame(tr_rows, schema_overrides={"tracker_id": pl.Int64})
    log["tracker_rows_parsed"] = tr.height
    tr = tr.unique(["package_id", "tracker_id"], maintain_order=True)
    log["tracker_rows_after_dedup"] = tr.height

    # permissions: normalise name, de-duplicate on (package_id, permission)
    perm = pl.DataFrame(perm_rows).with_columns(
        pl.col("permission_raw")
        .map_elements(normalise_permission, return_dtype=pl.String)
        .alias("permission")
    )
    log["permission_rows_parsed"] = perm.height
    perm = perm.unique(["package_id", "permission"], maintain_order=True)
    log["permission_rows_after_dedup"] = perm.height
    is_android = pl.col("permission").str.starts_with("android.permission.")
    short = pl.col("permission").str.split(".").list.last()
    perm = (
        perm.with_columns(short_name=short)
        .with_columns(
            protection_level=pl.when(is_android)
            .then(pl.col("short_name").replace_strict(levels, default="not in Android docs"))
            .otherwise(pl.lit("custom (app-defined)")),
            sensitive_group=pl.when(is_android)
            .then(pl.col("short_name").replace_strict(sensitive, default=None))
            .otherwise(None),
        )
        .with_columns(is_sensitive=pl.col("sensitive_group").is_not_null())
    )
    perm = perm.select(
        "package_id", "permission", "short_name", "protection_level", "is_sensitive",
        "sensitive_group",
    )  # fmt: skip

    counts_t = tr.group_by("package_id").len("n_trackers")
    counts_p = perm.group_by("package_id").len("n_permissions")
    rep = (
        pl.DataFrame(reports, infer_schema_length=None)
        .join(counts_t, on="package_id", how="left")
        .join(counts_p, on="package_id", how="left")
    )
    # apps with a report but zero trackers get 0, not null
    rep = rep.with_columns(
        pl.when(pl.col("has_report")).then(pl.col("n_trackers").fill_null(0)).alias("n_trackers"),
        pl.when(pl.col("has_report"))
        .then(pl.col("n_permissions").fill_null(0))
        .alias("n_permissions"),
    )
    mismatch = rep.filter(
        pl.col("has_report")
        & (
            (pl.col("claimed_trackers") != pl.col("n_trackers"))
            | (pl.col("claimed_permissions") < pl.col("n_permissions"))
        )
    )
    if mismatch.height:
        raise ValueError(f"parsed counts disagree with page header:\n{mismatch}")
    rep = rep.drop("claimed_trackers", "claimed_permissions").with_columns(
        pl.col("n_trackers").cast(pl.Int64),
        pl.col("n_permissions").cast(pl.Int64),
    )
    return REPORTS.validate(rep), APP_TRACKERS.validate(tr), APP_PERMISSIONS.validate(perm), log


def main() -> None:
    app_list = pl.read_csv(ROOT / "data" / "app_list.csv")
    rep, tr, perm, log = build(app_list)
    OUT.mkdir(parents=True, exist_ok=True)
    rep.write_parquet(OUT / "reports.parquet")
    tr.write_parquet(OUT / "app_trackers.parquet")
    perm.write_parquet(OUT / "app_permissions.parquet")
    (OUT / "cleaning_log.json").write_text(json.dumps(log, indent=2))
    print(json.dumps(log, indent=2))


if __name__ == "__main__":
    main()
