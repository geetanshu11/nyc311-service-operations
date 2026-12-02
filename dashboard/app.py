"""Run from the project root: python -m streamlit run dashboard/app.py."""
import json
from pathlib import Path
import sys

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.analyze import connect, run_queries  # noqa: E402

TEAL, NAVY, AMBER = "#007D79", "#172B40", "#C76B23"
COLORS = [TEAL, "#457CA4", AMBER, "#8C6BB1", "#829447"]
st.set_page_config(page_title="NYC 311 | Operations Intelligence", page_icon="🏙️", layout="wide")
st.markdown("""<style>
.block-container {padding-top:2rem; padding-bottom:2rem; max-width:1550px;}
h1 {font-size:2.05rem !important; letter-spacing:-.6px; color:#172B40;}
h2,h3 {color:#172B40;}
[data-testid="stMetric"] {background:white; border:1px solid #DEE5ED; border-radius:10px; padding:17px 15px;}
[data-testid="stMetricValue"] {color:#007D79; font-size:1.9rem;}
[data-testid="stMetricLabel"] {color:#46586D;}
.eyebrow {font-size:12px; font-weight:750; letter-spacing:2px; color:#007D79; margin-bottom:7px;}
.scope-note {border-left:3px solid #007D79; padding:10px 15px; background:#EAF4F3; color:#284454; margin:12px 0 22px;}
div[data-testid="stSidebarContent"] {border-right:1px solid #DEE5ED;}
</style>""", unsafe_allow_html=True)


def style(fig, height=355):
    fig.update_layout(template="plotly_white", height=height,
                      font=dict(family="Arial", color=NAVY),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=10, r=15, t=35, b=20),
                      legend=dict(orientation="h", y=-.22),
                      colorway=COLORS)
    fig.update_xaxes(showgrid=False, automargin=True)
    fig.update_yaxes(gridcolor="#E7EDF2", zeroline=False, automargin=True)
    return fig


def chart(fig, height=355):
    st.plotly_chart(style(fig, height), width="stretch", config={"displaylogo": False})


def table(frame, name):
    st.dataframe(frame, hide_index=True, width="stretch")
    st.download_button("Download this table", frame.to_csv(index=False).encode(),
                       file_name=f"{name}.csv", mime="text/csv", key=name)


def display_number(value, decimals=1):
    return "N/A" if pd.isna(value) else f"{value:,.{decimals}f}"


@st.cache_data(max_entries=12, show_spinner="Calculating the selected cohort…")
def load_metrics(start, end, agencies, categories, boroughs, modified):
    with connect(ROOT, start, end, list(agencies), list(categories), list(boroughs)) as con:
        return run_queries(con, ROOT)


if not (ROOT / "data/processed/requests.parquet").exists():
    st.error("Prepared data is missing. Restore data/processed/requests.parquet from the repository or project ZIP. "
             "If the saved raw API pages are available, rebuild it with: python -m src.prepare")
    st.stop()
manifest = json.loads((ROOT / "data/source/capture_manifest.json").read_text())
snapshot = pd.Timestamp(manifest["snapshot_local"]).strftime("%b %d, %Y · %I:%M %p")
st.sidebar.markdown("### NYC 311\nOperations investigation")
page = st.sidebar.radio("View", ["Executive Overview", "Agency Performance",
                                "Geographic Investigation", "Operational Priorities"], key="page")
st.sidebar.divider()
all_categories = sorted(manifest["categories"])
all_agencies = sorted({r["agency"] for r in manifest["source_counts_after"]})
all_boroughs = ["BRONX", "BROOKLYN", "MANHATTAN", "QUEENS", "STATEN ISLAND", "UNKNOWN"]
months = pd.date_range("2024-01-01", "2025-12-01", freq="MS").strftime("%Y-%m").tolist()
if page != "Operational Priorities":
    period = st.sidebar.select_slider("Request creation months", options=months,
                                       value=(months[0], months[-1]), key="period")
    agencies = st.sidebar.multiselect("Agencies", all_agencies, default=all_agencies, key="agencies")
    categories = st.sidebar.multiselect("Service categories", all_categories, default=all_categories, key="categories")
    boroughs = st.sidebar.multiselect("Boroughs", all_boroughs, default=all_boroughs, key="boroughs")
    start = period[0] + "-01"
    end = str((pd.Timestamp(period[1] + "-01") + pd.offsets.MonthBegin(1)).date())
else:
    # The memo is based on the full captured cohort; never attach static advice to
    # an unrelated filtered selection without telling the reader.
    st.sidebar.info("Management priorities use the full 2024–2025 cohort. Filters apply on the other three pages.")
    start, end = "2024-01-01", "2026-01-01"
    agencies, categories, boroughs = all_agencies, all_categories, all_boroughs
st.sidebar.caption(f"Status captured {snapshot} New York time.\n\nFive selected categories; not all NYC 311 requests.")
st.sidebar.link_button("Official NYC Open Data source", manifest["source_url"])
st.markdown('<div class="eyebrow">PUBLIC SERVICE / OPERATIONAL INVESTIGATION</div>', unsafe_allow_html=True)
st.title("NYC 311 — Service Accountability & Operations Intelligence")
st.caption(f"{page}  /  Intake: {start} to {(pd.Timestamp(end) - pd.Timedelta(days=1)).date()}  /  Status: {snapshot} ET")
data = load_metrics(start, end, tuple(agencies), tuple(categories), tuple(boroughs),
                    (ROOT / "data/processed/requests.parquet").stat().st_mtime_ns)
k = data["01_overview"].iloc[0]
if not k.total_requests:
    st.info("No requests match these filters. Select an agency, category, borough, and a matching period.")
    st.stop()
st.markdown('<div class="scope-note">Investigate delays and persistent demand. '
            'A closed record does not prove a problem was fixed; volumes are not rates of agency failure.</div>',
            unsafe_allow_html=True)

if page == "Executive Overview":
    cards = st.columns(5)
    cards[0].metric("Requests in scope", f"{int(k.total_requests):,}")
    cards[1].metric("Recorded closed", f"{k.closed_pct:.1f}%")
    cards[2].metric("Median closure · days", display_number(k.median_closure_days))
    cards[3].metric("Still-open cohort backlog", f"{int(k.open_requests):,}")
    cards[4].metric("Closed within 30 days", f"{k.closed_30d_pct:.1f}%" if pd.notna(k.closed_30d_pct) else "N/A")
    st.caption(f"Open: {k.open_pct:.1f}% · Canceled: {int(k.canceled_requests):,} · Unknown status: {int(k.unknown_status_requests):,} · "
               f"Closure-time n={int(k.duration_n):,}; P90={display_number(k.p90_closure_days)} days · "
               f"30-day denominator={int(k.eligible_30d_n):,}; this is an analysis window, not an SLA.")
    left, right = st.columns([1.4, 1])
    with left:
        st.subheader("Monthly demand")
        monthly = data["02_monthly_trends"]
        fig = go.Figure()
        fig.add_scatter(x=monthly.month, y=monthly.requests, name="Requests created", mode="lines+markers", line_color=TEAL)
        fig.add_scatter(x=monthly.month, y=monthly.still_open_now, name="Of these, open at capture", mode="lines", line=dict(color=AMBER, dash="dot"))
        fig.update_yaxes(title="Requests")
        chart(fig)
        st.caption("Intake-month cohorts. The dotted line shows status at the saved capture, not historical backlog.")
    with right:
        st.subheader("Where the workload sits")
        g = data["03_agency_category"].sort_values("requests")
        fig = px.bar(g, x="requests", y="complaint_type", orientation="h", color_discrete_sequence=[TEAL],
                     labels={"requests": "Requests", "complaint_type": ""}, hover_data=["agency", "workload_share_pct"])
        chart(fig)
    st.subheader("Month-over-month and year-over-year movement")
    st.caption("Percent changes compare calendar months within the selected range. Blank means no prior comparator or a zero denominator.")
    table(monthly[["month", "requests", "mom_pct", "yoy_pct", "closed_30d_pct", "eligible_30d_n"]].round(2), "monthly_trends")

elif page == "Agency Performance":
    st.subheader("Compare service types before comparing agencies")
    st.caption("Each service type in this capture belongs to one agency. Use borough or cohort comparisons within that agency/category; there is no defensible overall agency ranking.")
    groups = data["03_agency_category"]
    left, right = st.columns(2)
    with left:
        st.markdown("#### Median and long-tail closure times")
        long = groups.melt(id_vars=["complaint_type", "duration_n"], value_vars=["median_closure_days", "p90_closure_days"], var_name="Measure", value_name="Days")
        long["Measure"] = long.Measure.map({"median_closure_days": "Median", "p90_closure_days": "90th percentile"})
        chart(px.bar(long, y="complaint_type", x="Days", color="Measure", barmode="group", orientation="h",
                     labels={"complaint_type": ""}, color_discrete_sequence=[TEAL, AMBER], hover_data=["duration_n"]))
    with right:
        st.markdown("#### Distribution of recorded closure times")
        dist = data["10_closure_distribution"].copy()
        dist["Share of valid closures (%)"] = 100 * dist.requests / dist.groupby(["agency", "complaint_type"]).requests.transform("sum")
        chart(px.bar(dist, y="complaint_type", x="Share of valid closures (%)", color="closure_band", orientation="h",
                     labels={"complaint_type": "", "closure_band": ""}, color_discrete_sequence=COLORS,
                     category_orders={"closure_band": ["<1 day", "1-7 days", ">7-30 days", ">30-90 days", ">90 days"]}))
    focus = st.selectbox("Investigate category", sorted(groups.complaint_type.unique()), key="agency_focus")
    left, right = st.columns(2)
    with left:
        st.markdown("#### Recorded closure within 30 days")
        trend = data["08_category_trends"].query("complaint_type == @focus")
        fig = px.line(trend, x="month", y="closed_30d_pct", markers=True, color_discrete_sequence=[TEAL],
                      labels={"month": "Created month", "closed_30d_pct": "Closed within 30 days (%)"}, hover_data=["eligible_30d_n", "requests"])
        fig.update_yaxes(range=[0, 105]); chart(fig)
        st.caption("Same 30-day window for all mature cohorts. Fewer than 30 eligible cases: suppressed.")
    with right:
        st.markdown("#### Age of requests still open at capture")
        age = data["04_backlog_aging"].query("complaint_type == @focus").groupby("age_band", as_index=False).open_requests.sum()
        chart(px.bar(age, x="age_band", y="open_requests", color_discrete_sequence=[AMBER],
                     labels={"age_band": "Age at snapshot", "open_requests": "Open requests"},
                     category_orders={"age_band": ["0-29 days", "30-89 days", "90-179 days", "180-364 days", "365+ days", "Unknown age"]}))
    st.markdown("#### Same agency and category, by borough")
    table(data["09_comparable_boroughs"].query("complaint_type == @focus").round(2), "comparable_boroughs")
    with st.expander("Full agency/category evidence and historical backlog estimate"):
        table(groups.round(2), "agency_category")
        history = data["12_cohort_backlog_history"]
        chart(px.line(history, x="month", y="estimated_cohort_open_at_month_end", color_discrete_sequence=[AMBER],
                      labels={"month": "Month", "estimated_cohort_open_at_month_end": "Estimated cohort backlog"}))
        st.caption("Single creation/closure-interval estimate for selected intake only. Excludes invalid intervals, canceled and unknown statuses. Reopenings and historical status changes are unavailable.")

elif page == "Geographic Investigation":
    left, right = st.columns([1, 1.4])
    with left:
        st.subheader("Demand by borough")
        b = data["05_borough_comparison"]
        chart(px.bar(b, x="requests", y="borough", orientation="h", color_discrete_sequence=[TEAL],
                     labels={"requests": "Requests", "borough": ""}, hover_data=["open_pct"]))
        st.caption("Counts reflect reporting and exposure as well as service demand; no population normalization.")
    with right:
        st.subheader("Request concentration")
        grid = data["11_map_grid"]
        street_map = st.toggle("Show street basemap (requires internet)", value=False, key="map_tiles")
        if len(grid):
            if street_map:
                fig = px.scatter_map(grid, lat="map_lat", lon="map_lon", size="requests", color="open_pct", size_max=26,
                                     color_continuous_scale="Teal", map_style="open-street-map", zoom=9,
                                     center={"lat": 40.73, "lon": -73.94}, hover_data=["requests", "open_requests"],
                                     labels={"open_pct": "Open (%)"})
            else:
                fig = px.scatter(grid, x="map_lon", y="map_lat", size="requests", color="open_pct", size_max=26,
                                 color_continuous_scale="Teal", hover_data=["requests", "open_requests"],
                                 labels={"map_lon": "Longitude", "map_lat": "Latitude", "open_pct": "Open (%)"})
                fig.update_yaxes(scaleanchor="x", scaleratio=1.32)
            chart(fig, 400)
        else:
            st.info("No grid cells have at least 10 requests for this selection.")
        st.caption(f"Coordinate coverage: {int(k.valid_geo_n):,}/{int(k.total_requests):,}. "
                   "0.005° grid; cells with fewer than 10 requests hidden. Offline coordinate view works without map tiles.")
    st.subheader("Persistent ZIP/category patterns")
    st.caption("At least 100 requests across at least 6 months. 'Months with 5+' highlights sustained demand; ZIPs are postal areas, not named neighborhoods. Repeated reports do not prove repeated incidents.")
    z = data["06_geographic_persistence"]
    if len(z):
        focus = st.selectbox("Investigate category", sorted(z.complaint_type.unique()), key="geo_focus")
        table(z.query("complaint_type == @focus").round(2), "zip_patterns")
    else:
        st.info("No ZIP/category combinations meet the published evidence threshold in this selection.")

else:
    st.subheader("Three management investigations")
    priorities_file = ROOT / "reports/priorities.json"
    if priorities_file.exists():
        priorities = json.loads(priorities_file.read_text())
        for p in priorities:
            with st.container(border=True):
                st.markdown(f"### {p['rank']:02d} / {p['title']}")
                st.markdown(f"**Observed:** {p['observed']}")
                st.markdown(f"**Possible explanation:** {p['hypothesis']}")
                st.markdown(f"**Investigate next:** {p['action']}")
                st.caption(f"Owner: {p['owner']} · Evidence: {p['evidence']}")
    else:
        st.info("Run python -m src.report to build the evidence-backed management memo.")
    st.markdown("#### Limits that affect decisions")
    st.markdown("""- These are five selected categories, not the complete city workload or backlog.
- Current statuses and closure dates can be revised; the saved capture is the reproducible evidence.
- Administrative closure is not verified remediation. Requests are not unique incidents or residents.
- Closed-only medians omit still-open cases; the 30-day measure uses a published, eligible denominator.
- Geographic counts are not risk or per-capita rates. Reporting access, service exposure and severity differ.
- No staffing, financial savings, causal effects, or official SLA failures are estimated.""")
    memo = ROOT / "reports/executive_memo.pdf"
    if memo.exists():
        st.download_button("Download one-page executive memo", memo.read_bytes(), file_name=memo.name, mime="application/pdf")

st.divider()
st.caption("Independent portfolio analysis · Source: NYC Open Data / NYC311 · No affiliation with the City of New York · "
           "SQL and metric definitions are included with the project.")
