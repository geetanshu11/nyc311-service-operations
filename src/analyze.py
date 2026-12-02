"""Run every SQL file against the same request cohort used by the dashboard."""
import argparse
from datetime import date
import json
from pathlib import Path

import duckdb
import pandas as pd

from src.download import ROOT

AGENCIES = {"DOHMH": "Department of Health and Mental Hygiene",
            "DPR": "Department of Parks and Recreation",
            "DSNY": "Department of Sanitation", "DOT": "Department of Transportation"}


def connect(root=ROOT, start="2024-01-01", end="2026-01-01", agencies=None,
            categories=None, boroughs=None, database=":memory:"):
    con = duckdb.connect(str(database))
    con.execute("SET memory_limit = '1GB'")
    con.execute("SET threads = 2")
    con.execute("SET TimeZone = 'America/New_York'")
    con.from_parquet(str(root / "data/processed/requests.parquet")).create_view("all_requests")
    clauses = ["created_date >= ?::TIMESTAMP", "created_date < ?::TIMESTAMP"]
    parameters = [str(start), str(end)]
    for field, values in [("agency", agencies), ("complaint_type", categories), ("borough", boroughs)]:
        if values is not None:
            if not values:
                clauses.append("FALSE")
            else:
                clauses.append(f"{field} IN ({','.join('?' for _ in values)})")
                parameters.extend(values)
    con.execute("CREATE OR REPLACE TABLE requests AS SELECT * FROM all_requests WHERE " +
                " AND ".join(clauses), parameters)
    agency_lookup = pd.DataFrame(AGENCIES.items(), columns=["agency", "agency_name"])
    con.register("agency_lookup", agency_lookup)
    con.execute("CREATE OR REPLACE TABLE dim_agency AS SELECT * FROM agency_lookup")
    con.execute("CREATE OR REPLACE TABLE dim_month AS SELECT month FROM "
                "generate_series(?::TIMESTAMP, ?::TIMESTAMP - INTERVAL '1 day', "
                "INTERVAL '1 month') t(month)", [str(start), str(end)])
    return con


def run_queries(con, root=ROOT):
    return {p.stem: con.execute(p.read_text(encoding="utf-8")).fetchdf()
            for p in sorted((root / "sql").glob("*.sql"))}


def analyze(root=ROOT, powerbi=False):
    out = root / "data/marts"
    out.mkdir(parents=True, exist_ok=True)
    with connect(root) as con:
        results = run_queries(con, root)
        for name, frame in results.items():
            frame.to_csv(out / f"{name}.csv", index=False)
        if powerbi:
            con.execute("SELECT * EXCLUDE (created_utc,closed_utc,snapshot_utc) FROM requests").fetchdf().to_csv(
                root / "data/powerbi_requests.csv", index=False)
        print(results["01_overview"].to_string(index=False))
        print(results["03_agency_category"].to_string(index=False))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--powerbi", action="store_true", help="Also export the full fact CSV for Power BI")
    parser.add_argument("--query", type=Path, help="Execute one SQL file and print its result")
    args = parser.parse_args()
    if args.query:
        with connect() as con:
            print(con.execute(args.query.read_text(encoding="utf-8")).fetchdf().to_string(index=False))
    else:
        analyze(powerbi=args.powerbi)
