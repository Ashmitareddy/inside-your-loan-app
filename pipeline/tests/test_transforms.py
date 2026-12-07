"""Tests for the transforms that every published number depends on."""

from pathlib import Path

import numpy as np
import pytest

from pipeline.analysis.metrics import bootstrap_median_ci, bootstrap_median_diff_ci
from pipeline.analysis.network import find_twins, jaccard
from pipeline.clean.parse_reports import normalise_permission, parse_report, parse_report_date
from pipeline.ingest.app_list import classify

FIXTURE = Path(__file__).parent / "fixtures" / "exodus_report_sample.html"


def test_normalise_permission():
    assert (
        normalise_permission("android.Manifest.permission.READ_SMS")
        == "android.permission.READ_SMS"
    )
    assert normalise_permission(" android.permission.CAMERA ") == "android.permission.CAMERA"
    assert normalise_permission("com.app.permission.C2D") == "com.app.permission.C2D"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Report created on Nov. 22, 2026, 6:44 a.m.", "2026-11-22"),
        ("Report created on May 3, 2025, noon", "2025-05-03"),
        ("Report created on Sept. 9, 2024, 1 p.m.", "2024-09-09"),
    ],
)
def test_parse_report_date(text, expected):
    assert parse_report_date(text) == expected


def test_parse_report_counts_match_header():
    r = parse_report(FIXTURE.read_text(), "com.example")
    assert r["source"] == "Google Play"
    assert len(r["trackers"]) == r["claimed_trackers"]
    # header counts raw permission lines, which can include duplicates we later drop
    assert len(r["permissions"]) == r["claimed_permissions"]
    assert all(t["tracker_id"] > 0 for t in r["trackers"])


def test_jaccard_and_twins():
    assert jaccard({1, 2}, {2, 3}) == pytest.approx(1 / 3)
    assert jaccard(set(), set()) == 0.0
    base = set(range(10))
    sets = {
        "a": base,
        "b": base | {10},  # J = 10/11 = 0.909 with a
        "c": base - {0},  # J = 0.9 with a
        "d": {1, 2, 3},  # too small to count
        "e": {1, 2, 3},
    }
    groups, pairs = find_twins(sets)
    assert groups == [["a", "b", "c"]]
    assert all(j >= 0.9 for _, _, j in pairs)


def test_bootstrap_is_seeded_and_brackets_median():
    v = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], dtype=float)
    lo, hi = bootstrap_median_ci(v)
    assert (lo, hi) == bootstrap_median_ci(v)
    assert lo <= np.median(v) <= hi
    dlo, dhi = bootstrap_median_diff_ci(v + 5, v)
    assert dlo <= 5 <= dhi


@pytest.mark.parametrize(
    "title,developer,expected",
    [
        ("KreditBee: Personal Loans, UPI", "Krazybee Services", "loan"),
        ("PhonePe UPI, Personal Loan App", "PhonePe", "payments"),
        ("YONO SBI: Banking, UPI & Pay", "State Bank of India", "bank"),
        ("Groww Stocks, Mutual Fund, IPO", "Billionbrains", "investing"),
        ("Premium Academy", "Some Co", None),  # 'emi' inside a word must not match
    ],
)
def test_classify(title, developer, expected):
    assert classify({"title": title, "developer": developer}) == expected
