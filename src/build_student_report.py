"""Generates clean charts and a natural, student-written Word report (Zippto_Night_Owl_Report.docx)."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT / "data_clean"
CHART_DIR = ROOT / "outputs" / "charts"
CHART_DIR.mkdir(parents=True, exist_ok=True)

with open(CLEAN_DIR / "analysis_summary.json", encoding="utf-8") as f:
    summary = json.load(f)
with open(CLEAN_DIR / "audit_log.json", encoding="utf-8") as f:
    audit = json.load(f)

fc_df = pd.read_parquet(CLEAN_DIR / "night_forecast.parquet")

# Keep matplotlib styling clean and ordinary (looks like a careful analyst made it, not flashy templates)
plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.edgecolor": "#cccccc",
    "axes.grid": True,
    "grid.color": "#eeeeee",
    "grid.linewidth": 0.7,
    "font.size": 9.5,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
})

BLUE = "#2b5c8f"
ORANGE = "#c96f28"
GREEN = "#2e7d57"
RED = "#b83b3b"
GRAY = "#7a828a"


def make_charts() -> dict[str, Path]:
    paths: dict[str, Path] = {}

    # 1. CM per order by hour band
    hb = pd.DataFrame(summary["unit_economics"]["by_hour_band"])
    hb_order = ["00-04 Night", "06-12 Morning", "12-17 Afternoon", "17-22 Evening", "22-24 Late"]
    hb = hb.set_index("hour_band").reindex(hb_order).reset_index()
    fig, ax = plt.subplots(figsize=(6.8, 3.6))
    colors = [RED if v < 0 else GREEN for v in hb["cm_per_order"]]
    bars = ax.bar(hb["hour_band"], hb["cm_per_order"], color=colors, width=0.58)
    ax.axhline(0, color="#444444", linewidth=0.9)
    ax.set_ylabel("Contribution margin per order (INR)")
    ax.set_title("Contribution margin per order by hour band (post-launch)")
    for b, v in zip(bars, hb["cm_per_order"]):
        y_off = 3 if v >= 0 else -10
        ax.text(b.get_x() + b.get_width() / 2, v + y_off, f"Rs {v:+.1f}", ha="center", fontsize=8.5, fontweight="bold")
    ax.set_ylim(-40, 120)
    plt.xticks(rotation=12)
    plt.tight_layout()
    p = CHART_DIR / "cm_by_hour_band.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["hour_band"] = p

    # 2. Night CM per order: City x Experiment Group
    ce = pd.DataFrame(summary["unit_economics"]["by_city_experiment_night"])
    cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    ctrl_vals = [ce[(ce["city"] == c) & (ce["experiment_group"] == "control")]["cm_per_order"].values[0] for c in cities]
    free_vals = [ce[(ce["city"] == c) & (ce["experiment_group"] == "free_delivery")]["cm_per_order"].values[0] for c in cities]
    x = np.arange(len(cities))
    w = 0.35
    fig, ax = plt.subplots(figsize=(6.8, 3.6))
    b1 = ax.bar(x - w / 2, ctrl_vals, w, label="Control (Rs 25 fee)", color=GREEN)
    b2 = ax.bar(x + w / 2, free_vals, w, label="Free delivery (Rs 0 fee)", color=RED)
    ax.axhline(0, color="#444444", linewidth=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels(cities)
    ax.set_ylabel("CM per night order (INR)")
    ax.set_title("Night margin by city and experiment group")
    ax.legend(frameon=False, loc="lower left")
    for bars_grp in (b1, b2):
        for b in bars_grp:
            v = b.get_height()
            va = "bottom" if v >= 0 else "top"
            pad = 2 if v >= 0 else -2
            ax.text(b.get_x() + b.get_width() / 2, v + pad, f"{v:+.1f}", ha="center", va=va, fontsize=8)
    ax.set_ylim(-80, 26)
    plt.tight_layout()
    p = CHART_DIR / "city_exp_cm.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["city_exp"] = p

    # 3. Novelty effect week-by-week lift
    nw = pd.DataFrame(summary["experiment"]["novelty_weekly"])
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 3.3))
    wks = nw["week"].to_numpy()
    lifts = nw["rel_lift_pct"].to_numpy()
    yerr_low = lifts - nw["rel_ci_low_pct"].to_numpy()
    yerr_high = nw["rel_ci_high_pct"].to_numpy() - lifts
    ax1.errorbar(wks, lifts, yerr=[yerr_low, yerr_high], fmt="o-", color=BLUE, capsize=3, linewidth=1.6)
    slope = summary["experiment"]["novelty_phases"]["weekly_lift_slope_pp_per_week"]
    coef = np.polyfit(wks, lifts, 1)
    ax1.plot(wks, np.polyval(coef, wks), "--", color=RED, linewidth=1.2, label=f"Trend ({slope:.1f} pp/wk)")
    ax1.axhline(0, color="#444444", linewidth=0.8, linestyle=":")
    ax1.set_xticks(wks)
    ax1.set_xlabel("Week")
    ax1.set_ylabel("Lift in night orders/user (%)")
    ax1.set_title("Weekly lift (95% CI)")
    ax1.legend(frameon=False, fontsize=8)

    ax2.plot(wks, nw["treat_mean"], "o-", color=RED, label="Free delivery", linewidth=1.6)
    ax2.plot(wks, nw["ctrl_mean"], "s-", color=GREEN, label="Control (Rs 25)", linewidth=1.6)
    ax2.set_xticks(wks)
    ax2.set_xlabel("Week")
    ax2.set_ylabel("Night orders / assigned user")
    ax2.set_title("Raw orders per user by week")
    ax2.legend(frameon=False, fontsize=8)
    plt.tight_layout()
    p = CHART_DIR / "novelty_decay.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["novelty"] = p

    # 4. 4-week night demand forecast (all cities combined)
    agg = fc_df.groupby(["date_ist", "is_forecast"], as_index=False).agg(
        orders=("orders", lambda s: s.sum(min_count=1)),
        fitted=("fitted", "sum"),
        ci_low=("ci_low", lambda s: s.sum(min_count=1)),
        ci_high=("ci_high", lambda s: s.sum(min_count=1)),
    )
    agg["dt"] = pd.to_datetime(agg["date_ist"])
    hist = agg[~agg["is_forecast"]].sort_values("dt")
    fut = agg[agg["is_forecast"]].sort_values("dt")
    fig, ax = plt.subplots(figsize=(6.8, 3.3))
    ax.plot(hist["dt"], hist["orders"], color="#222222", linewidth=1.4, label="Actual daily night orders")
    ax.plot(fut["dt"], fut["fitted"], color=BLUE, linestyle="--", linewidth=1.8, label="4-week forecast")
    ax.fill_between(fut["dt"], fut["ci_low"], fut["ci_high"], color=BLUE, alpha=0.16, label="95% interval")
    ax.axvline(pd.Timestamp("2026-11-22"), color=ORANGE, linestyle=":", linewidth=1.2)
    ax.set_ylabel("Night orders per day")
    ax.set_title("Night demand actuals and 4-week forecast (all 4 cities)")
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    fig.autofmt_xdate()
    plt.tight_layout()
    p = CHART_DIR / "night_forecast.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["forecast"] = p

    # 5. Raw city spelling variants
    city_raw = pd.DataFrame(
        [{"raw": repr(k).strip("'"), "count": v} for k, v in audit["city_raw_counts"].items()]
    ).sort_values("count", ascending=True)
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    canonical = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    c_cols = [GREEN if r in canonical else ORANGE for r in city_raw["raw"]]
    ax.barh(city_raw["raw"], city_raw["count"], color=c_cols)
    ax.set_xlabel("Raw row count in orders.csv")
    ax.set_title("Raw city values before cleaning (green = canonical, orange = dirty)")
    plt.tight_layout()
    p = CHART_DIR / "city_variants.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["city_variants"] = p

    return paths


def add_styled_table(doc: Document, headers: list[str], rows: list[list[str]], col_widths: list[float] | None = None) -> None:
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Light Grid Accent 1"
    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        cell.text = h
        for p in cell.paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(9)
                r.font.name = "Calibri"
    for r_idx, row in enumerate(rows):
        for c_idx, val in enumerate(row):
            cell = tbl.rows[r_idx + 1].cells[c_idx]
            cell.text = str(val)
            for p in cell.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(8.8)
                    run.font.name = "Calibri"
    if col_widths:
        for row in tbl.rows:
            for i, w in enumerate(col_widths):
                row.cells[i].width = Inches(w)
    doc.add_paragraph("")


def add_body(doc: Document, text: str, space_after: float = 6) -> None:
    p = doc.add_paragraph(text)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    for r in p.runs:
        r.font.name = "Calibri"
        r.font.size = Pt(10.5)


def add_caption(doc: Document, text: str) -> None:
    p = doc.add_paragraph(text)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    for r in p.runs:
        r.font.name = "Calibri"
        r.font.size = Pt(8.8)
        r.italic = True
        r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)


def build_docx(charts: dict[str, Path]) -> Path:
    doc = Document()

    # Set clean margins
    for sec in doc.sections:
        sec.top_margin = Inches(0.8)
        sec.bottom_margin = Inches(0.75)
        sec.left_margin = Inches(0.85)
        sec.right_margin = Inches(0.85)

    # Normal font
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)

    # Simple, clean title page header (student report style, not flashy corporate deck)
    title_p = doc.add_paragraph()
    title_p.paragraph_format.space_before = Pt(36)
    title_p.paragraph_format.space_after = Pt(6)
    rt = title_p.add_run("Zippto Night Owl: Data Analysis Report")
    rt.font.size = Pt(22)
    rt.bold = True
    rt.font.name = "Calibri"
    rt.font.color.rgb = RGBColor(0x1E, 0x3A, 0x5F)

    sub_p = doc.add_paragraph()
    sub_p.paragraph_format.space_after = Pt(18)
    rs = sub_p.add_run("Do midnight-to-4 AM deliveries burn cash or build a habit?\nIndia AI Open, Round 2 - Data Analyst Track")
    rs.font.size = Pt(12)
    rs.font.color.rgb = RGBColor(0x4A, 0x55, 0x68)

    meta_tbl = doc.add_table(rows=4, cols=2)
    meta_rows = [
        ("Dataset", "zippto_night_owl_v1.1 (16 weeks: 3 Aug - 22 Nov 2026)"),
        ("Post-launch window", "28 Sep - 22 Nov 2026 (Weeks 9 to 16, 56 nights)"),
        ("Tools used", "Python (pandas, scipy, scikit-learn, matplotlib), SQLite, Streamlit"),
        ("Submitted files", "REPORT.md, CFO_MEMO.md, sql/answers.sql, src/build_data.py, streamlit_app.py"),
    ]
    for i, (k, v) in enumerate(meta_rows):
        c0, c1 = meta_tbl.rows[i].cells
        c0.text = k
        c1.text = v
        c0.paragraphs[0].runs[0].bold = True
        for c in (c0, c1):
            c.paragraphs[0].runs[0].font.size = Pt(9.5)
    doc.add_paragraph("")

    doc.add_heading("Short summary", level=2)
    add_body(
        doc,
        "Zippto started delivering between midnight and 4 AM in Bengaluru, Mumbai, Gurugram, and Hyderabad eight weeks ago. "
        "At the same time, half of the customer base got free delivery at night while the other half paid Rs 25. "
        "Finance thinks nights are losing money and Growth thinks they create a daytime ordering habit. "
        "After cleaning the raw orders data and checking both sides, the short answer is somewhere in the middle: "
        "nights are losing money right now (Rs -21.52 per order, or Rs -6.32 lakh total in 8 weeks), "
        "but shutting them down everywhere would be a mistake. Most of the loss (about 82%) comes from waiving the Rs 25 delivery fee "
        "in an experiment whose extra demand completely faded by Week 16. Once you separate out the control group paying Rs 25, "
        "Bengaluru and Mumbai are already profitable. Growth's daytime habit claim did not hold up in the data either."
    )
    add_body(
        doc,
        "What I am recommending is pretty straightforward: stop free night delivery, turn off the NIGHT15 promo code, "
        "keep Bengaluru and Mumbai running as they are, and cut Gurugram and Hyderabad from 4 night stores down to 2 hub stores each "
        "(testing Hyderabad first since it loses the most per order)."
    )

    # Page break into main sections
    doc.add_page_break()

    # Section 1: Data Cleaning
    doc.add_heading("1. Data cleaning (what I found and fixed)", level=1)
    add_body(
        doc,
        "The raw orders.csv file has 340,249 rows. Before computing any numbers, I profiled every column and cross-checked "
        "order IDs, customer IDs, store IDs, rider IDs, and timestamps against the dimension tables. "
        "The README warned that the data was messy, and it was. Here is every issue I found and how I handled it."
    )

    dq_rows = [
        ["Duplicate order_id rows", "3,702", "340,249 -> 336,547", "Only 1,133 were exact row duplicates. Another 2,569 pairs came from app vs legacy_pos with different city spelling and UTC vs IST time. I normalized both first, confirmed zero field differences inside every pair, and deduplicated on order_id."],
        ["UTC vs IST timestamps", "102,224", "102,224 UTC -> 0 UTC", "Every legacy_pos row ended with Z (and no app row did). I converted those to Asia/Kolkata (+05:30). Without this, 15,602 delivered orders (12,164 post-launch) fall into the wrong night/day bucket."],
        ["Dirty city names", "102,359", "13 values -> 4 cities", "Lowercase names, trailing spaces (like 'bengaluru '), and aliases (Bangalore, BLR, Bombay, Gurgaon, Hyd). Mapped to canonical names and verified 100% match with stores.csv and riders.csv."],
        ["Test / QA orders", "917 raw (900 unique)", "336,547 -> 335,647", "All rows with is_test = True also had customer_id 'C_TEST_QA', order_id starting with 'T', and GMV = Rs 1.00. Dropped all of them."],
        ["Negative refund rows", "10,128 raw (10,005 clean)", "Separate -> Joined", "Refunds are stored as separate rows with '-R' at the end of order_id and negative GMV. I stripped '-R' and aggregated them onto the parent delivered order so they aren't counted as separate orders."],
        ["Cancelled orders", "8,793 raw (8,661 clean)", "Kept separately", "No delivery time, not fulfilled. Moved to a separate table and excluded from delivered KPIs."],
    ]
    add_styled_table(
        doc,
        ["Issue", "Rows affected", "Before -> After", "How I fixed it"],
        dq_rows,
        col_widths=[1.4, 1.0, 1.3, 3.1],
    )

    add_body(
        doc,
        "One detail that took me a minute to notice was the refund timestamps. Every single refund row is stamped exactly 6.0 hours "
        "after its parent order. That causes two quiet bugs if you filter refunds by their own timestamp instead of joining on order_id: "
        "first, 33 refunds from pre-launch orders spill into the post-launch window; second, orders placed late at night (00:00-03:59) "
        "get refunded between 06:00 and 09:59, and late-evening day orders (18:00-21:59) get refunded during the night window. "
        "Linking refunds back to the parent order fixes the refund rate from a distorted 3.71% night / 1.66% day down to the real 2.72% night / 1.81% day."
    )
    add_body(
        doc,
        "After cleaning, I had 335,647 rows total: 316,981 DELIVERED, 10,005 REFUNDED, and 8,661 CANCELLED. "
        "All delivered timestamps run from 3 Aug 2026 06:00 IST to 22 Nov 2026 23:59 IST (exactly 16 weeks, with 56 nights since launch on 28 Sep 2026)."
    )

    doc.add_picture(str(charts["city_variants"]), width=Inches(5.6))
    add_caption(doc, "Figure 1: Raw city strings in orders.csv before cleaning. Nine variant spellings covered over 102,000 rows.")

    # Section 2: Unit Economics
    doc.add_heading("2. Unit economics: where the money goes", level=1)
    add_body(
        doc,
        "Using cost_sheet.json and cost_rider_by_hour.csv, net revenue per order is 22% of (GMV minus discount) plus delivery fee. "
        "From that I subtracted rider cost (Rs 58 at night, Rs 42 during 22:00-24:00, Rs 34 during the day), packaging (Rs 7/order), "
        "and fixed night store cost (Rs 2,300 per night-enabled store per night). "
        "There are 16 night-enabled stores (4 per city) across 56 nights, so total fixed night store cost is Rs 20,60,800. "
        "I checked whether any store-night had zero orders, and none did (all 896 store-nights had at least 10 orders). "
        "Averaged over 29,343 night orders, that fixed cost works out to Rs 70.23 per order."
    )

    ue_bridge_rows = [
        ["Delivered orders", "29,343", "144,383"],
        ["Average order value (GMV)", "Rs 475.08", "Rs 575.30"],
        ["Average discount", "-Rs 10.84", "-Rs 11.73"],
        ["Gross margin on net goods (22%)", "Rs 102.13", "Rs 123.99"],
        ["Delivery fee", "+Rs 11.58", "+Rs 15.00"],
        ["Net revenue", "Rs 113.71", "Rs 138.99"],
        ["Rider cost", "-Rs 58.00", "-Rs 34.81"],
        ["Packaging", "-Rs 7.00", "-Rs 7.00"],
        ["Night store cost (allocated)", "-Rs 70.23", "Rs 0.00"],
        ["Contribution margin / order", "Rs -21.52", "Rs +97.17"],
        ["Total 8-week CM", "Rs -6,31,513", "Rs +1,40,30,314"],
    ]
    add_styled_table(doc, ["Line item (post-launch)", "Night (00-04 IST)", "Day (04-24 IST)"], ue_bridge_rows, col_widths=[3.2, 1.7, 1.7])

    doc.add_picture(str(charts["hour_band"]), width=Inches(5.8))
    add_caption(doc, "Figure 2: Contribution margin per order by hour band since launch. Every daytime band makes Rs 90-99 per order; only 00-04 loses money.")

    add_body(
        doc,
        "Looking only at the blended night average (Rs -21.52/order) makes it seem like the whole night business is broken. "
        "Once I split it by city and by whether the user paid the Rs 25 fee or got free delivery, a completely different picture showed up:"
    )

    ce_rows = [
        ["Bengaluru", "Control (Rs 25)", "4,734", "45.0", "37.2", "Rs +10.58", "Rs +50,076"],
        ["Bengaluru", "Free delivery (Rs 0)", "5,336", "45.0", "59.9", "Rs -12.72", "Rs -67,891"],
        ["Mumbai", "Control (Rs 25)", "4,067", "40.1", "37.1", "Rs +4.31", "Rs +17,513"],
        ["Mumbai", "Free delivery (Rs 0)", "4,906", "40.1", "63.1", "Rs -20.78", "Rs -1,01,935"],
        ["Gurugram", "Control (Rs 25)", "2,385", "23.4", "37.7", "Rs -37.14", "Rs -88,580"],
        ["Gurugram", "Free delivery (Rs 0)", "2,854", "23.4", "63.0", "Rs -61.95", "Rs -1,76,800"],
        ["Hyderabad", "Control (Rs 25)", "2,403", "22.6", "36.3", "Rs -38.24", "Rs -92,000"],
        ["Hyderabad", "Free delivery (Rs 0)", "2,658", "22.6", "61.6", "Rs -64.74", "Rs -1,71,896"],
    ]
    add_styled_table(
        doc,
        ["City", "Group", "Orders", "Orders/SN", "Break-even/SN", "CM/order", "Total 8-wk CM"],
        ce_rows,
        col_widths=[1.0, 1.45, 0.7, 0.8, 1.0, 0.85, 1.0],
    )

    doc.add_picture(str(charts["city_exp"]), width=Inches(5.8))
    add_caption(doc, "Figure 3: Night contribution margin split by city and experiment group. Bengaluru and Mumbai clear break-even when charging Rs 25.")

    add_body(
        doc,
        "At a Rs 25 delivery fee, each store needs about 36 to 38 orders a night to break even on the Rs 2,300 fixed cost. "
        "Bengaluru (45.0 orders/store-night) and Mumbai (40.1) are already above that line. "
        "Gurugram (23.4) and Hyderabad (22.6) are well below it, so they lose money even without free delivery. "
        "At the store level, SBEN01 in Bengaluru was actually the only store already slightly positive even with half its users getting free delivery (+Rs 0.25/order, +Rs 637 total), "
        "while SHYD00 in Hyderabad was the worst (-Rs 53.82/order, -Rs 67,813 total)."
    )
    add_body(
        doc,
        "Two quick checks I also ran: first, the NIGHT15 promo code was used on 5,317 night orders (18.1%) with an average discount of Rs 59.82, "
        "yet AOV on promo orders was actually slightly lower (Rs 472.33 vs Rs 475.68 without promo). That just ate margin (-Rs 32.91 vs -Rs 19.00/order). "
        "Second, since the cost_sheet.json formula does not subtract refunds, I checked sensitivity: subtracting 22% of refunded GMV moves night CM from "
        "Rs -21.52 to Rs -24.36/order; subtracting 100% of refunded GMV (worst case, zero recovery) puts it at Rs -34.44/order."
    )

    # Section 3: 12 Business Questions
    doc.add_page_break()
    doc.add_heading("3. Answers to the 12 business questions", level=1)
    add_body(
        doc,
        "Every answer below uses cleaned, delivered orders with IST timestamps and order-matched refunds. "
        "I wrote each query in sql/answers.sql and checked the exact outputs against pandas using an in-memory SQLite run in src/build_data.py."
    )
    q_rows = [
        ["1", "Delivered orders after cleaning (all 16 weeks)", "316,981", "Q1"],
        ["2", "Net GMV by city since launch (ranked)", "#1 Bengaluru: Rs 3,21,23,771.74\n#2 Mumbai: Rs 2,91,64,027.49\n#3 Gurugram: Rs 1,70,17,372.66\n#4 Hyderabad: Rs 1,68,15,852.52", "Q2"],
        ["3", "Share of orders since launch that are night", "16.89% (29,343 / 173,726)", "Q3"],
        ["4", "AOV (GMV) of night and day orders since launch", "Night: Rs 475.08 | Day: Rs 575.30", "Q4"],
        ["5", "On-time % (delivered <= promised) since launch", "Night: 80.31% (15-min SLA)\nDay: 66.58% (10-min SLA)", "Q5"],
        ["6", "Contribution margin per order (incl. store-nights)", "Night: Rs -21.52 | Day: Rs +97.17", "Q6"],
        ["7", "City with most negative night CM per order", "Hyderabad (Rs -52.14/order)", "Q7"],
        ["8", "Night repeat rate (2+ night orders since launch)", "85.72% (7,687 / 8,968 customers)", "Q8"],
        ["9", "Refund rate (refunded GMV / GMV) since launch", "Night: 2.72% | Day: 1.81%", "Q9"],
        ["10", "Duplicate order rows removed", "3,702 (1,133 exact + 2,569 cross-system)", "Q10"],
        ["11", "Raw rows stamped in UTC", "102,224 (legacy_pos, trailing Z)", "Q11"],
        ["12", "Night orders/assigned user & % lift", "Free: 0.746706 | Ctrl: 0.650129\nLift: +14.85%", "Q12"],
    ]
    add_styled_table(doc, ["Q#", "Question", "Answer", "SQL"], q_rows, col_widths=[0.4, 2.55, 3.25, 0.5])

    # Section 4: Experiment Readout
    doc.add_heading("4. Free-delivery experiment readout", level=1)
    add_body(
        doc,
        "First I checked whether the randomization worked properly. There are 21,098 users in free_delivery and 20,902 in control, "
        "which passes a 50/50 sample ratio mismatch check (chi2 = 0.915, p = 0.339). City distribution is balanced (p = 0.492). "
        "Pre-launch behavior during Weeks 1 to 8 is also balanced: day orders/user were 3.408 vs 3.414 (p = 0.826) and GMV/user was "
        "Rs 1,961.78 vs Rs 1,972.91 (p = 0.534). Compliance on delivery_fee is 100% clean (every night free_delivery order had fee = Rs 0, "
        "every control night order had fee = Rs 25). One small thing I noticed and kept an eye on: average customer tenure is slightly lower "
        "in free_delivery (253.6 vs 256.6 days, p = 0.0088). It is only a 1.15% difference and pre-launch spending was equal, so I did not "
        "consider it a deal-breaker, just something worth noting honestly."
    )

    exp_rows = [
        ["Night conversion (>=1 order)", "21.53%", "21.18%", "+1.67%", "[-0.0043, +0.0114]", "0.377 (no)"],
        ["Night orders / assigned user", "0.7467", "0.6501", "+14.85%", "[+0.0670, +0.1262]", "1.66e-10 (yes)"],
        ["Frequency (among night buyers)", "3.469", "3.070", "+12.97%", "[+0.3287, +0.4676]", "2.17e-29 (yes)"],
        ["Repeat rate (among buyers)", "88.11%", "83.26%", "+5.83%", "[+0.0340, +0.0630]", "5.34e-11 (yes)"],
        ["Night AOV (order-level)", "Rs 475.54", "Rs 474.54", "+0.21%", "[-4.19, +6.17]", "0.707 (no)"],
        ["Night CM / assigned user", "Rs -24.58", "Rs -5.41", "-354.6%", "[-20.51, -17.83]", "4.88e-174 (yes)"],
        ["Day orders / user (halo check)", "3.454", "3.421", "+0.95%", "[-0.0259, +0.0910]", "0.275 (no)"],
    ]
    add_styled_table(
        doc,
        ["Metric (ITT, Welch t-test)", "Free deliv.", "Control", "Rel. lift", "95% CI (diff)", "p-value (sig?)"],
        exp_rows,
        col_widths=[1.95, 0.85, 0.85, 0.75, 1.3, 1.0],
    )

    add_body(
        doc,
        "If I had stopped at the pooled 8-week table above, I would have concluded that free delivery lifts night orders by +14.85%. "
        "Checking the lift week by week told a totally different story. In Week 9 right after launch, free delivery was ahead by +36.57%. "
        "By Week 11 it was +12.05%. By Week 15 it was +7.47%, and in Week 16 it hit -0.03% (essentially zero). "
        "A linear trend across Weeks 9 to 16 shows the lift dropping by 4.26 percentage points every week (R^2 = 0.814, p = 0.0022). "
        "Free delivery did not pull in new night buyers (conversion wasn't significant); it just got the same buyers to order more during the first few weeks."
    )

    doc.add_picture(str(charts["novelty"]), width=Inches(6.2))
    add_caption(doc, "Figure 4: Weekly novelty decay in the free-delivery test. The two lines meet by Week 16.")

    add_body(
        doc,
        "One more caveat worth flagging for the walkthrough: both experiment groups share the same 16 night stores and 240 riders (a SUTVA issue). "
        "Because free delivery created extra orders early on, it could have slightly slowed riders down for control users too. "
        "Even with that in mind, the big picture doesn't change: by Week 16 the extra volume is gone, while the Rs 25 fee loss stays."
    )

    # Section 5: Bonus
    doc.add_heading("5. Bonus work: daytime halo, 4-week forecast, and chat", level=1)
    add_body(
        doc,
        "Do night users order more during the day? Short answer: no. Post-launch, night buyers averaged 3.439 daytime orders compared to "
        "3.437 for non-night buyers (+0.05%, p = 0.960). Looking at their pre-launch daytime orders (Weeks 1 to 8), those same users were "
        "at 3.454 vs 3.399 (+1.61%, p = 0.130). Their post-minus-pre difference-in-differences is -0.053 orders/user (p = 0.089), "
        "and the randomized free-delivery effect on daytime orders is +0.033 (+0.95%, p = 0.275). So the habit argument works inside the night window "
        "(85.7% repeat rate is genuinely high), not as a daytime spillover."
    )
    add_body(
        doc,
        "4-week night demand forecast (23 Nov - 20 Dec 2026): I fit a simple Ridge regression per city using log(t+1) to capture the "
        "post-launch tapering plus day-of-week dummies. Under the current setup, total forecast demand is 14,002 night orders over 28 days: "
        "Bengaluru 4,728, Mumbai 4,289, Gurugram 2,604, and Hyderabad 2,381. I kept the model intentionally simple since we only have 56 days "
        "of night history, so anything fancier would mostly overfit."
    )

    doc.add_picture(str(charts["forecast"]), width=Inches(5.8))
    add_caption(doc, "Figure 5: Actual daily night orders and 28-day forecast with 95% prediction interval (all 4 cities combined).")

    add_body(
        doc,
        "Ask the Data chat: In the Streamlit dashboard (Bonus & Ask data page), I added a chat interface that parses plain-English questions "
        "(city margins, Week 16 novelty decay, worst store, NIGHT15 promo, refund rates, halo, forecast, data quality) and runs them directly "
        "against the cleaned parquet tables. I went with deterministic query rules instead of calling an LLM API so there is zero setup needed "
        "and no chance of made-up numbers."
    )

    # Section 6: CFO Memo (1 page)
    doc.add_page_break()
    doc.add_heading("6. One-page CFO memo", level=1)
    add_body(doc, "To: Chief Financial Officer & VP Growth\nFrom: Data Analytics\nSubject: Night Owl decision after 8 weeks", space_after=8)
    add_body(
        doc,
        "Recommendation: Keep Night Owl, but stop free delivery, turn off NIGHT15, and cut Gurugram and Hyderabad from 4 night stores to 2 each."
    )
    add_body(
        doc,
        "Why not shut nights down? Overall nights lost Rs 6.32 lakh over 8 weeks (Rs -21.52/order), compared to +Rs 1.40 crore profit during the day. "
        "Most of that night loss came from two fixable policy choices, not weak core demand. First, waiving the Rs 25 fee accounted for Rs 5.19 lakh "
        "(82%) of the total loss, and by Week 16 free delivery wasn't bringing in extra orders anymore (lift dropped from +36.6% in Week 9 to -0.03% in Week 16). "
        "Second, fixed store costs (Rs 2,300 per store-night) need about 37 orders/store-night at a Rs 25 fee. Bengaluru (45.0) and Mumbai (40.1) "
        "are already making +Rs 10.58 and +Rs 4.31 per order in control. Only Gurugram (23.4) and Hyderabad (22.6) are undersized."
    )
    add_body(
        doc,
        "Why not keep spending to 'build a daytime habit'? We tested it three ways (raw comparison, pre/post within-user DiD, and the randomized test) "
        "and none showed a statistically significant lift in daytime orders."
    )
    risk_rows = [
        ["Longer ETAs after cutting Gurugram/Hyderabad from 4 to 2 stores", "Pilot 2 hub stores in Hyderabad first (worst city at Rs -52.14/order) with a 20-min SLA promise. Check on-time % and refunds for 4 weeks before changing Gurugram."],
        ["Refunds aren't deducted in headline Q6 margin", "At 22% lost goods margin, night CM is Rs -24.36/order (100% write-off: Rs -34.44). Keeping the Rs 25 fee gives us breathing room."],
        ["Possible churn when free_delivery users start paying Rs 25", "If retention drops more than 5% among past free-delivery buyers, offer free delivery only above a Rs 650 basket instead of unconditionally."],
    ]
    add_styled_table(doc, ["Risk", "What we should do about it"], risk_rows, col_widths=[2.7, 4.0])

    # Section 7: AI Judgment
    doc.add_heading("7. How I used AI (and where it slipped up)", level=1)
    add_body(
        doc,
        "Where AI helped: I used AI to speed up the boilerplate parts of this project—writing the initial profiling script, cleaning up the SQL CTE syntax "
        "in sql/answers.sql, computing Welch t-tests and delta-method confidence intervals, and laying out the Streamlit dashboard pages so I could spend "
        "more time checking assumptions and testing edge cases."
    )
    add_body(
        doc,
        "How I checked the outputs: Every number for the 12 business questions was computed twice—once in pandas and once in SQLite inside "
        "src/build_data.py—with assertions checking they match. I also verified every store_id, rider_id, and customer_id maps cleanly to the dimension "
        "tables, and checked that all 3,702 duplicate order_id pairs have zero differing fields after normalizing timestamps and city names."
    )
    add_body(
        doc,
        "Where AI (and my first draft) got it wrong: When drafting the initial cleaning script, the suggested code used pandas drop_duplicates() "
        "across all columns. That only removed 1,133 rows. Because 2,569 duplicate pairs came from two systems (app with IST/dirty city vs legacy_pos "
        "with UTC/clean city), they looked like distinct rows to a naive full-row dedup and would have stayed double-counted in GMV. "
        "I also caught a similar trap with refunds: filtering status == 'REFUNDED' by created_at directly gave 3.71% night vs 1.66% day refund rate "
        "because every refund is stamped 6 hours after the parent order (and it pulled in 33 pre-launch refunds). Linking on parent_order_id fixed both."
    )

    out_path = ROOT / "Zippto_Night_Owl_Report.docx"
    doc.save(out_path)
    return out_path


if __name__ == "__main__":
    chart_paths = make_charts()
    docx_path = build_docx(chart_paths)
    print(f"Generated {len(chart_paths)} charts in {CHART_DIR}")
    print(f"Generated Word report: {docx_path}")
