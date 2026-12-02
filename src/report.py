"""Build findings, the one-page memo, and a self-contained interactive HTML snapshot."""
import html
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs
import reportlab
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from src.analyze import connect, run_queries
from src.download import ROOT

TEAL, NAVY, AMBER = "#007D79", "#172B40", "#C76B23"
PALETTE = [TEAL, "#457CA4", AMBER, "#8C6BB1", "#829447"]


def evidence(root=ROOT):
    with connect(root) as con:
        tables = run_queries(con, root)
        open_year = con.execute("SELECT count(*) FROM requests WHERE is_open AND open_age_days >= 365").fetchone()[0]
        tree_open_year = con.execute("SELECT count(*) FROM requests WHERE agency='DPR' AND is_open AND open_age_days>=365").fetchone()[0]
    k = tables["01_overview"].iloc[0]
    groups = tables["03_agency_category"].set_index("complaint_type")
    trees = groups[groups.agency == "DPR"]
    annual = tables["07_year_comparison"]
    collection_year = annual[(annual.agency == "DSNY") & (annual.created_year == 2025)].iloc[0]
    dead_year = annual[(annual.complaint_type == "Dead/Dying Tree") & (annual.created_year == 2025)].iloc[0]
    overgrown_year = annual[(annual.complaint_type == "Overgrown Tree/Branches") & (annual.created_year == 2025)].iloc[0]
    comparable = tables["09_comparable_boroughs"]
    brooklyn = comparable[(comparable.complaint_type == "Overgrown Tree/Branches") & (comparable.borough == "BROOKLYN")].iloc[0]
    queens = comparable[(comparable.complaint_type == "Overgrown Tree/Branches") & (comparable.borough == "QUEENS")].iloc[0]
    manhattan_lights = comparable[(comparable.complaint_type == "Street Light Condition") & (comparable.borough == "MANHATTAN")].iloc[0]
    zip_growth = tables["14_zip_year_changes"]
    collection_zip = zip_growth[zip_growth.agency == "DSNY"].iloc[0]
    persistent = tables["06_geographic_persistence"]
    tree_zip = persistent[persistent.complaint_type == "Overgrown Tree/Branches"].iloc[0]
    rodent_zip = persistent[persistent.complaint_type == "Rodent"].iloc[0]
    quality = tables["13_data_quality_by_category"].set_index("complaint_type")
    priorities = [
        {"rank": 1, "title": "Reconcile the aging tree-service queue", "owner": "DPR operations",
         "observed": f"The two tree categories contain {int(trees.open_requests.sum()):,} open requests "
                     f"({100 * trees.open_requests.sum() / k.open_requests:.1f}% of this cohort's backlog) from "
                     f"{100 * trees.requests.sum() / k.total_requests:.1f}% of its intake. "
                     f"{tree_open_year:,} are at least a year old. Brooklyn overgrown-tree requests have a "
                     f"{brooklyn.closed_30d_pct:.1f}% 30-day closure share versus {queens.closed_30d_pct:.1f}% in Queens.",
         "hypothesis": "The queue may include long-running work, differences in case severity, or stale administrative records; these data cannot distinguish them.",
         "action": f"Review the oldest Brooklyn and Queens cases with work orders and field outcomes. Start the persistent-demand review in ZIP {tree_zip.zip_code}, then compare the same problem details and severity before proposing resources.",
         "evidence": "03_agency_category; 04_backlog_aging; 06_geographic_persistence; 09_comparable_boroughs"},
        {"rank": 2, "title": "Audit street-light status and delayed closures", "owner": "DOT operations + data steward",
         "observed": f"Street lights have {int(groups.loc['Street Light Condition', 'open_requests']):,} open requests and "
                     f"an {groups.loc['Street Light Condition', 'p90_closure_days']:.1f}-day P90 among valid closures. "
                     f"{int(quality.loc['Street Light Condition', 'negative_duration_n']):,} Pending records have closure dates before creation. "
                     f"Manhattan's eligible 30-day closure share is {manhattan_lights.closed_30d_pct:.1f}%.",
         "hypothesis": "Date/status inconsistencies could reflect linked tickets or workflow conventions; long durations may have different operational causes.",
         "action": "Reconcile contradictory timestamps against source work orders first. Then review Manhattan cases closed after 90 days and the Bronx/Queens open queues by problem detail, repair dependency, and field completion.",
         "evidence": "03_agency_category; 04_backlog_aging; 09_comparable_boroughs; 13_data_quality_by_category"},
        {"rank": 3, "title": "Investigate rising missed-collection demand", "owner": "DSNY borough operations",
         "observed": f"Requests increased from {int(collection_year.prior_year_requests):,} in 2024 to {int(collection_year.requests):,} "
                     f"in 2025 ({collection_year.volume_yoy_pct:+.1f}%). ZIP {collection_zip.zip_code} rose "
                     f"from {int(collection_zip.prior_year_requests):,} to {int(collection_zip.requests):,}. All "
                     f"{int(groups.loc['Missed Collection', 'requests']):,} captured requests are marked closed.",
         "hypothesis": "Demand changes could reflect service exposure, collection practices, reporting behavior, or coding changes; recorded closure cannot establish lasting resolution.",
         "action": f"Compare repeated reports in ZIP {collection_zip.zip_code} with collection calendars, route completion and problem details. Determine whether demand growth represents repeated service gaps or changed reporting before changing staffing.",
         "evidence": "06_geographic_persistence; 07_year_comparison; 14_zip_year_changes"},
    ]
    context = dict(k=k, groups=groups, trees=trees, collection_year=collection_year,
                   dead_year=dead_year, overgrown_year=overgrown_year, brooklyn=brooklyn,
                   queens=queens, quality=quality, open_year=open_year, tree_open_year=tree_open_year,
                   tree_zip=tree_zip, rodent_zip=rodent_zip, collection_zip=collection_zip)
    return tables, priorities, context


def write_findings(root, tables, priorities, c, manifest):
    k, g, q = c["k"], c["groups"], c["quality"]
    summary_rows = ["| Service category | Requests | Still open | Median days | P90 days | Eligible n | Closed in 30d |",
                    "|---|---:|---:|---:|---:|---:|---:|"]
    for category, row in g.iterrows():
        summary_rows.append(f"| {category} | {int(row.requests):,} | {int(row.open_requests):,} | {row.median_closure_days:.2f} | "
                            f"{row.p90_closure_days:.2f} | {int(row.eligible_30d_n):,} | {row.closed_30d_pct:.2f}% |")
    snapshot = pd.Timestamp(manifest["snapshot_local"]).strftime("%B %d, %Y, %I:%M %p")
    findings = f"""# NYC 311: findings and management recommendations

**Cohort:** {int(k.total_requests):,} requests created January 1, 2024 through December 31, 2025 in five selected categories, with no borough filter or random sampling. **Status capture:** {snapshot} America/New_York. The capture spans several minutes, not one transactional database snapshot.

## What the analysis shows

{chr(10).join(summary_rows)}

Closure durations use valid, closed records only (overall n={int(k.duration_n):,}); open cases do not enter those percentiles. The 30-day measure uses eligible known outcomes (overall n={int(k.eligible_30d_n):,}), includes currently open cases with consistent dates as not closed, and excludes unknown/canceled/inconsistent outcomes. It is an analysis threshold, not an official SLA. These percentages describe recorded administrative closure.

1. **The overall median hides a long tail and substantial legacy backlog.** {k.closed_pct:.2f}% are marked closed, but {int(k.open_requests):,} remain in open statuses. Median valid closure is {k.median_closure_days:.2f} days versus a {k.p90_closure_days:.2f}-day P90. {c['open_year']:,} open requests are at least 365 days old; one open request has uncertain DST timing. This is backlog from 2024–2025 intake only, excluding 2026 and earlier intake. Source: SQL 01 and 04.

2. **Tree services carry a disproportionate share of this cohort's backlog.** DPR's two categories comprise {int(c['trees'].requests.sum()):,} requests ({100*c['trees'].requests.sum()/k.total_requests:.1f}% of intake) and {int(c['trees'].open_requests.sum()):,} open requests ({100*c['trees'].open_requests.sum()/k.open_requests:.1f}% of backlog). Overgrown-tree P90 is {g.loc['Overgrown Tree/Branches','p90_closure_days']:.1f} days; dead/dying-tree P90 is {g.loc['Dead/Dying Tree','p90_closure_days']:.1f} days. This is a queue-review signal, not an agency efficiency ranking. Source: SQL 03 and 04.

3. **Comparable service categories reveal geographic differences worth checking.** Brooklyn overgrown-tree requests have a {c['brooklyn'].closed_30d_pct:.1f}% recorded 30-day closure share (eligible n={int(c['brooklyn'].eligible_30d_n):,}), versus {c['queens'].closed_30d_pct:.1f}% in Queens (n={int(c['queens'].eligible_30d_n):,}). ZIP {c['tree_zip'].zip_code} has {int(c['tree_zip'].requests):,} overgrown-tree requests across {int(c['tree_zip'].active_months)} months, with {int(c['tree_zip'].open_requests):,} still open in this capture. These are postal-area patterns; severity, tree inventory and reporting propensity are not controlled. Source: SQL 06 and 09.

4. **Tree-category performance moved in opposite directions.** Dead/dying-tree 30-day closure declined from {c['dead_year'].prior_closed_30d_pct:.2f}% in 2024 to {c['dead_year'].closed_30d_pct:.2f}% in 2025 ({c['dead_year'].closure_30d_change_pp:+.2f} percentage points). Overgrown-tree closure improved by {c['overgrown_year'].closure_30d_change_pp:.2f} points, from {c['overgrown_year'].prior_closed_30d_pct:.2f}% to {c['overgrown_year'].closed_30d_pct:.2f}%. Equal 30-day windows reduce unequal follow-up bias, but do not adjust for case mix or prove a causal improvement. Source: SQL 07.

5. **Missed collection is the largest workload and is growing.** It accounts for {g.loc['Missed Collection','workload_share_pct']:.2f}% of selected intake; volume rose {c['collection_year'].volume_yoy_pct:.2f}% year over year. ZIP {c['collection_zip'].zip_code} increased from {int(c['collection_zip'].prior_year_requests):,} to {int(c['collection_zip'].requests):,} requests; inspect its monthly persistence alongside that growth. All captured collection requests are closed; recurring area-level demand still merits investigation. Source: SQL 03, 06, 07 and 14.

6. **Street-light records require a status/date audit before stronger conclusions.** There are {int(q.loc['Street Light Condition','negative_duration_n']):,} negative date sequences, all with Pending status, plus {int(q.loc['Street Light Condition','open_with_close_date_n'] - q.loc['Street Light Condition','negative_duration_n']):,} additional open requests with closure dates. All {int(q.loc['Street Light Condition','open_with_close_date_n']):,} are counted as open based on status and excluded from the equal-window measure. No negative duration is included in a closure-time statistic. Overall street-light 30-day share excludes {int(q.loc['Street Light Condition','excluded_from_30d_n']):,} records. Source: SQL 13 and data_quality.json.

7. **A zero-day rodent median is a warning about metric interpretation.** {int(q.loc['Rodent','zero_duration_n']):,} valid closed rodent records ({q.loc['Rodent','zero_duration_pct_of_valid_closures']:.2f}%) have identical creation and closure timestamps. That explains the zero median; it does not demonstrate instantaneous remediation. ZIP {c['rodent_zip'].zip_code} has {int(c['rodent_zip'].requests):,} rodent requests across {int(c['rodent_zip'].active_months)} months, {c['rodent_zip'].category_share_pct:.2f}% of this category's intake. An inspection/outcome data join is needed before claiming effectiveness. Source: SQL 06 and 13.

## Three priorities

The ordering is an analyst judgment, not a weighted score or a model: prioritize backlog concentration and persistence first, operational/data-quality risk second, then high-volume demand growth. No causal or cost-saving claim is made.
"""
    for p in priorities:
        findings += f"\n### {p['rank']}. {p['title']}\n\n**Observed:** {p['observed']}\n\n**Possible explanation:** {p['hypothesis']}\n\n**Next investigation:** {p['action']}\n\nOwner: {p['owner']}. Evidence: {p['evidence']}.\n"
    findings += """
## Limits and next data needed

The source is a service-request register, not a census of incidents or agency work orders. Multiple requests may describe one incident; a postal area is not a neighborhood. Population, infrastructure exposure, severity, field outcomes, collection schedules and historical status transitions are absent. Missing ZIPs and invalid coordinates remain in citywide metrics, but are excluded from the corresponding geographic views. Long durations are retained rather than trimmed. The historical backlog chart estimates one creation-to-closure interval and excludes inconsistent records; it cannot reproduce reopenings. Current non-closed status is a review queue, not proof of an untreated field condition. A snapshot of old intake cannot describe the total current city backlog.

The public API can revise historical records. Exact reproducibility uses the included saved capture and checksums. A fresh download is a new snapshot and may change results. The fixed recommendations must be reviewed after a refresh.

**Sources:** [NYC 311 official dataset](https://data.cityofnewyork.us/d/erm2-nwe9); official attached 2025 data dictionary in `data/source/official_data_dictionary.xlsx`; API schema and capture queries in `data/source/`. All business numbers above come from downloaded request records and executable SQL, not published example statistics.
"""
    (root / "reports/findings.md").write_text(findings, encoding="utf-8")
    (root / "reports/priorities.json").write_text(json.dumps(priorities, indent=2), encoding="utf-8")


def write_memo(root, priorities, c, manifest):
    # ReportLab ships these fonts, so PDF regeneration also works on Windows.
    fonts = Path(reportlab.__file__).parent / "fonts"
    pdfmetrics.registerFont(TTFont("ReportText", str(fonts / "Vera.ttf")))
    pdfmetrics.registerFont(TTFont("ReportText-Bold", str(fonts / "VeraBd.ttf")))
    pdfmetrics.registerFontFamily("ReportText", normal="ReportText", bold="ReportText-Bold")
    k = c["k"]
    date = pd.Timestamp(manifest["snapshot_local"]).strftime("%B %d, %Y")
    intro = (f"Review the aging tree queue first, validate street-light records next, and investigate growing missed-collection demand. "
             f"The evidence covers {int(k.total_requests):,} requests created in 2024-2025 across five selected categories; "
             f"statuses were captured {date}. It does not represent the full city workload.")
    short = [
        ("1 / Tree-service backlog", f"DPR's two categories account for {int(c['trees'].open_requests.sum()):,} open requests "
         f"({100*c['trees'].open_requests.sum()/k.open_requests:.1f}% of cohort backlog) from {100*c['trees'].requests.sum()/k.total_requests:.1f}% of intake. "
         f"{c['tree_open_year']:,} are at least a year old. Brooklyn overgrown-tree 30-day closure is {c['brooklyn'].closed_30d_pct:.1f}% "
         f"versus {c['queens'].closed_30d_pct:.1f}% in Queens.",
         f"Possibilities include complex work, different severity, and stale records. DPR should reconcile old cases with field work orders in Brooklyn/Queens, starting the persistent-demand review in ZIP {c['tree_zip'].zip_code}."),
        ("2 / Street-light records and delayed closures", priorities[1]["observed"],
         "Possible workflow or linked-ticket conventions need confirmation. DOT should audit contradictory dates first, then review Manhattan long-duration cases and the Bronx/Queens open queues by repair dependency."),
        ("3 / Rising missed-collection demand", priorities[2]["observed"],
         f"Changes in exposure, reporting or service delivery could explain growth. DSNY should compare ZIP {c['collection_zip'].zip_code} reports with route completion, schedules and problem details before changing resources."),
    ]
    limits = ("Closure is administrative, not proof of a fix. ZIP recurrence is not proof of repeated incidents. "
              "The 30-day window is analytical, not an SLA; inconsistent or unknown outcomes are excluded. "
              "Severity and exposure differ; agency rankings, staffing needs and savings are not estimated.")
    md = f"# Executive recommendation memo\n\nTo: NYC service operations managers\n\nDate: {date}\n\n{intro}\n"
    for title, observed, followup in short:
        md += f"\n## {title}\n\n**Observed:** {observed}\n\n**Hypotheses and follow-up:** {followup}\n"
    md += f"\n**Decision limits:** {limits}\n\nEvidence: official NYC311 capture; SQL 03/04/06/07/09/13/14. Detailed denominators and caveats: findings.md.\n"
    (root / "reports/executive_memo.md").write_text(md, encoding="utf-8")
    body = ParagraphStyle("Body", fontName="ReportText", fontSize=9, leading=12.1, textColor=colors.HexColor(NAVY), spaceAfter=5)
    title_style = ParagraphStyle("Title", parent=body, fontName="ReportText-Bold", fontSize=21, leading=24, spaceAfter=12)
    head = ParagraphStyle("Heading", parent=body, fontName="ReportText-Bold", fontSize=11.2, leading=14, textColor=colors.HexColor(TEAL), spaceBefore=9)
    small = ParagraphStyle("Small", parent=body, fontSize=8, leading=10.5)
    story = [Paragraph("NYC 311 / OPERATIONS BRIEF", head), Paragraph("Three investigations<br/>to put on the agenda", title_style),
             Paragraph(f"To: NYC service operations managers &nbsp; | &nbsp; {date}", small), Spacer(1, 7), Paragraph(intro, body)]
    metrics = [[f"{int(k.total_requests):,}", f"{int(k.open_requests):,}", f"{k.closed_pct:.1f}%"],
               ["REQUESTS IN SCOPE", "STILL OPEN AT CAPTURE", "MARKED CLOSED"]]
    t = Table(metrics, colWidths=[2.12*inch]*3)
    t.setStyle(TableStyle([("BACKGROUND", (0,0),(-1,-1), colors.HexColor("#EAF4F3")),
                           ("TEXTCOLOR", (0,0),(-1,-1), colors.HexColor(TEAL)),
                           ("FONTNAME", (0,0),(-1,-1), "ReportText"),
                           ("FONTNAME", (0,0),(-1,0), "ReportText-Bold"), ("FONTSIZE",(0,0),(-1,0),17),
                           ("FONTSIZE",(0,1),(-1,1),7), ("TOPPADDING",(0,0),(-1,0),10),
                           ("BOTTOMPADDING",(0,1),(-1,1),10), ("LEFTPADDING",(0,0),(-1,-1),12)]))
    story += [Spacer(1, 5), t]
    for title, observed, followup in short:
        story += [Paragraph(title, head), Paragraph("<b>Observed:</b> " + html.escape(observed), body),
                  Paragraph("<b>Hypotheses / follow-up:</b> " + html.escape(followup), body)]
    story += [Spacer(1, 4), Paragraph("<b>Decision limits.</b> " + limits, small),
              Paragraph('Source: <link href="https://data.cityofnewyork.us/d/erm2-nwe9" color="#007D79">NYC Open Data / NYC311</link>. '
                        'Evidence: SQL 03/04/06/07/09/13/14; detailed denominators in findings.md. Independent portfolio analysis.', small)]
    doc = SimpleDocTemplate(str(root / "reports/executive_memo.pdf"), pagesize=(612,792),
                            rightMargin=44, leftMargin=44, topMargin=30, bottomMargin=30,
                            title="NYC 311 - Executive recommendation memo", author="Geetanshu Gujre")
    doc.build(story)


def chart_html(fig, key, title, note="", height=370):
    fig.update_layout(template="plotly_white", height=height, font=dict(family="Arial", color=NAVY),
                      margin=dict(l=10, r=15, t=20, b=40), colorway=PALETTE,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", y=-.22))
    fig.update_yaxes(gridcolor="#E7EDF2", zeroline=False, automargin=True)
    fig.update_xaxes(automargin=True)
    figure = fig.to_html(full_html=False, include_plotlyjs=False, div_id=key,
                         config={"responsive": True, "displaylogo": False})
    return f'<article class="chart"><h3>{html.escape(title)}</h3>{figure}<p class="note">{html.escape(note)}</p></article>'


def write_html(root, tables, priorities, c, manifest):
    k, g = c["k"], tables["03_agency_category"]
    m = tables["02_monthly_trends"]
    trend = go.Figure()
    trend.add_scatter(x=m.month, y=m.requests, name="Requests created", mode="lines+markers", line_color=TEAL)
    trend.add_scatter(x=m.month, y=m.still_open_now, name="Of these, still open now", mode="lines", line=dict(color=AMBER, dash="dot"))
    trend.update_yaxes(title="Requests")
    overview = chart_html(trend, "trend", "Monthly demand", "Intake cohorts; still-open counts use status at capture, not historical status.")
    overview += chart_html(px.bar(g.sort_values("requests"), x="requests", y="complaint_type", orientation="h",
                                  labels={"requests": "Requests", "complaint_type": ""}, color_discrete_sequence=[TEAL]),
                            "workload", "Where the workload sits", "Five selected categories. Volume is not an agency failure rate.")
    long = g.melt(id_vars=["complaint_type", "duration_n"], value_vars=["median_closure_days", "p90_closure_days"], var_name="Measure", value_name="Days")
    long["Measure"] = long.Measure.map({"median_closure_days":"Median", "p90_closure_days":"90th percentile"})
    agency = chart_html(px.bar(long, x="Days", y="complaint_type", orientation="h", color="Measure", barmode="group",
                               labels={"complaint_type":""}, color_discrete_sequence=[TEAL, AMBER], hover_data=["duration_n"]),
                         "durations", "The long tail of recorded closure", "Valid closed records only. Open cases are excluded from closure percentiles.")
    monthly = tables["08_category_trends"]
    fig = px.line(monthly, x="month", y="closed_30d_pct", color="complaint_type", color_discrete_sequence=PALETTE,
                  labels={"month":"Intake month", "closed_30d_pct":"Recorded closure within 30 days (%)", "complaint_type":""}, hover_data=["eligible_30d_n"])
    fig.update_yaxes(range=[0,105])
    agency += chart_html(fig, "thirty", "Equal observation windows", "30 days is an analytical threshold, not an SLA. Click legend items to isolate categories.", 430)
    age = tables["04_backlog_aging"].groupby(["complaint_type","age_band"], as_index=False).open_requests.sum()
    agency += chart_html(px.bar(age, x="open_requests", y="complaint_type", color="age_band", orientation="h",
                               labels={"open_requests":"Still-open requests", "complaint_type":"", "age_band":"Age at capture"}, color_discrete_sequence=PALETTE),
                         "aging", "Legacy backlog by age", "All intake is from 2024–2025. This is not the total current city backlog.")
    borough = tables["05_borough_comparison"]
    geography = chart_html(px.bar(borough, x="requests", y="borough", orientation="h", color_discrete_sequence=[TEAL],
                                  labels={"requests":"Requests", "borough":""}, hover_data=["open_pct"]),
                            "borough", "Demand by borough", "Counts are not normalized for population, infrastructure or reporting propensity.")
    grid = tables["11_map_grid"]
    fig = px.scatter(grid, x="map_lon", y="map_lat", size="requests", color="open_pct", color_continuous_scale="Teal", size_max=26,
                      labels={"map_lon":"Longitude", "map_lat":"Latitude", "open_pct":"Open (%)"}, hover_data=["requests", "open_requests"])
    fig.update_yaxes(scaleanchor="x", scaleratio=1.32)
    geography += chart_html(fig, "geogrid", "Geographic concentration / offline view", f"{int(k.valid_geo_n):,} records have plausible coordinates. 0.005° cells; minimum 10 requests. Pan and zoom to explore.", 460)
    z = tables["06_geographic_persistence"].head(12)
    columns = ["borough","zip_code","complaint_type","requests","open_requests","active_months","months_with_5plus"]
    geography += '<article class="chart full"><h3>Persistent ZIP/category patterns</h3><p class="note">At least 100 requests across 6 months; sorted by volume. ZIPs are postal areas. This does not establish repeated incidents.</p>' + z[columns].to_html(index=False,border=0) + '</article>'
    priorities_html = ""
    for p in priorities:
        priorities_html += f'<article class="priority"><span class="rank">0{p["rank"]}</span><div><h3>{html.escape(p["title"])}</h3>'
        for label, key in [("Observed", "observed"),("Possible explanation", "hypothesis"),("Investigate next", "action")]:
            priorities_html += f'<p><strong>{label}:</strong> {html.escape(p[key])}</p>'
        priorities_html += f'<p class="note">Owner: {html.escape(p["owner"])} · SQL: {html.escape(p["evidence"])}</p></div></article>'
    priority_note = "Analyst judgment based on backlog, volume, persistence and data quality. No staffing, budget, savings or causal impact estimates. See the full memo and findings in the project."
    metrics = [("Requests in scope",f"{int(k.total_requests):,}"), ("Marked closed",f"{k.closed_pct:.1f}%"),
               ("Median closure",f"{k.median_closure_days:.2f} days"), ("Still-open backlog",f"{int(k.open_requests):,}"),
               ("Closed within 30 days",f"{k.closed_30d_pct:.1f}%")]
    cards = "".join(f'<div class="metric"><span>{name}</span><strong>{value}</strong></div>' for name,value in metrics)
    captured = pd.Timestamp(manifest["snapshot_local"]).strftime("%b %d, %Y · %I:%M %p ET")
    html_text = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NYC 311 — Service Accountability &amp; Operations Intelligence</title><style>
*{box-sizing:border-box}body{margin:0;background:#F6F8FB;color:#172B40;font-family:Arial,Helvetica,sans-serif;font-size:14px;line-height:1.5}
header{background:#142B40;color:white;padding:30px max(28px,calc((100vw - 1390px)/2));border-bottom:5px solid #14A39A}
.eyebrow{color:#74D6CF;font-size:11px;font-weight:700;letter-spacing:2.2px}h1{font-size:31px;line-height:1.2;margin:12px 0}header p{margin:8px 0 0;color:#C6D7E3}
main{max-width:1450px;margin:auto;padding:25px 28px}nav{display:flex;gap:6px;flex-wrap:wrap;border-bottom:1px solid #D7E2E9;padding-bottom:12px;margin-bottom:20px}
button{font:inherit;font-weight:bold;padding:11px 17px;cursor:pointer;border:1px solid #D7E2E9;background:white;border-radius:7px;color:#40576B}
button.active{color:white;background:#007D79;border-color:#007D79}button:focus-visible{outline:3px solid #C76B23}
.metrics{display:grid;grid-template-columns:repeat(5,1fr);gap:14px}.metric{background:white;border:1px solid #DFE7EE;border-radius:10px;padding:18px}.metric span{display:block;font-size:12px;color:#53677B}.metric strong{display:block;color:#007D79;font-size:28px;margin-top:6px}
.note{font-size:12px;color:#607184}.banner{background:#EAF4F3;border-left:3px solid #007D79;padding:12px 16px;margin:20px 0}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}.chart{min-width:0;background:white;border:1px solid #DFE7EE;border-radius:10px;padding:18px;overflow:auto}h3{font-size:17px;margin:0 0 10px}.chart p{margin-bottom:0}.full{grid-column:1/-1}
.panel{display:none}.panel.active{display:block}.priority{display:flex;gap:22px;padding:23px;background:white;border:1px solid #DFE7EE;border-radius:10px;margin-bottom:16px}.priority p{margin:8px 0}.rank{font-size:28px;font-weight:bold;color:#007D79}
table{width:100%;border-collapse:collapse;font-size:12px}th,td{text-align:left;padding:10px;border-bottom:1px solid #E3EBF1}th{background:#F0F5F8}
footer{margin-top:25px;padding-top:15px;border-top:1px solid #D7E2E9;color:#607184;font-size:12px}a{color:#007D79}
@media(max-width:900px){.metrics{grid-template-columns:repeat(2,1fr)}.grid{grid-template-columns:1fr}h1{font-size:25px}.full{grid-column:auto}main{padding:18px 14px}}
</style><script>""" + get_plotlyjs() + """</script></head><body>
<header><div class="eyebrow">NYC 311 / PUBLIC SERVICE OPERATIONS</div><h1>Service Accountability &amp; Operations Intelligence</h1>
<p>Complete 2024–2025 intake · Five selected categories · All boroughs</p></header><main>
""" + f'<p class="note">Status captured {captured}. Full-cohort snapshot with interactive charts; use the included Streamlit app for agency, category, borough and month filters. No installation or internet required for this file.</p>' + """
<nav aria-label="Dashboard pages"><button class="active" data-page="overview">01 Executive Overview</button><button data-page="agency">02 Agency Performance</button><button data-page="geography">03 Geographic Investigation</button><button data-page="priorities">04 Operational Priorities</button></nav>
""" + f'<section id="overview" class="panel active"><div class="metrics">{cards}</div><p class="note">Open {k.open_pct:.2f}% · Unknown status {int(k.unknown_status_requests)} · Closure-time n={int(k.duration_n):,} · P90 {k.p90_closure_days:.2f} days · 30-day eligible n={int(k.eligible_30d_n):,}</p><div class="banner">Closure is an administrative status, not proof of a fix. The backlog covers selected 2024–2025 intake only.</div><div class="grid">{overview}</div></section>' + \
        f'<section id="agency" class="panel"><div class="banner">Case mix differs across agencies. Compare the same service category over time or across boroughs; do not interpret these charts as an efficiency league table.</div><div class="grid">{agency}</div></section>' + \
        f'<section id="geography" class="panel"><div class="banner">Use concentrations to choose follow-up investigations. Repeated reports in a ZIP do not establish repeated incidents or per-capita risk.</div><div class="grid">{geography}</div></section>' + \
        f'<section id="priorities" class="panel">{priorities_html}<p class="note">{priority_note}</p></section>' + """
<footer>Source: <a href="https://data.cityofnewyork.us/d/erm2-nwe9">NYC Open Data / NYC311</a> · Independent portfolio analysis, no City affiliation. Exact capture, SQL, calculations, caveats and tests are included in the project ZIP.</footer></main>
<script>document.querySelectorAll('nav button').forEach(button=>button.addEventListener('click',()=>{document.querySelectorAll('.panel, nav button').forEach(el=>el.classList.remove('active'));button.classList.add('active');const panel=document.getElementById(button.dataset.page);panel.classList.add('active');panel.querySelectorAll('.js-plotly-plot').forEach(el=>Plotly.Plots.resize(el));}));</script>
</body></html>"""
    (root / "reports/dashboard_snapshot.html").write_text(html_text, encoding="utf-8")


def report(root=ROOT):
    manifest = json.loads((root / "data/source/capture_manifest.json").read_text())
    tables, priorities, context = evidence(root)
    write_findings(root, tables, priorities, context, manifest)
    write_memo(root, priorities, context, manifest)
    write_html(root, tables, priorities, context, manifest)
    print("Created findings, priorities, one-page memo and interactive HTML snapshot.")


if __name__ == "__main__":
    report()
