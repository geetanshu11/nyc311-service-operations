"""Download the complete, explicitly scoped cohort; no sampling or paid services."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import time
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parents[1]
API = "https://data.cityofnewyork.us/resource/erm2-nwe9.json"
METADATA = "https://data.cityofnewyork.us/api/views/erm2-nwe9.json"
CATEGORIES = ["Missed Collection", "Rodent", "Street Light Condition",
              "Overgrown Tree/Branches", "Dead/Dying Tree"]
COLUMNS = ["unique_key", "created_date", "closed_date", "agency", "agency_name",
           "complaint_type", "descriptor", "status", "incident_zip", "borough",
           "community_board", "latitude", "longitude", "resolution_action_updated_date"]
SCOPE = ("created_date >= '2024-01-01T00:00:00' AND "
         "created_date < '2026-01-01T00:00:00' AND complaint_type in (" +
         ",".join("'" + x + "'" for x in CATEGORIES) + ")")


def get_response(session, url, params=None):
    """Retry rate limits and temporary server/network failures, but not bad queries."""
    for attempt in range(5):
        try:
            response = session.get(url, params=params, timeout=(15, 120))
            if response.status_code not in (429, 500, 502, 503, 504):
                response.raise_for_status()
                return response
            error = RuntimeError(f"Temporary HTTP {response.status_code}: {response.url}")
        except (requests.Timeout, requests.ConnectionError) as exc:
            error = exc
        if attempt < 4:
            time.sleep(min(2 ** attempt * 2, 30))
    raise RuntimeError("Source unavailable after five attempts") from error


def coverage(session):
    return get_response(session, API, {
        "$select": "complaint_type,agency,date_extract_y(created_date) as year,count(*) as requests",
        "$where": SCOPE, "$group": "complaint_type,agency,year",
        "$order": "complaint_type,agency,year", "$limit": 1000,
    }).json()


def download(root=ROOT, page_size=20000):
    raw = root / "data/raw"
    source = root / "data/source"
    raw.mkdir(parents=True, exist_ok=True)
    source.mkdir(parents=True, exist_ok=True)
    # Do not overwrite a complete or partial capture accidentally.
    if list(raw.glob("page_*.json.gz")):
        raise FileExistsError("Raw pages exist. Use a fresh project copy for a new capture.")
    started = datetime.now(timezone.utc)
    session = requests.Session()
    session.headers["User-Agent"] = "NYC311-Operations-Portfolio/1.0"
    if os.getenv("SOCRATA_APP_TOKEN"):
        session.headers["X-App-Token"] = os.environ["SOCRATA_APP_TOKEN"]
    metadata = get_response(session, METADATA).json()
    actual = {c["fieldName"] for c in metadata["columns"]}
    missing = set(COLUMNS) - actual
    if missing:
        raise ValueError(f"Source schema changed; missing columns: {sorted(missing)}")
    (source / "dataset_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    attachment = next(a for a in metadata["metadata"]["attachments"]
                      if "DataDictionary" in a["filename"])
    dictionary_url = f"https://data.cityofnewyork.us/api/views/erm2-nwe9/files/{attachment['assetId']}?download=true"
    (source / "official_data_dictionary.xlsx").write_bytes(get_response(session, dictionary_url).content)
    before = coverage(session)
    manifest = {
        "dataset": metadata["name"], "dataset_id": "erm2-nwe9",
        "source_url": "https://data.cityofnewyork.us/d/erm2-nwe9",
        "api_url": API, "dictionary_url": dictionary_url,
        "started_at_utc": started.isoformat(), "where": SCOPE,
        "columns": COLUMNS, "categories": CATEGORIES, "page_size": page_size,
        "source_counts_before": before, "pages": [], "complete": False,
        "scope_start": "2024-01-01", "scope_end_exclusive": "2026-01-01",
        "pagination": "unique_key ASC, text keyset cursor (not random sampling)",
    }
    manifest_path = source / "capture_manifest.json"
    cursor = None
    while True:
        condition = SCOPE + (f" AND unique_key > '{cursor}'" if cursor else "")
        params = {"$select": ",".join(COLUMNS), "$where": condition,
                  "$order": "unique_key ASC", "$limit": page_size}
        response = get_response(session, API, params)
        records = response.json()
        if not records:
            break
        keys = [r["unique_key"] for r in records]
        if not all(k.isdecimal() for k in keys) or keys != sorted(set(keys)):
            raise ValueError("Expected unique, ordered numeric-text request keys")
        if cursor is not None and keys[0] <= cursor:
            raise ValueError("Source pagination did not advance")
        name = f"page_{len(manifest['pages']) + 1:03}.json.gz"
        payload = response.content
        (raw / name).write_bytes(gzip.compress(payload, mtime=0))
        manifest["pages"].append({
            "file": name, "rows": len(records), "first_key": keys[0], "last_key": keys[-1],
            "payload_sha256": hashlib.sha256(payload).hexdigest(),
            "query_url": response.url, "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        })
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        cursor = keys[-1]
        print(f"Saved {name}: {len(records):,} records", flush=True)
        if len(records) < page_size:
            break
    after = coverage(session)
    total = sum(p["rows"] for p in manifest["pages"])
    finished = datetime.now(timezone.utc)
    manifest.update({
        "finished_at_utc": finished.isoformat(),
        "snapshot_local": finished.astimezone(ZoneInfo("America/New_York")).replace(tzinfo=None).isoformat(),
        "snapshot_utc": finished.isoformat(), "source_counts_after": after,
        "downloaded_rows": total,
        "complete": before == after and total == sum(int(x["requests"]) for x in after),
        "capture_note": "Live API is not transactional; request statuses may change during extraction.",
    })
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if not manifest["complete"]:
        raise ValueError("Coverage changed during capture; inspect manifest before using the data")
    print(f"Verified complete cohort: {total:,} records", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--page-size", type=int, default=20000)
    args = parser.parse_args()
    if not 1 <= args.page_size <= 50000:
        parser.error("page-size must be between 1 and 50000")
    download(page_size=args.page_size)
