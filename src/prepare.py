"""Clean a saved API capture, retain data-quality flags, and build compact Parquet."""
import gzip
import hashlib
import json
from pathlib import Path

import pandas as pd

from src.download import CATEGORIES, ROOT

OPEN_STATUSES = {"OPEN", "ASSIGNED", "PENDING", "IN PROGRESS", "IN-PROGRESS", "STARTED"}
BOROUGHS = {"BRONX", "BROOKLYN", "MANHATTAN", "QUEENS", "STATEN ISLAND"}


def clean_records(raw, snapshot_utc):
    """Return analytical rows, excluded rows, and an explicit quality summary.

    Source timestamps are interpreted as New York local time.
    Ambiguous or nonexistent DST times remain unknown.
    """
    df = raw.copy()
    original_rows = len(df)
    text_columns = ["unique_key", "agency", "agency_name", "complaint_type", "descriptor",
                    "status", "incident_zip", "borough", "community_board"]
    for column in text_columns:
        if column not in df:
            df[column] = pd.NA
        df[column] = df[column].astype("string").str.strip().replace("", pd.NA)
    date_columns = ["created_date", "closed_date", "resolution_action_updated_date"]
    for column in date_columns:
        if column not in df:
            df[column] = pd.NA
        df[column + "_provided"] = df[column].notna() & df[column].ne("")
        df[column] = pd.to_datetime(df[column], format="mixed", errors="coerce")
    # If an ID occurs twice, keep the record with the latest recorded action;
    # ties use closure date, then input order. Report every removed row.
    duplicate_rows = int(df.loc[df.unique_key.notna(), "unique_key"].duplicated().sum())
    df = df.sort_values(["resolution_action_updated_date", "closed_date"],
                        kind="stable", na_position="first")
    df = pd.concat([df[df.unique_key.notna()].drop_duplicates("unique_key", keep="last"),
                    df[df.unique_key.isna()]], ignore_index=True)
    essential_missing = df[["unique_key", "created_date", "agency", "complaint_type"]].isna().any(axis=1)
    outside_scope = (~df.created_date.between(pd.Timestamp("2024-01-01"),
                                             pd.Timestamp("2026-01-01"), inclusive="left") |
                     ~df.complaint_type.isin(CATEGORIES))
    invalid = essential_missing | outside_scope
    quarantine = df[invalid].copy()
    df = df[~invalid].copy()
    snapshot = pd.Timestamp(snapshot_utc).tz_convert("UTC")
    for column in ["created_date", "closed_date"]:
        df[column.replace("_date", "_utc")] = df[column].dt.tz_localize(
            "America/New_York", ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
    df["timestamp_uncertain"] = (df.created_utc.isna() |
                                 (df.closed_date.notna() & df.closed_utc.isna()))
    df["closure_parse_error"] = df.closed_date_provided & df.closed_date.isna()
    df["negative_duration"] = df.closed_utc < df.created_utc
    df["future_closure"] = df.closed_utc > snapshot
    state = df.status.fillna("UNKNOWN").str.upper()
    df["status_group"] = "Unknown"
    df.loc[state.isin(OPEN_STATUSES), "status_group"] = "Open"
    df.loc[state.eq("CLOSED"), "status_group"] = "Closed"
    df.loc[state.isin(["CANCELED", "CANCELLED"]), "status_group"] = "Canceled"
    df["is_closed"] = df.status_group.eq("Closed")
    df["is_open"] = df.status_group.eq("Open")
    df["open_with_close_date"] = df.is_open & df.closed_date_provided
    df["valid_duration"] = (df.is_closed & df.created_utc.notna() & df.closed_utc.notna()
                            & ~df.negative_duration & ~df.future_closure)
    elapsed = (df.closed_utc - df.created_utc).dt.total_seconds() / 86400
    df["closure_days"] = elapsed.where(df.valid_duration)
    age = (snapshot - df.created_utc).dt.total_seconds() / 86400
    df["open_age_days"] = age.where(df.is_open & age.ge(0))
    # An equal 30-day observation window avoids giving older cohorts more time
    # to close. Invalid/unknown outcomes are excluded and shown as a denominator.
    df["eligible_30d"] = (age.ge(30) & (df.is_open | df.valid_duration)
                           & ~df.open_with_close_date)
    df["closed_within_30d"] = df.valid_duration & elapsed.le(30) & df.eligible_30d
    df["created_month"] = df.created_date.dt.to_period("M").dt.to_timestamp()
    df["created_day"] = df.created_date.dt.normalize()
    df["created_year"] = df.created_date.dt.year.astype("int16")
    df["borough"] = df.borough.str.upper().where(df.borough.str.upper().isin(BOROUGHS), "UNKNOWN")
    df["zip_code"] = df.incident_zip.str.extract(r"^(\d{5})(?:-\d{4})?$", expand=False).fillna("UNKNOWN")
    for column in ["latitude", "longitude"]:
        df[column] = pd.to_numeric(df.get(column, pd.Series(index=df.index, dtype=float)), errors="coerce")
    # Bounding box is a plausibility check, not a claim to validate NYC boundaries.
    df["valid_geo"] = df.latitude.between(40.45, 40.95) & df.longitude.between(-74.30, -73.65)
    df.loc[~df.valid_geo, ["latitude", "longitude"]] = float("nan")
    # A 0.005-degree grid is roughly 0.4-0.6 km; never identify individual addresses.
    df["map_lat"] = (df.latitude / .005).round() * .005
    df["map_lon"] = (df.longitude / .005).round() * .005
    df["snapshot_local"] = snapshot.tz_convert("America/New_York").tz_localize(None)
    df["snapshot_utc"] = snapshot
    quality = {
        "raw_rows": original_rows, "duplicate_rows_removed": duplicate_rows,
        "quarantined_rows": len(quarantine), "analytical_rows": len(df),
        "essential_missing_rows": int(essential_missing.sum()),
        "status_counts": {str(k): int(v) for k, v in df.status.value_counts(dropna=False).items()},
        "status_group_counts": {str(k): int(v) for k, v in df.status_group.value_counts().items()},
        "missing_zip": int(df.zip_code.eq("UNKNOWN").sum()),
        "unknown_borough": int(df.borough.eq("UNKNOWN").sum()),
        "missing_or_invalid_coordinates": int((~df.valid_geo).sum()),
        "negative_duration_rows": int(df.negative_duration.sum()),
        "future_closure_rows": int(df.future_closure.sum()),
        "closure_parse_errors": int(df.closure_parse_error.sum()),
        "uncertain_dst_rows": int(df.timestamp_uncertain.sum()),
        "closed_without_usable_duration": int((df.is_closed & ~df.valid_duration).sum()),
        "open_with_close_date": int(df.open_with_close_date.sum()),
        "eligible_30d_rows": int(df.eligible_30d.sum()),
        "snapshot_utc": snapshot.isoformat(),
    }
    return df.sort_values("unique_key").reset_index(drop=True), quarantine, quality


def prepare(root=ROOT):
    manifest = json.loads((root / "data/source/capture_manifest.json").read_text())
    if not manifest["complete"]:
        raise ValueError("Incomplete source capture; inspect the manifest")
    frames = []
    for page in manifest["pages"]:
        payload = gzip.decompress((root / "data/raw" / page["file"]).read_bytes())
        if hashlib.sha256(payload).hexdigest() != page["payload_sha256"]:
            raise ValueError(f"Raw page checksum mismatch: {page['file']}")
        records = json.loads(payload)
        if len(records) != page["rows"]:
            raise ValueError("Raw page count mismatch")
        frames.append(pd.DataFrame(records))
    clean, quarantine, quality = clean_records(pd.concat(frames, ignore_index=True), manifest["snapshot_utc"])
    # Reconcile the source's category/agency/year counts, not just the grand total.
    actual = clean.groupby(["complaint_type", "agency", "created_year"]).size()
    expected = {(r["complaint_type"], r["agency"], int(r["year"])): int(r["requests"])
                for r in manifest["source_counts_after"]}
    quality["source_coverage_matches"] = actual.to_dict() == expected
    if not quality["source_coverage_matches"]:
        raise ValueError("Cleaned coverage differs from source; inspect quarantined/duplicate records")
    out = root / "data/processed"
    out.mkdir(parents=True, exist_ok=True)
    clean.to_parquet(out / "requests.parquet", index=False, compression="zstd")
    quarantine.to_parquet(out / "quarantine.parquet", index=False)
    (root / "reports/data_quality.json").write_text(json.dumps(quality, indent=2), encoding="utf-8")
    print(json.dumps(quality, indent=2))


if __name__ == "__main__":
    prepare()
