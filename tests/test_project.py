"""Focused checks for source coverage, calculations, SQL, and the actual dashboard."""
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.analyze import connect, run_queries
from src.download import ROOT
from src.prepare import clean_records


@pytest.fixture(scope="module")
def fact():
    return pd.read_parquet(ROOT / "data/processed/requests.parquet")


@pytest.fixture(scope="module")
def results():
    with connect() as con:
        return run_queries(con)


def test_raw_capture_and_source_coverage(fact):
    manifest = json.loads((ROOT / "data/source/capture_manifest.json").read_text())
    assert manifest["complete"]
    assert manifest["source_counts_before"] == manifest["source_counts_after"]
    assert len(fact) == manifest["downloaded_rows"]
    actual = fact.groupby(["complaint_type", "agency", "created_year"]).size().to_dict()
    expected = {(r["complaint_type"], r["agency"], int(r["year"])): int(r["requests"])
                for r in manifest["source_counts_after"]}
    assert actual == expected
    # Git intentionally excludes raw pages; verify their hashes when available.
    for page in manifest["pages"]:
        path = ROOT / "data/raw" / page["file"]
        if path.exists():
            assert hashlib.sha256(gzip.decompress(path.read_bytes())).hexdigest() == page["payload_sha256"]


def test_unique_ids_and_essential_fields(fact):
    assert fact.unique_key.is_unique
    assert not fact[["unique_key", "created_date", "agency", "complaint_type"]].isna().any().any()
    assert fact.created_date.ge("2024-01-01").all()
    assert fact.created_date.lt("2026-01-01").all()


def test_dates_and_independent_duration_calculation(fact):
    usable = fact[fact.valid_duration]
    expected = (usable.closed_utc - usable.created_utc).dt.total_seconds() / 86400
    np.testing.assert_allclose(usable.closure_days, expected, rtol=0, atol=1e-10)
    assert usable.closure_days.ge(0).all()
    assert usable.closed_utc.le(usable.snapshot_utc).all()
    assert fact.loc[~fact.valid_duration, "closure_days"].isna().all()
    assert not fact.loc[fact.negative_duration | fact.future_closure, "valid_duration"].any()
    aged = fact[fact.open_age_days.notna()]
    age = (aged.snapshot_utc - aged.created_utc).dt.total_seconds() / 86400
    np.testing.assert_allclose(aged.open_age_days, age, rtol=0, atol=1e-10)


def test_cleaning_edge_cases():
    # Synthetic fixtures test edge cases ONLY; no fixture enters business findings.
    base = dict(agency="DPR", complaint_type="Dead/Dying Tree", status="Closed",
                created_date="2024-01-01T12:00:00", closed_date="2024-01-02T12:00:00")
    rows = [dict(base, unique_key="1", resolution_action_updated_date="2024-01-02"),
            dict(base, unique_key="1", closed_date="2024-01-03T12:00:00", resolution_action_updated_date="2024-01-03"),
            dict(base, unique_key="2", closed_date="2023-12-31T12:00:00"),
            dict(base, unique_key="3", closed_date=None),
            dict(base, unique_key="4", created_date="2024-03-10T01:30:00", closed_date="2024-03-10T03:30:00"),
            dict(base, unique_key="5", created_date="2024-11-03T01:30:00", closed_date="2024-11-03T03:30:00"),
            dict(base, unique_key="6", created_date="broken"),
            dict(base, unique_key="7", status="Canceled"),
            dict(base, unique_key="8", status="Mystery"),
            dict(base, unique_key="9", status="Pending", closed_date=None),
            dict(base, unique_key="10", status="Pending"),
            dict(base, unique_key="11", closed_date="2028-01-01T00:00:00")]
    clean, quarantined, quality = clean_records(pd.DataFrame(rows), "2026-11-18T00:00:00Z")
    d = clean.set_index("unique_key")
    assert quality["duplicate_rows_removed"] == 1 and len(quarantined) == 1
    assert d.loc["1", "closure_days"] == 2
    assert d.loc["2", "negative_duration"] and pd.isna(d.loc["2", "closure_days"])
    assert d.loc["3", "is_closed"] and not d.loc["3", "valid_duration"]
    assert d.loc["4", "closure_days"] == pytest.approx(1 / 24)  # DST spring-forward
    assert d.loc["5", "timestamp_uncertain"] and not d.loc["5", "valid_duration"]
    assert d.loc["7", "status_group"] == "Canceled" and not d.loc["7", "is_open"]
    assert d.loc["8", "status_group"] == "Unknown" and not d.loc["8", "is_open"]
    assert d.loc["9", "is_open"] and d.loc["9", "eligible_30d"]
    assert d.loc["10", "open_with_close_date"] and not d.loc["10", "eligible_30d"]
    assert d.loc["11", "future_closure"] and not d.loc["11", "valid_duration"]


def test_sql_aggregation_and_metric_reconciliation(fact, results):
    k = results["01_overview"].iloc[0]
    assert k.total_requests == len(fact)
    assert k.closed_requests == fact.is_closed.sum()
    assert k.open_requests == fact.is_open.sum()
    assert k.median_closure_days == pytest.approx(fact.closure_days.median())
    assert k.p90_closure_days == pytest.approx(fact.closure_days.quantile(.9))
    assert k.closed_30d_pct == pytest.approx(100 * fact.closed_within_30d.sum() / fact.eligible_30d.sum())
    for table in ["02_monthly_trends", "03_agency_category", "05_borough_comparison", "07_year_comparison"]:
        assert results[table].requests.sum() == len(fact)
    assert results["04_backlog_aging"].open_requests.sum() == fact.is_open.sum()
    assert results["10_closure_distribution"].requests.sum() == fact.valid_duration.sum()
    for name in ["03_agency_category", "05_borough_comparison"]:
        assert results[name].workload_share_pct.sum() == pytest.approx(100)


def test_calendar_comparisons_and_geographic_thresholds(results):
    m = results["02_monthly_trends"].set_index("month")
    assert len(m) == 24
    for month, row in m.iterrows():
        prior = month - pd.DateOffset(years=1)
        if prior in m.index:
            assert row.yoy_pct == pytest.approx(100 * (row.requests / m.loc[prior, "requests"] - 1))
        else:
            assert pd.isna(row.yoy_pct)
    z = results["06_geographic_persistence"]
    assert z.requests.ge(100).all() and z.active_months.ge(6).all()
    assert z.months_with_5plus.le(z.active_months).all()
    assert results["11_map_grid"].requests.ge(10).all()


def test_filtered_sql_and_empty_selection(fact):
    with connect(start="2025-01-01", end="2026-01-01", categories=["Rodent"], boroughs=["BRONX"]) as con:
        r = run_queries(con)
    expected = fact[(fact.created_year == 2025) & (fact.complaint_type == "Rodent") & (fact.borough == "BRONX")]
    assert r["01_overview"].iloc[0].total_requests == len(expected)
    assert r["01_overview"].iloc[0].median_closure_days == pytest.approx(expected.closure_days.median())
    assert len(r["02_monthly_trends"]) == 12
    with connect(categories=[]) as con:
        empty = run_queries(con)
    assert empty["01_overview"].iloc[0].total_requests == 0


def test_dashboard_pages_filters_and_visible_metrics(fact):
    app = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=90).run()
    assert not app.exception
    assert app.metric[0].value == f"{len(fact):,}"
    assert app.metric[3].value == f"{int(fact.is_open.sum()):,}"
    app.sidebar.multiselect(key="agencies").set_value(["DPR"]).run()
    assert not app.exception
    assert app.metric[0].value == f"{int(fact.agency.eq('DPR').sum()):,}"
    app.sidebar.multiselect(key="agencies").set_value(sorted(fact.agency.unique())).run()
    app.sidebar.multiselect(key="categories").set_value(["Rodent"]).run()
    assert not app.exception
    assert app.metric[0].value == f"{int(fact.complaint_type.eq('Rodent').sum()):,}"
    app.sidebar.multiselect(key="boroughs").set_value(["BRONX"]).run()
    app.sidebar.select_slider(key="period").set_value(("2025-01", "2025-12")).run()
    selected = fact[(fact.complaint_type == "Rodent") & (fact.borough == "BRONX") & (fact.created_year == 2025)]
    assert not app.exception
    assert app.metric[0].value == f"{len(selected):,}"
    assert app.metric[3].value == f"{int(selected.is_open.sum()):,}"
    for page in ["Agency Performance", "Geographic Investigation", "Operational Priorities"]:
        app.sidebar.radio(key="page").set_value(page).run()
        assert not app.exception, f"Dashboard page failed: {page}"
        if page == "Geographic Investigation":
            app.toggle(key="map_tiles").set_value(True).run()
            assert not app.exception  # Tests map construction, not external tile delivery.
            app.toggle(key="map_tiles").set_value(False).run()
        if page == "Operational Priorities":
            assert any("Reconcile the aging tree-service queue" in m.value for m in app.markdown)
            assert any("13,431" in m.value for m in app.markdown)
            assert any("full 2024–2025 cohort" in info.value for info in app.sidebar.info)
    app.sidebar.radio(key="page").set_value("Executive Overview").run()
    app.sidebar.multiselect(key="agencies").set_value([]).run()
    assert not app.exception and len(app.info) >= 1


def test_sql_cli_rebuild_and_saved_exports(results):
    for name, expected in results.items():
        actual = pd.read_csv(ROOT / "data/marts" / f"{name}.csv", dtype={"zip_code": str})
        assert actual.shape == expected.shape
        for column in expected.select_dtypes(include="number").columns:
            np.testing.assert_allclose(actual[column].to_numpy(dtype=float, na_value=np.nan),
                                       expected[column].to_numpy(dtype=float, na_value=np.nan),
                                       rtol=1e-10, equal_nan=True)
