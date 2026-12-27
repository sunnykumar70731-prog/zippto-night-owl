"""Generates a 22-24 page, student-voiced Zippto Night Owl Word Report with 12 clean charts & full tables."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT / "data_clean"
CHART_DIR = ROOT / "outputs" / "charts_full"
CHART_DIR.mkdir(parents=True, exist_ok=True)

with open(CLEAN_DIR / "analysis_summary.json", encoding="utf-8") as f:
    summary = json.load(f)
with open(CLEAN_DIR / "audit_log.json", encoding="utf-8") as f:
    audit = json.load(f)

orders_deliv = pd.read_parquet(CLEAN_DIR / "orders_delivered.parquet")
orders_ref = pd.read_parquet(CLEAN_DIR / "orders_refunds.parquet")
orders_canc = pd.read_parquet(CLEAN_DIR / "orders_cancelled.parquet")
fc_df = pd.read_parquet(CLEAN_DIR / "night_forecast.parquet")
user_exp = pd.read_parquet(CLEAN_DIR / "user_experiment.parquet")
sql_text = (ROOT / "sql" / "answers.sql").read_text(encoding="utf-8")

# Plain, crisp academic matplotlib style
plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.edgecolor": "#cccccc",
    "axes.grid": True,
    "grid.color": "#ededed",
    "grid.linewidth": 0.7,
    "font.size": 9,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
})

BLUE = "#2b5c8f"
ORANGE = "#c96f28"
GREEN = "#2e7d57"
RED = "#b83b3b"
GRAY = "#7a828a"
PURPLE = "#625294"


def make_all_charts() -> dict[str, Path]:
    paths: dict[str, Path] = {}
    post = orders_deliv[orders_deliv["since_launch"]]
    pn = post[post["is_night"]]

    # 1. City raw spelling variants
    city_raw = pd.DataFrame(
        [{"raw": repr(k).strip("'"), "count": v} for k, v in audit["city_raw_counts"].items()]
    ).sort_values("count", ascending=True)
    fig, ax = plt.subplots(figsize=(6.6, 3.5))
    canonical = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    ax.barh(city_raw["raw"], city_raw["count"], color=[GREEN if r in canonical else ORANGE for r in city_raw["raw"]])
    ax.set_xlabel("Raw row count in orders.csv")
    ax.set_title("Raw city strings before normalization (13 -> 4 cities)")
    plt.tight_layout()
    p = CHART_DIR / "01_city_variants.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["city_variants"] = p

    # 2. UTC vs IST hourly shift + Refund rate comparison
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 3.2))
    utc_post = post[post["is_utc_raw"]]
    utc_hr = pd.to_datetime(utc_post["created_at"], utc=True).dt.hour.value_counts().reindex(range(24), fill_value=0)
    ist_hr = utc_post["hour_ist"].value_counts().reindex(range(24), fill_value=0)
    ax1.plot(range(24), utc_hr.values, "--", color=RED, label="If left in UTC", linewidth=1.5)
    ax1.plot(range(24), ist_hr.values, "-", color=BLUE, label="Converted to IST", linewidth=1.8)
    ax1.axvspan(0, 3.5, color="#ffe8cc", alpha=0.5, label="Night (00-04)")
    ax1.set_xlabel("Hour of day")
    ax1.set_ylabel("Legacy POS orders (post-launch)")
    ax1.set_title("Effect of UTC->IST conversion")
    ax1.legend(frameon=False, fontsize=7.5)

    cats = ["Night\n(order-matched)", "Night\n(refund ts)", "Day\n(order-matched)", "Day\n(refund ts)"]
    vals = [2.72, 3.71, 1.81, 1.66]
    cols = [BLUE, ORANGE, BLUE, ORANGE]
    bars = ax2.bar(cats, vals, color=cols, width=0.55)
    for b, v in zip(bars, vals):
        ax2.text(b.get_x() + b.get_width() / 2, v + 0.09, f"{v:.2f}%", ha="center", fontsize=8, fontweight="bold")
    ax2.set_ylabel("Refunded GMV / GMV (%)")
    ax2.set_ylim(0, 4.6)
    ax2.set_title("Refund rate: matched vs raw timestamp")
    plt.xticks(fontsize=7.5)
    plt.tight_layout()
    p = CHART_DIR / "02_utc_and_refund_shift.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["utc_refund"] = p

    # 3. CM per order by hour band
    hb = pd.DataFrame(summary["unit_economics"]["by_hour_band"])
    hb_order = ["00-04 Night", "06-12 Morning", "12-17 Afternoon", "17-22 Evening", "22-24 Late"]
    hb = hb.set_index("hour_band").reindex(hb_order).reset_index()
    fig, ax = plt.subplots(figsize=(6.6, 3.3))
    bars = ax.bar(hb["hour_band"], hb["cm_per_order"], color=[RED if v < 0 else GREEN for v in hb["cm_per_order"]], width=0.56)
    ax.axhline(0, color="#444444", linewidth=0.9)
    for b, v in zip(bars, hb["cm_per_order"]):
        ax.text(b.get_x() + b.get_width() / 2, v + (3 if v >= 0 else -9), f"Rs {v:+.1f}", ha="center", fontsize=8.5, fontweight="bold")
    ax.set_ylim(-38, 120)
    ax.set_ylabel("Contribution margin per order (INR)")
    ax.set_title("Contribution margin per order by hour band (post-launch)")
    plt.xticks(rotation=10)
    plt.tight_layout()
    p = CHART_DIR / "03_cm_hour_band.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["hour_band"] = p

    # 4. Single-hour volume and CM dual chart (0..23 IST)
    hr = pd.DataFrame(summary["unit_economics"]["by_hour"]).sort_values("hour_ist")
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.8, 4.3), sharex=True)
    c_bars = [RED if dp == "Night" else BLUE for dp in hr["day_part"]]
    ax1.bar(hr["hour_ist"], hr["orders"], color=c_bars, width=0.72)
    ax1.set_ylabel("Delivered orders")
    ax1.set_title("Post-launch orders and contribution margin by hour (IST)")
    ax2.bar(hr["hour_ist"], hr["cm_per_order"], color=[RED if v < 0 else GREEN for v in hr["cm_per_order"]], width=0.72)
    ax2.axhline(0, color="#444444", linewidth=0.9)
    ax2.set_ylabel("CM / order (INR)")
    ax2.set_xlabel("Hour of day (IST; 04:00-05:59 has zero orders)")
    ax2.set_xticks(range(24))
    plt.tight_layout()
    p = CHART_DIR / "04_hourly_profile.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["hourly"] = p

    # 5. City x Experiment night CM
    ce = pd.DataFrame(summary["unit_economics"]["by_city_experiment_night"])
    cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    ctrl_vals = [ce[(ce["city"] == c) & (ce["experiment_group"] == "control")]["cm_per_order"].values[0] for c in cities]
    free_vals = [ce[(ce["city"] == c) & (ce["experiment_group"] == "free_delivery")]["cm_per_order"].values[0] for c in cities]
    x = np.arange(len(cities))
    w = 0.35
    fig, ax = plt.subplots(figsize=(6.6, 3.3))
    b1 = ax.bar(x - w / 2, ctrl_vals, w, label="Control (Rs 25 fee)", color=GREEN)
    b2 = ax.bar(x + w / 2, free_vals, w, label="Free delivery (Rs 0 fee)", color=RED)
    ax.axhline(0, color="#444444", linewidth=0.9)
    for grp in (b1, b2):
        for b in grp:
            v = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, v + (2 if v >= 0 else -2), f"{v:+.1f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(cities)
    ax.set_ylim(-80, 26)
    ax.set_ylabel("CM per night order (INR)")
    ax.set_title("Night contribution margin by city and experiment group")
    ax.legend(frameon=False, loc="lower left")
    plt.tight_layout()
    p = CHART_DIR / "05_city_exp_cm.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["city_exp"] = p

    # 6. Break-even curve (CM/order vs orders/store-night for Rs 0, 15, 25, 35 fee)
    osn_grid = np.linspace(15, 75, 100)
    avg_aov = float(pn["gmv"].mean())
    avg_disc = float(pn["discount"].mean())
    fig, ax = plt.subplots(figsize=(6.6, 3.4))
    for fee, col, ls in [(0, RED, "-"), (15, ORANGE, "--"), (25, GREEN, "-"), (35, BLUE, "-.")]:
        var_cm = 0.22 * (avg_aov - avg_disc) + fee - 58.0 - 7.0
        cm_curve = var_cm - 2300.0 / osn_grid
        ax.plot(osn_grid, cm_curve, color=col, linestyle=ls, linewidth=1.7, label=f"Fee = Rs {fee} (BE ~{2300/var_cm:.0f}/sn)")
    ax.axhline(0, color="#333333", linewidth=0.9)
    for city, val, ytxt in [("HYD", 22.6, -78), ("GUR", 23.4, -68), ("MUM", 40.1, -68), ("BLR", 45.0, -78)]:
        ax.axvline(val, color="#aaaaaa", linestyle=":", linewidth=1.0)
        ax.text(val, ytxt, city, ha="center", fontsize=8, color="#555555", fontweight="bold")
    ax.set_ylim(-85, 45)
    ax.set_xlabel("Orders per store-night")
    ax.set_ylabel("Night CM per order (INR)")
    ax.set_title("Break-even sensitivity: orders/store-night vs delivery fee")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    plt.tight_layout()
    p = CHART_DIR / "06_breakeven_curve.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["breakeven"] = p

    # 7. Store leaderboard (all 16 night stores)
    st_df = pd.DataFrame(summary["unit_economics"]["by_store_night"]).sort_values("cm_total")
    fig, ax = plt.subplots(figsize=(6.6, 4.2))
    ax.barh(st_df["store_id"], st_df["cm_total"] / 1000.0, color=[GREEN if v >= 0 else RED for v in st_df["cm_total"]])
    ax.axvline(0, color="#333333", linewidth=0.9)
    ax.set_xlabel("Total 8-week night contribution margin (INR thousands)")
    ax.set_title("All 16 night-enabled stores ranked by 8-week CM")
    plt.tight_layout()
    p = CHART_DIR / "07_store_leaderboard.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["stores"] = p

    # 8. Novelty effect week-by-week
    nw = pd.DataFrame(summary["experiment"]["novelty_weekly"])
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 3.3))
    wks = nw["week"].to_numpy()
    lifts = nw["rel_lift_pct"].to_numpy()
    ax1.errorbar(wks, lifts, yerr=[lifts - nw["rel_ci_low_pct"].to_numpy(), nw["rel_ci_high_pct"].to_numpy() - lifts], fmt="o-", color=BLUE, capsize=3, linewidth=1.6)
    coef = np.polyfit(wks, lifts, 1)
    ax1.plot(wks, np.polyval(coef, wks), "--", color=RED, linewidth=1.2, label=f"Slope: {coef[0]:.2f} pp/wk")
    ax1.axhline(0, color="#444444", linewidth=0.8, linestyle=":")
    ax1.set_xticks(wks)
    ax1.set_xlabel("Week")
    ax1.set_ylabel("Relative lift (%)")
    ax1.set_title("Weekly lift (95% CI)")
    ax1.legend(frameon=False, fontsize=8)
    ax2.plot(wks, nw["treat_mean"], "o-", color=RED, label="Free delivery", linewidth=1.6)
    ax2.plot(wks, nw["ctrl_mean"], "s-", color=GREEN, label="Control (Rs 25)", linewidth=1.6)
    ax2.set_xticks(wks)
    ax2.set_xlabel("Week")
    ax2.set_ylabel("Night orders / assigned user")
    ax2.set_title("Orders per user converging")
    ax2.legend(frameon=False, fontsize=8)
    plt.tight_layout()
    p = CHART_DIR / "08_novelty_decay.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["novelty"] = p

    # 9. City-level experiment lift forest plot
    city_exp = pd.DataFrame(summary["experiment"]["by_city"])
    fig, ax = plt.subplots(figsize=(6.4, 2.9))
    y_pos = np.arange(len(city_exp))
    lifts_c = city_exp["rel_lift_pct"].to_numpy()
    ax.errorbar(
        lifts_c,
        y_pos,
        xerr=[lifts_c - city_exp["rel_ci_low_pct"].to_numpy(), city_exp["rel_ci_high_pct"].to_numpy() - lifts_c],
        fmt="o",
        color=BLUE,
        capsize=4,
        markersize=7,
    )
    ax.axvline(0, color="#444444", linestyle=":", linewidth=1.0)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(city_exp["city"])
    ax.set_xlabel("Pooled 8-week lift in night orders/user (%, 95% CI)")
    ax.set_title("Experiment lift by city (note wide CIs in smaller cities)")
    plt.tight_layout()
    p = CHART_DIR / "09_city_exp_forest.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["city_forest"] = p

    # 10. Halo bucket chart
    b_df = pd.DataFrame(summary["bonus_halo"]["by_night_bucket"])
    fig, ax = plt.subplots(figsize=(6.6, 3.2))
    bx = np.arange(len(b_df))
    bw = 0.35
    ax.bar(bx - bw / 2, b_df["pre_day_orders"], bw, label="Pre-launch day orders (W1-W8)", color=GRAY)
    ax.bar(bx + bw / 2, b_df["post_day_orders"], bw, label="Post-launch day orders (W9-W16)", color=BLUE)
    ax.set_xticks(bx)
    ax.set_xticklabels(b_df["night_bucket"])
    ax.set_ylabel("Avg day orders per user")
    ax.set_title("Daytime orders before vs after launch, by night frequency bucket")
    ax.legend(frameon=False, fontsize=8.5)
    ax.set_ylim(0, 4.3)
    plt.tight_layout()
    p = CHART_DIR / "10_halo_buckets.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["halo"] = p

    # 11. 2x2 Per-city 4-week forecast
    fig, axes = plt.subplots(2, 2, figsize=(7.0, 4.4), sharex=True)
    for ax, city in zip(axes.flat, ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]):
        sub = fc_df[fc_df["city"] == city].copy()
        sub["dt"] = pd.to_datetime(sub["date_ist"])
        hist = sub[~sub["is_forecast"]].sort_values("dt")
        fut = sub[sub["is_forecast"]].sort_values("dt")
        ax.plot(hist["dt"], hist["orders"], color="#333333", linewidth=1.1)
        ax.plot(fut["dt"], fut["fitted"], "--", color=BLUE, linewidth=1.5)
        ax.fill_between(fut["dt"], fut["ci_low"], fut["ci_high"], color=BLUE, alpha=0.18)
        ax.axvline(pd.Timestamp("2026-11-22"), color=ORANGE, linestyle=":", linewidth=1.0)
        ax.set_title(city, fontsize=10)
        ax.set_ylabel("Orders/day", fontsize=8)
    fig.autofmt_xdate()
    fig.suptitle("Per-city daily night orders & 4-week forecast (95% band)", fontsize=11, fontweight="bold")
    plt.tight_layout()
    p = CHART_DIR / "11_forecast_grid.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["fc_grid"] = p

    # 12. Scenario comparison bar chart
    sc_names = ["Current\n(Status quo)", "End free\ndelivery (Rs 25)", "End free +\nkill NIGHT15", "+ 2 hub stores\nGUR & HYD (0%)", "+ 2 hub stores\n(-10% vol)"]
    sc_vals = []
    # Compute exact scenario totals from post_night
    def sim_total(fee, drop_promo, consolidate, vol_chg):
        tot = 0.0
        for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
            sub = pn[pn["city"] == city]
            n_ord = len(sub) * (1.0 + vol_chg)
            n_st = 2 if (consolidate and city in ("Gurugram", "Hyderabad")) else 4
            disc = 0.0 if drop_promo else float(sub["discount"].mean())
            aov = float(sub["gmv"].mean())
            var_cm = 0.22 * (aov - disc) + fee - 58.0 - 7.0
            tot += n_ord * var_cm - n_st * 56 * 2300.0
        return tot

    sc_vals = [
        float(pn["contribution_margin"].sum()) / 1e5,
        sim_total(25, False, False, 0.0) / 1e5,
        sim_total(25, True, False, 0.0) / 1e5,
        sim_total(25, True, True, 0.0) / 1e5,
        sim_total(25, True, True, -0.10) / 1e5,
    ]
    fig, ax = plt.subplots(figsize=(6.8, 3.3))
    bars = ax.bar(sc_names, sc_vals, color=[RED if v < 0 else GREEN for v in sc_vals], width=0.58)
    ax.axhline(0, color="#333333", linewidth=0.9)
    for b, v in zip(bars, sc_vals):
        ax.text(b.get_x() + b.get_width() / 2, v + (0.25 if v >= 0 else -0.65), f"Rs {v:+.2f} L", ha="center", fontsize=8, fontweight="bold")
    ax.set_ylim(-8.0, 8.2)
    ax.set_ylabel("8-week night CM (INR lakhs)")
    ax.set_title("8-week night profit impact of restructuring levers")
    plt.xticks(fontsize=8)
    plt.tight_layout()
    p = CHART_DIR / "12_scenarios.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["scenarios"] = p

    return paths


def add_page_number_footer(doc: Document) -> None:
    sec = doc.sections[0]
    sec.different_first_page_header_footer = True
    footer = sec.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run("Zippto Night Owl — Data Analysis Project Report   |   Page ")
    r1.font.size = Pt(8.5)
    r1.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    p._p.append(fld)


def add_body(doc: Document, text: str, space_after: float = 5.5) -> None:
    p = doc.add_paragraph(text)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.16
    for r in p.runs:
        r.font.name = "Calibri"
        r.font.size = Pt(10.0)


def add_bullet(doc: Document, text: str) -> None:
    p = doc.add_paragraph(text, style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.13
    for r in p.runs:
        r.font.name = "Calibri"
        r.font.size = Pt(9.8)


def add_caption(doc: Document, text: str) -> None:
    p = doc.add_paragraph(text)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(7)
    for r in p.runs:
        r.font.name = "Calibri"
        r.font.size = Pt(8.6)
        r.italic = True
        r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)


def add_code_block(doc: Document, code: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.2)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.0
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), "F3F4F6")
    p._p.get_or_add_pPr().append(shd)
    r = p.add_run(code)
    r.font.name = "Consolas"
    r.font.size = Pt(7.6)
    r.font.color.rgb = RGBColor(0x1F, 0x29, 0x37)


def add_table(doc: Document, headers: list[str], rows: list[list[str]], col_widths: list[float] | None = None, font_size: float = 8.4) -> None:
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Light Grid Accent 1"
    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        cell.text = h
        for p in cell.paragraphs:
            p.paragraph_format.space_after = Pt(2)
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(font_size)
                r.font.name = "Calibri"
    for r_idx, row in enumerate(rows):
        for c_idx, val in enumerate(row):
            cell = tbl.rows[r_idx + 1].cells[c_idx]
            cell.text = str(val)
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(1.5)
                for r in p.runs:
                    r.font.size = Pt(font_size - 0.2)
                    r.font.name = "Calibri"
    if col_widths:
        for row in tbl.rows:
            for i, w in enumerate(col_widths):
                row.cells[i].width = Inches(w)
    doc.add_paragraph("")


def build_report(charts: dict[str, Path]) -> Path:
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.7)
        sec.bottom_margin = Inches(0.65)
        sec.left_margin = Inches(0.78)
        sec.right_margin = Inches(0.78)
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10.0)
    add_page_number_footer(doc)

    post = orders_deliv[orders_deliv["since_launch"]]
    pn = post[post["is_night"]]

    # =========================================================================
    # PAGE 1: COVER PAGE
    # =========================================================================
    p_top = doc.add_paragraph()
    p_top.paragraph_format.space_before = Pt(95)
    p_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rt0 = p_top.add_run("INDIA AI OPEN — ROUND 2  |  DATA ANALYST TRACK")
    rt0.font.size = Pt(10.5)
    rt0.bold = True
    rt0.font.color.rgb = RGBColor(0x2B, 0x5C, 0x8F)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(16)
    p_title.paragraph_format.space_after = Pt(10)
    rt = p_title.add_run("Zippto Night Owl\nUnit Economics, Data Quality & Experiment Analysis")
    rt.font.size = Pt(24)
    rt.bold = True
    rt.font.color.rgb = RGBColor(0x16, 0x2B, 0x45)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_after = Pt(65)
    rs = p_sub.add_run("Do midnight-to-4 AM grocery deliveries burn cash or build a lasting habit?\nAn 8-week post-launch study across Bengaluru, Mumbai, Gurugram, and Hyderabad")
    rs.font.size = Pt(11.5)
    rs.italic = True
    rs.font.color.rgb = RGBColor(0x4A, 0x55, 0x68)

    cover_rows = [
        ["Prepared by", "[Your Name]  |  [College / Roll No.]"],
        ["Submission date", "December 2026"],
        ["Dataset version", "zippto_night_owl_v1.1 (340,249 raw order rows, 16 weeks)"],
        ["Analysis window", "Pre-launch: 3 Aug – 27 Sep 2026  |  Post-launch: 28 Sep – 22 Nov 2026"],
        ["Tools used", "Python (pandas, numpy, scipy, scikit-learn, matplotlib), SQLite, Streamlit 1.67"],
        ["Repository files", "src/build_data.py, sql/answers.sql, streamlit_app.py, CFO_MEMO.md, REPORT.md"],
    ]
    add_table(doc, ["Project metadata", "Details"], cover_rows, col_widths=[1.8, 4.7], font_size=9.5)

    p_note = doc.add_paragraph()
    p_note.paragraph_format.space_before = Pt(70)
    p_note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rn = p_note.add_run("Note: Replace [Your Name] and [College / Roll No.] before exporting to PDF for submission.")
    rn.font.size = Pt(8.8)
    rn.italic = True
    rn.font.color.rgb = RGBColor(0x77, 0x77, 0x77)

    # =========================================================================
    # PAGE 2: TABLE OF CONTENTS + EXECUTIVE SUMMARY
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("Table of contents", level=1)
    toc_rows = [
        ["1", "Project background, definitions & raw data overview", "Page 3"],
        ["2", "Data profiling & cleaning pipeline (M1)", "Pages 4 – 6"],
        ["3", "Unit economics & profitability deep-dive (M2)", "Pages 7 – 10"],
        ["4", "The 12 business questions & verified SQL queries (M3)", "Pages 11 – 13"],
        ["5", "Free-delivery A/B experiment readout (M4)", "Pages 14 – 16"],
        ["6", "Bonus analyses: halo test, 4-week forecast & dashboard (M5)", "Pages 17 – 18"],
        ["7", "One-page CFO decision memo (M6)", "Page 19"],
        ["8", "Scenario modeling, phased rollout plan & risks", "Page 20"],
        ["9", "AI usage & verification log (M7)", "Page 21"],
        ["10", "Walkthrough prep, limitations & glossary", "Page 22"],
        ["App. A", "Sample store-nights, raw file checks & metric dictionary", "Page 23"],
    ]
    add_table(doc, ["Sec.", "Topic", "Approx. page"], toc_rows, col_widths=[0.6, 5.0, 1.1], font_size=9.2)

    doc.add_heading("Abstract / short summary", level=2)
    add_body(
        doc,
        "Eight weeks ago, Zippto turned on midnight-to-4 AM delivery (Night Owl) across four cities and simultaneously waived the Rs 25 "
        "night delivery fee for a random half of its 42,000 customers. The debate internally was simple: Finance argued nights burn cash, "
        "while Growth argued they build a habit worth subsidizing."
    )
    add_body(
        doc,
        "This report settles the debate using 16 weeks of cleaned order data (316,981 delivered orders after removing 3,702 duplicate "
        "order IDs, 900 unique QA test orders, fixing 102,359 city spelling errors, converting 102,224 UTC timestamps to IST, and linking "
        "10,005 negative refund rows back to their parent orders)."
    )
    add_bullet(doc, "Overall night economics look bad right now: Rs -21.52 contribution margin per order (Rs -6.32 lakh over 8 weeks) compared with +Rs 97.17 per day order (+Rs 1.40 crore total).")
    add_bullet(doc, "However, waiving the Rs 25 delivery fee caused Rs -5.19 lakh (82%) of the total loss. Free-delivery users lost Rs -32.91/order vs Rs -8.31/order in control.")
    add_bullet(doc, "The experiment's pooled +14.85% lift is misleading because of a sharp novelty decay: weekly lift fell from +36.57% in Week 9 down to -0.03% in Week 16 (slope -4.26 pp/week, R^2 = 0.814, p = 0.0022). Conversion never lifted significantly (+1.67%, p = 0.377).")
    add_bullet(doc, "Under the Rs 25 control fee, Bengaluru (+Rs 10.58/order, +Rs 50,076) and Mumbai (+Rs 4.31/order, +Rs 17,513) are already profitable. Only Gurugram (23.4 orders/store-night) and Hyderabad (22.6) fall below the ~37 orders/store-night break-even line.")
    add_bullet(doc, "Growth's daytime habit hypothesis is not supported. Night buyers placed 3.439 day orders vs 3.437 for non-night buyers (+0.05%, p = 0.960), within-user DiD is -0.053 (p = 0.089), and the causal experiment lift on day orders is +0.033 (p = 0.275).")
    add_body(
        doc,
        "Bottom-line recommendation: keep Night Owl running, end free delivery immediately, discontinue the NIGHT15 promo code, "
        "and consolidate Gurugram and Hyderabad from 4 night-enabled stores to 2 hub stores each (piloting Hyderabad first)."
    )

    # =========================================================================
    # PAGE 3: SECTION 1 — BACKGROUND & DATASET OVERVIEW
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("1. Project background, definitions & raw data overview", level=1)
    add_body(
        doc,
        "Zippto is a 10-minute quick-commerce grocery app operating 28 dark stores (7 per city) and 240 riders (60 per city) across "
        "Bengaluru, Mumbai, Gurugram, and Hyderabad. On 28 September 2026 at 00:00 IST (the start of Week 9), the company enabled "
        "16 stores (4 per city) for overnight delivery between 00:00 and 04:00 IST with a 15-minute delivery promise (compared to 10 minutes "
        "during the day) and a Rs 25 night delivery fee (compared to Rs 15 during the day)."
    )
    add_body(
        doc,
        "At the exact same launch timestamp, every one of the 42,000 customers was randomly assigned to either control (pays Rs 25 at night) "
        "or free_delivery (pays Rs 0 at night). Daytime fees stayed at Rs 15 for both groups."
    )

    doc.add_heading("1.1 Files included in the dataset", level=2)
    files_rows = [
        ["orders.csv", "340,249 rows x 15 cols", "Raw order log (16 weeks). Contains DELIVERED, CANCELLED, and negative REFUNDED rows, plus messy timestamps, city spellings, duplicates, and test orders."],
        ["customers.csv", "42,000 rows x 3 cols", "customer_id, canonical city, signup_date (30 Jun 2025 – 3 Aug 2026). Zero nulls, zero duplicates."],
        ["stores.csv", "28 rows x 3 cols", "store_id, city, night_enabled (True for 4 stores per city = 16 night-enabled stores)."],
        ["riders.csv", "240 rows x 2 cols", "rider_id, city (60 riders per city). Zero nulls, zero duplicates."],
        ["experiment_assignment.csv", "42,000 rows x 3 cols", "customer_id, experiment_group (free_delivery=21,098, control=20,902), assigned_at (all 2026-09-28)."],
        ["cost_rider_by_hour.csv", "24 rows x 2 cols", "Rider payout per order by IST hour: Rs 58 (00-03), Rs 42 (04-05, 22-23), Rs 34 (06-21)."],
        ["cost_sheet.json", "4 keys", "gross_margin_on_goods = 22%, packaging = Rs 7/order, night store fixed cost = Rs 2,300/store-night."],
    ]
    add_table(doc, ["File", "Size", "Contents & quality check"], files_rows, col_widths=[1.75, 1.45, 3.6], font_size=8.4)

    doc.add_heading("1.2 Official definitions used throughout this report", level=2)
    add_bullet(doc, "Night order: placed between 00:00:00 and 03:59:59 IST (hour_ist in {0, 1, 2, 3}). Everything else is Day (no orders exist in 04:00-05:59 IST).")
    add_bullet(doc, "Pre-launch period: Weeks 1 to 8 (3 August 2026 to 27 September 2026 IST, 56 days).")
    add_bullet(doc, "Since launch / post-launch: Weeks 9 to 16 (28 September 2026 00:00 IST to 22 November 2026 23:59 IST, 56 days / 56 nights).")
    add_bullet(doc, "Cleaned orders: deduplicated by order_id, test orders removed, city names standardized, timestamps converted to IST, refunds joined via parent order_id, DELIVERED only for fulfillment & margin KPIs.")
    add_bullet(doc, "On-time %: share of delivered orders where delivered_minutes <= promised_minutes (15 min at night, 10 min during day).")
    add_bullet(doc, "Net revenue & CM: 0.22 x (GMV - discount) + delivery_fee - rider_cost - Rs 7 packaging - allocated night store cost (Rs 2,300/store-night).")

    doc.add_heading("1.3 Customer & store footprint by city", level=2)
    cust_city = user_exp.groupby("city").agg(
        customers=("customer_id", "size"),
        free_users=("experiment_group", lambda s: (s == "free_delivery").sum()),
        ctrl_users=("experiment_group", lambda s: (s == "control").sum()),
    ).reindex(["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]).reset_index()
    fp_rows = []
    for r in cust_city.itertuples():
        fp_rows.append([r.city, f"{r.customers:,}", f"{r.free_users:,}", f"{r.ctrl_users:,}", "4 night / 3 day-only", "60"])
    add_table(doc, ["City", "Customers", "Free deliv.", "Control", "Stores", "Riders"], fp_rows, col_widths=[1.2, 0.9, 0.9, 0.9, 1.5, 0.7], font_size=8.8)

    # =========================================================================
    # PAGE 4: SECTION 2.1 — DATA CLEANING AUDIT & DUPLICATES
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("2. Data profiling & cleaning pipeline (M1)", level=1)
    add_body(
        doc,
        "Data cleaning turned out to be one of the most important parts of this project. Because the dataset mixes two upstream systems "
        "(the mobile app and a legacy point-of-sale system), small shortcuts like running drop_duplicates() on all columns or ignoring "
        "timezones quietly corrupt several headline metrics."
    )

    doc.add_heading("2.1 Summary of all data quality issues found", level=2)
    dq_rows = [
        ["Duplicate order_id rows", "3,702", "340,249 -> 336,547", "1,133 exact row matches + 2,569 cross-system pairs (app vs legacy_pos). Normalized first, verified zero field diffs, then dropped duplicates on order_id."],
        ["Mixed UTC & IST timestamps", "102,224", "102,224 UTC -> 0 UTC", "100% of legacy_pos rows end with 'Z'. Converted UTC -> Asia/Kolkata (+05:30). 15,602 delivered orders would flip between Night and Day if skipped."],
        ["Inconsistent city spellings", "102,359", "13 strings -> 4 cities", "Trimmed spaces, lowercased, mapped aliases (Bangalore/BLR, Bombay, Gurgaon, Hyd). 100% match to stores.csv and riders.csv."],
        ["QA / test orders", "917 raw (900 unique)", "336,547 -> 335,647", "All rows with is_test=True also have customer_id='C_TEST_QA', order_id prefix 'T', and GMV=Rs 1.00. Dropped all of them."],
        ["Negative refund rows", "10,128 raw (10,005 clean)", "Separate -> Joined", "order_id ends with '-R', negative GMV, discount=0, fee=0. Stripped '-R' and summed onto parent DELIVERED order."],
        ["Cancelled orders", "8,793 raw (8,661 clean)", "Segregated table", "No delivered_minutes. Excluded from fulfillment, GMV, AOV, on-time %, and CM; analyzed separately for cancellation rate."],
    ]
    add_table(doc, ["Issue", "Raw affected", "Before -> After", "Fix & verification"], dq_rows, col_widths=[1.45, 1.05, 1.25, 3.05], font_size=8.2)

    doc.add_heading("2.2 Row reconciliation from raw to clean", level=2)
    rec_rows = [
        ["Starting raw orders.csv", "340,249", "0", "340,249", "Includes DELIVERED, REFUNDED, CANCELLED, and test rows"],
        ["Remove duplicate order_id rows", "340,249", "-3,702", "336,547", "3,477 DELIVERED, 123 REFUNDED, 102 CANCELLED (17 overlap w/ test)"],
        ["Remove QA test rows (is_test = True)", "336,547", "-900", "335,647", "870 remaining delivered test + 30 remaining cancelled test"],
        ["Segregate REFUNDED (-R) rows", "335,647", "-10,005", "325,642", "Aggregated & left-joined onto parent DELIVERED orders"],
        ["Segregate CANCELLED rows", "325,642", "-8,661", "316,981", "Final clean DELIVERED orders table (all 16 weeks)"],
    ]
    add_table(doc, ["Step", "Before", "Change", "After", "Notes"], rec_rows, col_widths=[2.0, 0.75, 0.75, 0.75, 2.55], font_size=8.2)

    doc.add_heading("2.3 Why exact-row deduplication misses 2,569 duplicates", level=2)
    add_body(
        doc,
        "When I first ran orders.duplicated().sum(), pandas only reported 1,133 duplicate rows. That felt too small given the dataset brief, "
        "so I checked orders['order_id'].value_counts() and immediately saw 3,702 order IDs appearing twice (none appeared three times). "
        "Printing a few pairs explained why: one row came from app with an IST timestamp and lowercase/alias city (e.g., 'mumbai '), "
        "and the duplicate row came from legacy_pos with the exact same instant stamped in UTC ('Z') and canonical city ('Mumbai')."
    )
    dup_sample = [
        ["O0000129", "app", "mumbai", "2026-08-03 07:09:24", "473.98", "DELIVERED"],
        ["O0000129", "legacy_pos", "Mumbai", "2026-08-03T01:39:24Z", "473.98", "DELIVERED"],
        ["O0000131", "legacy_pos", "Gurugram", "2026-08-07T00:51:08Z", "689.88", "DELIVERED"],
        ["O0000131", "app", "Gurugram", "2026-08-07 06:21:08", "689.88", "DELIVERED"],
        ["O0000438", "app", "gurugram", "2026-08-06 12:10:45", "408.22", "DELIVERED"],
        ["O0000438", "legacy_pos", "Gurugram", "2026-08-06T06:40:45Z", "408.22", "DELIVERED"],
    ]
    add_table(doc, ["order_id", "source_system", "raw city", "raw created_at", "gmv", "status"], dup_sample, col_widths=[0.95, 0.95, 0.9, 1.75, 0.75, 0.95], font_size=8.2)
    add_body(
        doc,
        "Notice how O0000131 even flips from 00:51 UTC (looks like a night order!) to 06:21 IST (actually a morning order). "
        "After normalizing city names and converting UTC to IST, I ran an assertion checking nunique() across all 13 substantive columns "
        "within every duplicate order_id pair: the maximum was 1, proving zero real conflicts exist inside any of the 3,702 pairs."
    )

    # =========================================================================
    # PAGE 5: SECTION 2.2 — CITY VARIANTS & UTC/IST TIMEZONE AUDIT
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("2.4 City spelling standardization (13 raw strings -> 4 cities)", level=2)
    add_body(
        doc,
        "Roughly 30% of all raw rows (102,359 out of 340,249) used non-canonical city names, abbreviations, lowercase text, or trailing spaces. "
        "If someone grouped net GMV by raw city for Question 2, they would split each city across 3 to 4 rows and get completely wrong rankings."
    )
    city_map_rows = []
    map_lookup = {
        "Bengaluru": "Bengaluru (canonical)", "bengaluru ": "Bengaluru", "Bangalore": "Bengaluru", "BLR": "Bengaluru",
        "Mumbai": "Mumbai (canonical)", "Bombay": "Mumbai", "mumbai": "Mumbai",
        "Gurugram": "Gurugram (canonical)", "Gurgaon": "Gurugram", "gurugram": "Gurugram",
        "Hyderabad": "Hyderabad (canonical)", "hyderabad": "Hyderabad", "Hyd": "Hyderabad",
    }
    for raw_k, cnt in sorted(audit["city_raw_counts"].items(), key=lambda kv: -kv[1]):
        city_map_rows.append([repr(raw_k), f"{cnt:,}", f"{cnt/audit['raw_rows']*100:.2f}%", map_lookup.get(raw_k, raw_k)])
    add_table(doc, ["Raw string (repr)", "Raw rows", "Share of raw", "Mapped canonical city"], city_map_rows, col_widths=[1.6, 1.0, 1.0, 2.2], font_size=8.3)

    doc.add_picture(str(charts["city_variants"]), width=Inches(5.7))
    add_caption(doc, "Figure 1: Frequency of all 13 raw city values in orders.csv before cleaning.")

    # =========================================================================
    # PAGE 6: SECTION 2.3 — UTC CONVERSION, REFUNDS +6H SHIFT & CANCELLATIONS
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("2.5 UTC vs IST timestamps and the +6 hour refund shift", level=2)
    add_body(
        doc,
        "Every single legacy_pos row (102,224 raw rows, 30.04% of the file) ends with 'Z', indicating UTC. Zero app rows end with 'Z'. "
        "For a midnight-to-4 AM business question, a 5-hour-30-minute offset is catastrophic: 15,602 delivered orders across 16 weeks "
        "(12,164 post-launch!) get assigned to the wrong day-part if you forget to convert UTC to IST."
    )
    add_body(
        doc,
        "Separately, inspecting all 10,005 clean refund rows revealed that every refund row is stamped exactly 6.00 hours after its parent "
        "order. That creates two problems if you filter status = 'REFUNDED' directly by created_at: "
        "(1) 33 refunds from pre-launch orders leak into the post-launch window, and (2) 100% of night orders' refunds are stamped between "
        "06:00 and 09:59 IST while evening day orders' refunds (18:00-21:59) land inside 00:00-03:59 IST. "
        "Joining refunds by parent_order_id fixes the night refund rate from 3.71% down to 2.72%."
    )

    doc.add_picture(str(charts["utc_refund"]), width=Inches(6.4))
    add_caption(doc, "Figure 2: (Left) How legacy_pos hourly volume shifts by +5h30m when converted from UTC to IST. (Right) Refund rate distortion from +6h shift.")

    doc.add_heading("2.6 Cancelled orders & referential integrity checks", level=2)
    c_post = orders_canc[orders_canc["since_launch"]]
    c_n = int(c_post["is_night"].sum())
    c_d = int((~c_post["is_night"]).sum())
    del_n = int(len(pn))
    del_d = int(len(post) - len(pn))
    canc_rows = [
        ["Night (00-04 IST)", f"{del_n:,}", f"{c_n:,}", f"{c_n/(del_n+c_n)*100:.2f}%"],
        ["Day (04-24 IST)", f"{del_d:,}", f"{c_d:,}", f"{c_d/(del_d+c_d)*100:.2f}%"],
        ["Total post-launch", f"{del_n+del_d:,}", f"{c_n+c_d:,}", f"{(c_n+c_d)/(del_n+del_d+c_n+c_d)*100:.2f}%"],
    ]
    add_table(doc, ["Day-part (post-launch)", "Delivered", "Cancelled", "Cancellation rate"], canc_rows, col_widths=[1.8, 1.2, 1.2, 1.4], font_size=8.6)
    add_body(
        doc,
        "Additional sanity checks passed on the cleaned data: zero unmapped cities, zero missing delivered_minutes on DELIVERED rows, "
        "zero orders where refund |GMV| exceeded parent GMV (66 were exact full refunds; ratio ranged from 20% to 100%, mean 60.0%), "
        "zero night orders at day-only stores (all 29,343 post-launch night orders came from the 16 night_enabled = True stores), "
        "and 100% agreement between order city, store city, and rider city."
    )

    # =========================================================================
    # PAGE 7: SECTION 3.1 — UNIT ECONOMICS METHODOLOGY & WORKED EXAMPLES
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("3. Unit economics & profitability deep-dive (M2)", level=1)
    add_body(
        doc,
        "To answer whether Night Owl makes or loses money, I followed cost_sheet.json and cost_rider_by_hour.csv strictly. "
        "Every delivered order contributes gross margin on net goods (22% of GMV minus discount) plus the delivery fee collected. "
        "From that we subtract variable fulfillment costs (hourly rider payout + Rs 7 packaging) and, for night orders only, "
        "the fixed Rs 2,300/store-night cost spread over that store-night's delivered night orders."
    )

    doc.add_heading("3.1 Worked arithmetic on two average post-launch orders", level=2)
    ex_rows = [
        ["Gross GMV", "Rs 475.08", "Rs 575.30"],
        ["Less: promo discount (avg)", "-Rs 10.84", "-Rs 11.73"],
        ["Net goods value (GMV - discount)", "Rs 464.24", "Rs 563.57"],
        ["Gross margin @ 22%", "Rs 102.13", "Rs 123.99"],
        ["Plus: delivery fee (blended)", "+Rs 11.58", "+Rs 15.00"],
        ["= Net revenue", "Rs 113.71", "Rs 138.99"],
        ["Less: rider cost per order", "-Rs 58.00", "-Rs 34.81"],
        ["Less: packaging cost", "-Rs 7.00", "-Rs 7.00"],
        ["= CM before store cost", "Rs +48.71", "Rs +97.17"],
        ["Less: night store cost (Rs 2,300 x 896 / 29,343)", "-Rs 70.23", "Rs 0.00"],
        ["= Contribution margin / order", "Rs -21.52", "Rs +97.17"],
        ["Total 8-week CM (29,343 night | 144,383 day)", "Rs -6,31,513.43", "Rs +1,40,30,313.76"],
    ]
    add_table(doc, ["Margin line item", "Avg Night order", "Avg Day order"], ex_rows, col_widths=[3.2, 1.6, 1.6], font_size=8.6)
    add_body(
        doc,
        "Even before paying for the store overnight, a night order makes only Rs 48.71 (less than half of a day order's Rs 97.17). "
        "Three things pull it down simultaneously: lower basket size (Rs 100 smaller GMV = Rs 22 less goods margin), higher rider cost "
        "(Rs 58 vs ~Rs 35 = Rs 23 more), and waived delivery fees on half the orders (Rs 11.58 vs Rs 15.00). "
        "Then the fixed Rs 2,300 store-night cost adds Rs 70.23/order on average, tipping the blended night order into negative territory."
    )

    doc.add_picture(str(charts["hour_band"]), width=Inches(5.9))
    add_caption(doc, "Figure 3: Contribution margin per order across all five active hour bands (IST).")

    # =========================================================================
    # PAGE 8: SECTION 3.2 — FULL SINGLE-HOUR ECONOMICS (00 TO 23 IST)
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("3.2 Hour-by-hour economics (00:00–23:59 IST, post-launch)", level=2)
    doc.add_picture(str(charts["hourly"]), width=Inches(6.2))
    add_caption(doc, "Figure 4: Order volume and contribution margin per order across every hour of the day. Only 00:00–03:59 IST is negative.")

    hr_rows = []
    for r in summary["unit_economics"]["by_hour"]:
        hr_rows.append([
            f"{r['hour_ist']:02d}:00",
            r["day_part"],
            f"{r['orders']:,}",
            f"{r['aov']:.2f}",
            f"{r['net_revenue_per_order']:.2f}",
            f"{r['rider_cost_per_order']:.0f}",
            f"{r['night_store_cost_per_order']:.2f}",
            f"{r['cm_per_order']:+.2f}",
            f"{r['on_time_pct']:.1f}%",
        ])
    add_table(
        doc,
        ["Hour", "Part", "Orders", "AOV", "Net rev", "Rider", "Store", "CM/ord", "On-time"],
        hr_rows,
        col_widths=[0.55, 0.55, 0.72, 0.7, 0.72, 0.55, 0.65, 0.75, 0.65],
        font_size=7.9,
    )
    add_body(
        doc,
        "Notice how sharply demand tapers inside the night window itself: 00:00-00:59 handles 12,281 orders (41.9% of all night volume), "
        "whereas 03:00-03:59 drops to just 2,963 orders (10.1%). All four night hours sit at roughly Rs -20 to -23/order when store cost "
        "is spread proportionally across the night."
    )

    # =========================================================================
    # PAGE 9: SECTION 3.3 — CITY, EXPERIMENT & BREAK-EVEN ANALYSIS
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("3.3 Night profitability by city, experiment group & break-even", level=2)
    doc.add_picture(str(charts["city_exp"]), width=Inches(5.9))
    add_caption(doc, "Figure 5: Splitting night margin by fee group shows Bengaluru and Mumbai are already profitable at Rs 25.")

    ce_rows = []
    for r in summary["unit_economics"]["by_city_experiment_night"]:
        be = f"{r['breakeven_orders_per_store_night']:.1f}" if r["breakeven_orders_per_store_night"] else "N/A"
        ce_rows.append([
            r["city"],
            r["experiment_group"],
            f"{r['orders']:,}",
            f"{r['actual_orders_per_store_night']:.1f}",
            be,
            f"Rs {r['cm_per_order']:+.2f}",
            f"Rs {r['cm_total']:+,.0f}",
        ])
    add_table(doc, ["City", "Group", "Orders", "Actual/SN", "BE/SN", "CM/ord", "Total 8-wk CM"], ce_rows, col_widths=[1.0, 1.15, 0.72, 0.78, 0.7, 0.95, 1.15], font_size=8.3)

    doc.add_picture(str(charts["breakeven"]), width=Inches(6.0))
    add_caption(doc, "Figure 6: Store-night break-even curves across four delivery fee levels. Vertical dotted lines mark actual city density.")

    add_body(
        doc,
        "The break-even curve explains the entire business problem in one chart. At Rs 0 delivery fee, a store needs 60 to 63 orders/night "
        "just to cover fixed costs — no city comes close (highest is Bengaluru at 45.0). Raising the fee to Rs 25 cuts the break-even "
        "threshold almost in half to ~37 orders/night, immediately pushing Bengaluru and Mumbai into profit. "
        "Meanwhile, Gurugram (23.4/sn) and Hyderabad (22.6/sn) sit near ~63% of break-even; cutting each city from 4 stores to 2 doubles "
        "their density to ~46/sn, clearing even a Rs 25 break-even comfortably (subject to ETA risk)."
    )

    # =========================================================================
    # PAGE 10: SECTION 3.4 — ALL 16 NIGHT STORES, PROMOS & REFUND SENSITIVITY
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("3.4 Store-level leaderboard (all 16 night-enabled stores)", level=2)
    doc.add_picture(str(charts["stores"]), width=Inches(5.9))
    add_caption(doc, "Figure 7: Total 8-week night CM across all 16 stores. SBEN01 is already positive even with 50% free-delivery orders.")

    st_rows = []
    for r in sorted(summary["unit_economics"]["by_store_night"], key=lambda x: -x["cm_total"]):
        st_rows.append([
            r["store_id"], r["city"], f"{r['orders']:,}", f"{r['orders_per_night']:.1f}",
            f"Rs {r['cm_per_order']:+.2f}", f"Rs {r['cm_total']:+,.0f}", f"{r['on_time_pct']:.1f}%", f"{r['refund_rate_pct']:.2f}%",
        ])
    add_table(doc, ["Store", "City", "Orders", "Ord/SN", "CM/ord", "8-wk CM", "On-time", "Refund%"], st_rows, col_widths=[0.85, 0.95, 0.65, 0.65, 0.85, 0.95, 0.7, 0.7], font_size=7.9)

    doc.add_heading("3.5 NIGHT15 promo code & refund margin sensitivity", level=2)
    pr_rows = []
    for r in summary["unit_economics"]["by_promo_night"]:
        pr_rows.append([r["promo_code"], f"{r['orders']:,}", f"Rs {r['aov']:.2f}", f"Rs {r['discount_per_order']:.2f}", f"Rs {r['cm_per_order']:+.2f}", f"Rs {r['cm_total']:+,.0f}"])
    add_table(doc, ["Promo code", "Night orders", "AOV", "Avg disc", "CM/ord", "Total 8-wk CM"], pr_rows, col_widths=[1.0, 0.9, 0.9, 0.9, 0.95, 1.2], font_size=8.3)

    sens_rows = [
        ["Cost-sheet headline (no refund deduction)", "Rs -21.52", "Rs +97.17", "Matches Q6 definition exactly"],
        ["Subtract 22% of refunded GMV (lost margin)", "Rs -24.36", "Rs +94.88", "Assumes goods aren't resalable / vendor covers COGS"],
        ["Subtract 100% of refunded GMV (worst case)", "Rs -34.44", "Rs +86.76", "Zero vendor recovery; full cash loss"],
    ]
    add_table(doc, ["Margin sensitivity case", "Night CM/ord", "Day CM/ord", "Interpretation"], sens_rows, col_widths=[2.5, 1.0, 1.0, 2.2], font_size=8.2)

    # =========================================================================
    # PAGE 11–13: SECTION 4 — THE 12 BUSINESS QUESTIONS & SQL
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("4. The 12 business questions & verified SQL queries (M3)", level=1)
    add_body(
        doc,
        "Every answer below uses cleaned, delivered orders with IST timestamps, normalized city names, and order-matched refunds. "
        "All 12 queries were run in SQLite inside src/build_data.py and cross-checked against pandas output with automated assertions."
    )
    q_rows = [
        ["1", "Delivered orders after cleaning (all 16 weeks)", "316,981"],
        ["2", "Net GMV by city since launch (ranked)", "#1 Bengaluru: Rs 3,21,23,771.74\n#2 Mumbai: Rs 2,91,64,027.49\n#3 Gurugram: Rs 1,70,17,372.66\n#4 Hyderabad: Rs 1,68,15,852.52"],
        ["3", "Share of orders since launch that are night (%)", "16.89% (29,343 / 173,726)"],
        ["4", "AOV (GMV) of night and day orders since launch", "Night: Rs 475.08 | Day: Rs 575.30"],
        ["5", "On-time % (delivered <= promised) since launch", "Night: 80.31% (23,566/29,343) | Day: 66.58% (96,136/144,383)"],
        ["6", "Contribution margin per order (incl. 896 store-nights)", "Night: Rs -21.52 | Day: Rs +97.17"],
        ["7", "City with most negative CM per night order", "Hyderabad (Rs -52.14/order)"],
        ["8", "Night repeat rate (2+ night orders since launch)", "85.72% (7,687 / 8,968 customers)"],
        ["9", "Refund rate (refunded GMV / GMV) since launch", "Night: 2.72% | Day: 1.81%"],
        ["10", "Duplicate order rows removed", "3,702 (1,133 exact + 2,569 cross-system)"],
        ["11", "Raw rows with timestamps stamped in UTC", "102,224 (legacy_pos, trailing 'Z')"],
        ["12", "Night orders/assigned user & % lift", "Free: 0.746706 | Ctrl: 0.650129 | Lift: +14.85%"],
    ]
    add_table(doc, ["Q#", "Question", "Verified answer"], q_rows, col_widths=[0.4, 2.9, 3.3], font_size=8.5)

    add_body(
        doc,
        "Note on Question 2 (cash-date sensitivity): if you filtered refunds by the refund row's own timestamp instead of linking by "
        "parent_order_id, each city's net GMV would be slightly lower due to 33 refunds from pre-launch orders (Bengaluru -Rs 3,883, "
        "Mumbai -Rs 3,003, Gurugram -Rs 3,459, Hyderabad -Rs 2,872). The ranking is unchanged either way."
    )

    doc.add_heading("4.1 Complete SQL cleaning & query script (sql/answers.sql)", level=2)
    # Split sql_text cleanly across two pages so font stays crisp and readable
    split_marker = "-- Q1. How many delivered orders"
    part1, part2 = sql_text.split(split_marker, 1)
    add_code_block(doc, part1.strip())

    doc.add_page_break()
    doc.add_heading("4.2 SQL queries for Q1 through Q12", level=2)
    part2_full = split_marker + part2
    split_q7 = "-- Q7. Which city"
    p2a, p2b = part2_full.split(split_q7, 1)
    add_code_block(doc, p2a.strip())

    doc.add_page_break()
    doc.add_heading("4.3 SQL queries for Q7 through Q12 (continued)", level=2)
    add_code_block(doc, (split_q7 + p2b).strip())

    # =========================================================================
    # PAGE 14: SECTION 5.1 — EXPERIMENT DESIGN & RANDOMIZATION CHECKS
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("5. Free-delivery A/B experiment readout (M4)", level=1)
    add_body(
        doc,
        "The experiment randomly assigned all 42,000 customers on 28 September 2026 to free_delivery (Rs 0 night delivery fee) or control "
        "(Rs 25 night delivery fee). Daytime delivery fees remained Rs 15 for both groups. Because I analyze intent-to-treat (ITT) on all "
        "assigned users, non-buyers contribute 0 orders and 0 margin, which gives unbiased population-level estimates."
    )

    doc.add_heading("5.1 Randomization, SRM, compliance & balance checks", level=2)
    e = summary["experiment"]
    t = e["tests"]
    bal_rows = [
        ["Sample ratio mismatch (50/50 split)", "21,098 free vs 20,902 ctrl (50.23% / 49.77%)", f"chi2 = {e['srm_chi2']:.3f}, p = {e['srm_p_value']:.3f}", "PASS"],
        ["City assignment balance", "4 cities across 2 arms", f"chi2 = {e['city_balance_chi2']:.3f}, p = {e['city_balance_p_value']:.3f}", "PASS"],
        ["Pre-launch day orders/user (W1-W8)", f"{t['pre_orders_balance']['treat_mean']:.4f} vs {t['pre_orders_balance']['ctrl_mean']:.4f}", f"p = {t['pre_orders_balance']['p_value']:.3f}", "PASS"],
        ["Pre-launch day GMV/user (W1-W8)", f"Rs {t['pre_gmv_balance']['treat_mean']:.2f} vs Rs {t['pre_gmv_balance']['ctrl_mean']:.2f}", f"p = {t['pre_gmv_balance']['p_value']:.3f}", "PASS"],
        ["Customer tenure (days)", f"{t['tenure_days_balance']['treat_mean']:.2f} vs {t['tenure_days_balance']['ctrl_mean']:.2f} (-2.95d)", f"p = {t['tenure_days_balance']['p_value']:.4f}", "MINOR NOTE"],
        ["Fee compliance (post-launch night)", "100% free_delivery=Rs 0, 100% control=Rs 25", "0 violations / 29,343", "PASS"],
        ["Fee compliance (post-launch day)", "100% both groups = Rs 15", "0 violations / 144,383", "PASS"],
    ]
    add_table(doc, ["Check", "Observed", "Test statistic", "Status"], bal_rows, col_widths=[2.0, 2.35, 1.5, 0.85], font_size=8.1)
    add_body(
        doc,
        "Flagging the tenure note honestly: free_delivery users happened to have 2.95 fewer days of average signup tenure (-1.15%, p = 0.0088). "
        "That is statistically significant only because n = 42,000 gives huge power to detect tiny differences. Practically, pre-launch order "
        "counts (p = 0.826) and GMV (p = 0.534) are completely balanced, so I do not treat this as a broken randomization."
    )

    doc.add_heading("5.2 Full ITT treatment effect table (Welch t-test, 95% CI)", level=2)
    metric_specs = [
        ("night_conversion", "Night conversion (>=1 order)"),
        ("night_orders_per_user", "Night orders / assigned user (Q12)"),
        ("night_freq_among_buyers", "Frequency among night buyers"),
        ("night_repeat_among_buyers", "Repeat rate among night buyers"),
        ("night_aov_order_level", "Night AOV (Rs, order-level)"),
        ("night_cm_per_order", "Night CM / order (Rs, order-level)"),
        ("night_cm_per_user", "Night CM / assigned user (Rs)"),
        ("day_orders_per_user_post", "Day orders / user post-launch"),
        ("day_orders_did", "Day orders / user DiD (post - pre)"),
    ]
    itt_rows = []
    for key, label in metric_specs:
        d = t[key]
        itt_rows.append([
            label, f"{d['treat_mean']:.4f}", f"{d['ctrl_mean']:.4f}",
            f"{d['diff']:+.4f}", f"{d['rel_lift_pct']:+.2f}%",
            f"[{d['ci_low']:+.4f}, {d['ci_high']:+.4f}]",
            f"{d['p_value']:.3g}", "Yes" if d["significant_5pct"] else "No",
        ])
    add_table(doc, ["Metric", "Free", "Control", "Diff", "Lift%", "95% CI (abs)", "p-value", "Sig?"], itt_rows, col_widths=[1.85, 0.72, 0.72, 0.72, 0.65, 1.25, 0.62, 0.42], font_size=7.6)

    # =========================================================================
    # PAGE 15: SECTION 5.3 — NOVELTY EFFECT DECAY
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("5.3 Novelty effect: why the pooled +14.85% lift is misleading", level=2)
    add_body(
        doc,
        "If someone stopped after computing the pooled 8-week lift (+14.85%, p = 1.66e-10), they would probably recommend keeping free "
        "delivery. Checking the exact same metric week by week tells a very different story. Free delivery gave a big launch spike in "
        "Weeks 9 and 10, then steadily faded until both groups were virtually identical in Week 16 (-0.03%)."
    )
    doc.add_picture(str(charts["novelty"]), width=Inches(6.5))
    add_caption(doc, "Figure 8: Weekly relative lift with 95% CIs (left) and raw night orders per assigned user (right). By Week 16 both lines meet.")

    nw_rows = []
    for r in e["novelty_weekly"]:
        nw_rows.append([
            f"Week {r['week']}", f"{r['free_orders']:,}", f"{r['ctrl_orders']:,}",
            f"{r['treat_mean']:.4f}", f"{r['ctrl_mean']:.4f}",
            f"{r['rel_lift_pct']:+.2f}%", f"[{r['rel_ci_low_pct']:+.1f}%, {r['rel_ci_high_pct']:+.1f}%]",
            f"{r['p_value']:.4f}",
        ])
    add_table(doc, ["Week", "Free ord", "Ctrl ord", "Free/u", "Ctrl/u", "Lift %", "95% CI (lift)", "p-value"], nw_rows, col_widths=[0.7, 0.72, 0.72, 0.72, 0.72, 0.75, 1.35, 0.7], font_size=8.1)
    np_info = e["novelty_phases"]
    add_body(
        doc,
        f"Summary stats on the decay: Weeks 9-12 pooled lift is {np_info['weeks_9_12']['rel_lift_pct']:+.2f}% (p = {np_info['weeks_9_12']['p_value']:.2e}), "
        f"Weeks 13-16 drops to {np_info['weeks_13_16']['rel_lift_pct']:+.2f}% (p = {np_info['weeks_13_16']['p_value']:.4f}), and Week 16 alone is -0.03%. "
        f"A simple OLS regression on weekly lift % gives slope = {np_info['weekly_lift_slope_pp_per_week']:.2f} pp/week "
        f"(R^2 = {np_info['weekly_lift_slope_r2']:.3f}, p = {np_info['weekly_lift_slope_p_value']:.4f})."
    )

    # =========================================================================
    # PAGE 16: SECTION 5.4 — CITY LIFT & THREATS TO VALIDITY
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("5.4 City-level experiment lift & threats to validity", level=2)
    doc.add_picture(str(charts["city_forest"]), width=Inches(6.0))
    add_caption(doc, "Figure 9: Pooled 8-week lift by city with 95% confidence intervals.")

    c_exp_rows = []
    for r in e["by_city"]:
        c_exp_rows.append([
            r["city"], f"{r['free_users']:,}", f"{r['ctrl_users']:,}",
            f"{r['treat_mean']:.4f}", f"{r['ctrl_mean']:.4f}",
            f"{r['rel_lift_pct']:+.2f}%", f"{r['p_value']:.4f}",
        ])
    add_table(doc, ["City", "Free users", "Ctrl users", "Free/u", "Ctrl/u", "Lift %", "p-value"], c_exp_rows, col_widths=[1.1, 0.85, 0.85, 0.8, 0.8, 0.8, 0.75], font_size=8.4)

    doc.add_heading("5.5 Could the experiment result be wrong? (Walkthrough check)", level=2)
    add_bullet(doc, "Novelty effect (biggest issue): yes, the pooled +14.85% lift overstates steady-state demand because it averages the launch spike with Week 16 (where lift is -0.03%).")
    add_bullet(doc, "SUTVA / shared rider pool: both groups compete for the same 16 stores and 240 riders. Higher night orders from free delivery could congest riders and slightly delay/depress control orders — making the observed lift look slightly bigger than reality.")
    add_bullet(doc, "No conversion lift: free delivery did not acquire significantly more night customers (+1.67%, p = 0.377); it only increased frequency among users who were already ordering at night.")
    add_bullet(doc, "8-week horizon only: long-term habit formation past 8 weeks cannot be completely ruled out, though the downward slope from Week 9 to Week 16 points the opposite way.")

    # =========================================================================
    # PAGE 17: SECTION 6.1 — BONUS: DAYTIME HALO ANALYSIS
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("6. Bonus analyses", level=1)
    doc.add_heading("6.1 Bonus 1: Do night users order more during the day?", level=2)
    add_body(
        doc,
        "Growth argued that night deliveries build a broader habit that lifts daytime orders too. I checked this three separate ways so "
        "I wouldn't fall for selection bias (heavy users ordering at all hours):"
    )
    h = summary["bonus_halo"]
    halo_rows = [
        ["Naive post-launch (night buyer vs non)", f"{h['naive_post_day_orders']['treat_mean']:.3f}", f"{h['naive_post_day_orders']['ctrl_mean']:.3f}", f"{h['naive_post_day_orders']['rel_lift_pct']:+.2f}%", f"{h['naive_post_day_orders']['p_value']:.4f}", "No"],
        ["Pre-launch baseline (same users, W1-W8)", f"{h['pre_launch_day_orders_same_users']['treat_mean']:.3f}", f"{h['pre_launch_day_orders_same_users']['ctrl_mean']:.3f}", f"{h['pre_launch_day_orders_same_users']['rel_lift_pct']:+.2f}%", f"{h['pre_launch_day_orders_same_users']['p_value']:.4f}", "No"],
        ["Within-user DiD (post - pre)", f"{h['within_user_did_night_vs_non']['treat_mean']:+.4f}", f"{h['within_user_did_night_vs_non']['ctrl_mean']:+.4f}", f"diff {h['within_user_did_night_vs_non']['diff']:+.4f}", f"{h['within_user_did_night_vs_non']['p_value']:.4f}", "No"],
        ["Causal A/B day orders (free vs ctrl)", f"{h['experiment_causal_day_orders_post']['treat_mean']:.3f}", f"{h['experiment_causal_day_orders_post']['ctrl_mean']:.3f}", f"{h['experiment_causal_day_orders_post']['rel_lift_pct']:+.2f}%", f"{h['experiment_causal_day_orders_post']['p_value']:.4f}", "No"],
        ["Causal A/B day orders DiD", f"{h['experiment_causal_day_orders_did']['treat_mean']:+.4f}", f"{h['experiment_causal_day_orders_did']['ctrl_mean']:+.4f}", f"diff {h['experiment_causal_day_orders_did']['diff']:+.4f}", f"{h['experiment_causal_day_orders_did']['p_value']:.4f}", "No"],
    ]
    add_table(doc, ["Method", "Group A", "Group B", "Diff / lift", "p-value", "Sig?"], halo_rows, col_widths=[2.3, 0.8, 0.8, 1.0, 0.75, 0.5], font_size=8.0)

    doc.add_picture(str(charts["halo"]), width=Inches(5.9))
    add_caption(doc, "Figure 10: Pre-launch vs post-launch daytime orders per user by post-launch night frequency bucket.")

    hb_rows = [[r["night_bucket"], f"{r['users']:,}", f"{r['pre_day_orders']:.3f}", f"{r['post_day_orders']:.3f}", f"{r['did_change']:+.3f}", f"{r['post_night_orders']:.2f}"] for r in h["by_night_bucket"]]
    add_table(doc, ["Night bucket", "Users", "Pre day/u", "Post day/u", "DiD change", "Night/u"], hb_rows, col_widths=[1.1, 0.85, 0.9, 0.9, 0.9, 0.85], font_size=8.3)
    add_body(
        doc,
        "Even heavy night buyers (7+ night orders in 8 weeks) show no clear daytime surge compared to before launch. "
        "So Night Owl has strong loyalty within the night window (85.7% repeat), but it does not lift daytime orders."
    )

    # =========================================================================
    # PAGE 18: SECTION 6.2 — BONUS: 4-WEEK FORECAST & DASHBOARD
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("6.2 Bonus 2: 4-week night demand forecast (23 Nov – 20 Dec 2026)", level=2)
    add_body(
        doc,
        "With only 56 days of post-launch night history, fitting a heavy time-series model would mostly overfit noise. "
        "I used a per-city Ridge regression with two interpretable ingredients: log(t+1) to capture the post-launch novelty taper "
        "and day-of-week dummy variables, plus 95% horizon-adjusted prediction bands."
    )
    doc.add_picture(str(charts["fc_grid"]), width=Inches(6.4))
    add_caption(doc, "Figure 11: Actual daily night orders and 28-day forecast for each city (95% prediction interval).")

    fc_info = summary["bonus_forecast"]
    fc_rows = []
    for city, tot in fc_info["by_city_4wk_orders"].items():
        fc_rows.append([city, f"{tot:,.0f}", f"{tot/28:.1f}", f"{tot/(4*28):.1f}", f"{tot/(2*28):.1f}"])
    fc_rows.append(["Total (4 cities)", f"{fc_info['total_orders_4wk_status_quo']:,.0f}", f"{fc_info['total_orders_4wk_status_quo']/28:.1f}", f"{fc_info['total_orders_4wk_status_quo']/(16*28):.1f}", "—"])
    add_table(doc, ["City", "4-wk forecast", "Avg / day", "Ord/SN (4 stores)", "Ord/SN (2 stores)"], fc_rows, col_widths=[1.3, 1.1, 0.9, 1.35, 1.35], font_size=8.5)

    doc.add_heading("6.3 Bonus 3: Interactive Streamlit dashboard & 'Ask the data' chat (M5)", level=2)
    add_body(
        doc,
        "To let non-technical stakeholders explore the data themselves, I built a 6-page Streamlit 1.67 dashboard (streamlit_app.py) "
        "backed by pre-cleaned parquet files for fast load times:"
    )
    add_bullet(doc, "Overview: 6 KPI cards with weekly sparklines (orders, net GMV, AOV, CM/order, repeat rate, on-time %), global sidebar filters (city, hour band, week slider, experiment group), and an interactive drill-down table down to individual orders.")
    add_bullet(doc, "Unit economics: Margin waterfall, hour band and single-hour charts, City x Experiment breakdown, 16-store leaderboard, and an interactive break-even simulator (slidable fee, store cost, NIGHT15 toggle, and 4->2 store toggle).")
    add_bullet(doc, "Experiment: SRM & balance checks, full ITT table with 95% CIs, weekly novelty decay chart, and city-level forest plot.")
    add_bullet(doc, "Data quality & Q12: M1 audit log, raw city variant chart, UTC/refund explanation, downloadable Q12 CSV, and full SQL viewer.")
    add_bullet(doc, "Bonus & Ask data: Daytime halo chart, 4-week city forecast, and a deterministic chat interface (st.chat_input / st.chat_message) that queries the cleaned parquet tables directly without needing an external LLM API key.")
    add_bullet(doc, "CFO memo & AI: Standalone decision memo and honest AI verification log.")

    # =========================================================================
    # PAGE 19: SECTION 7 — STANDALONE ONE-PAGE CFO MEMO (M6)
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("7. One-page CFO decision memo (M6)", level=1)
    memo_meta = [
        ["To:", "Chief Financial Officer & VP Growth"],
        ["From:", "Data Analytics"],
        ["Date:", "December 2026  (data: 28 Sep – 22 Nov 2026, cleaned post-launch)"],
        ["Subject:", "Night Owl (00–04 IST) decision after 8 weeks"],
    ]
    add_table(doc, ["Memo", "Details"], memo_meta, col_widths=[1.0, 5.6], font_size=9.2)

    doc.add_heading("Decision: Restructure Night Owl — do not shut it down", level=2)
    add_body(
        doc,
        "Nights currently lose Rs 21.52/order (Rs -6.32 lakh over 8 weeks, compared with +Rs 1.40 crore profit during the day). "
        "However, that loss is mostly caused by pricing and excess store capacity in two cities, not weak demand everywhere. "
        "We should make three changes immediately: (1) end free night delivery and put everyone on the Rs 25 fee, "
        "(2) discontinue the NIGHT15 promo code, and (3) consolidate Gurugram and Hyderabad from 4 night stores to 2 hub stores each, "
        "piloting Hyderabad first."
    )

    doc.add_heading("Three pieces of evidence", level=2)
    add_bullet(doc, "1. Free delivery drove 82% of the loss and its lift faded to zero: Free-delivery users lost Rs -5.19 lakh (Rs -32.91/order) vs Rs -1.13 lakh (Rs -8.31/order) in control. Pooled A/B lift looks strong (+14.85%), but weekly lift fell linearly from +36.57% (W9) to -0.03% (W16). Conversion never lifted significantly (+1.67%, p = 0.377).")
    add_bullet(doc, "2. Bengaluru and Mumbai are already profitable at Rs 25: At Rs 25 delivery fee, break-even is ~36-38 orders/store-night. Bengaluru (45.0/sn) makes +Rs 10.58/order (+Rs 50,076 in control) and Mumbai (40.1/sn) makes +Rs 4.31/order (+Rs 17,513). Only Gurugram (23.4/sn, -Rs 37.14) and Hyderabad (22.6/sn, -Rs 38.24) are undersized.")
    add_bullet(doc, "3. There is no measurable daytime habit halo: Night buyers placed 3.439 day orders post-launch vs 3.437 for non-night buyers (+0.05%, p = 0.960). Within-user DiD is -0.053 (p = 0.089), and the causal experiment lift on day orders is +0.033 (p = 0.275). Night loyalty is strong inside the night window (85.7% repeat), but it does not spill into daytime orders.")

    doc.add_heading("Main risks & mitigations", level=2)
    r_rows = [
        ["Longer ETAs after cutting GUR/HYD 4 -> 2 stores", "Could hurt 80.3% on-time SLA & push refunds above 2.72%.", "Pilot 2 hubs in Hyderabad first with a 20-min SLA promise; watch refund & churn for 4 weeks."],
        ["Refund loss excluded from headline Q6 CM", "Night CM falls to Rs -24.36 (22% lost margin) or Rs -34.44 (100% loss).", "Keep the Rs 25 fee intact as buffer and track stockout/late refunds."],
        ["Price-shock churn for former free_delivery users", "Short-term drop in repeat orders once Rs 25 starts.", "Keep a fallback option: free delivery only on Rs 650+ baskets if retention drops >5%."],
    ]
    add_table(doc, ["Risk", "Potential impact", "Mitigation"], r_rows, col_widths=[2.0, 2.2, 2.4], font_size=8.4)

    # =========================================================================
    # PAGE 20: SECTION 8 — SCENARIO MODELING & ROLLOUT PLAN
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("8. Scenario modeling & phased rollout plan", level=1)
    add_body(
        doc,
        "To quantify the upside and stress-test my recommendation against realistic volume drops, I modeled five scenarios on the 8-week "
        "post-launch baseline (29,343 night orders, 56 nights, Rs 2,300/store-night). Note that the live dashboard lets leadership drag "
        "these sliders directly."
    )
    doc.add_picture(str(charts["scenarios"]), width=Inches(6.2))
    add_caption(doc, "Figure 12: Projected 8-week night contribution margin across five restructuring scenarios.")

    def sc_row(label, fee, drop_p, cons, vol_c, note):
        tot = 0.0
        n_tot = 0.0
        for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
            sub = pn[pn["city"] == city]
            no = len(sub) * (1.0 + vol_c)
            ns = 2 if (cons and city in ("Gurugram", "Hyderabad")) else 4
            disc = 0.0 if drop_p else float(sub["discount"].mean())
            aov = float(sub["gmv"].mean())
            tot += no * (0.22 * (aov - disc) + fee - 58.0 - 7.0) - ns * 56 * 2300.0
            n_tot += no
        return [label, f"Rs {tot/n_tot:+.2f}", f"Rs {tot:+,.0f}", note]

    sc_rows = [
        ["Status quo (actual W9-W16)", "Rs -21.52", f"Rs {pn['contribution_margin'].sum():+,.0f}", "50% free delivery + NIGHT15 + 16 stores"],
        sc_row("End free delivery only (Rs 25)", 25, False, False, 0.0, "Zero assumed vol drop (matches W16 lift)"),
        sc_row("End free delivery + kill NIGHT15", 25, True, False, 0.0, "Saves Rs 10.84 avg discount/order"),
        sc_row("+ 2 hubs in GUR & HYD (0% drop)", 25, True, True, 0.0, "Cuts Rs 5.15L fixed cost over 8 wks"),
        sc_row("+ 2 hubs in GUR & HYD (-10% drop)", 25, True, True, -0.10, "Conservative stress test for longer radius"),
    ]
    add_table(doc, ["Scenario (8-week basis)", "CM / order", "Total 8-wk CM", "Assumptions"], sc_rows, col_widths=[2.1, 0.9, 1.2, 2.4], font_size=8.3)

    doc.add_heading("8.1 Suggested 8-week rollout plan", level=2)
    plan_rows = [
        ["Weeks 17–18", "End free night delivery for all users; deactivate NIGHT15 promo code.", "Monitor repeat rate, cancellations, and W17-18 night order volume vs W16 baseline."],
        ["Weeks 19–22", "Pilot 4 -> 2 night hub stores in Hyderabad (keep Bengaluru & Mumbai at 4).", "Track delivered_minutes, on-time %, refund rate, and store-level CM/order."],
        ["Weeks 23–24", "If Hyderabad hits >=75% on-time and turns CM-positive, repeat consolidation in Gurugram.", "Review whether a Rs 650+ free-delivery basket threshold is needed for retention."],
    ]
    add_table(doc, ["Phase", "Action", "Success guardrail"], plan_rows, col_widths=[1.1, 2.8, 2.7], font_size=8.5)

    # =========================================================================
    # PAGE 21: SECTION 9 — AI JUDGMENT LOG (M7)
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("9. AI usage & verification log (M7)", level=1)
    add_body(
        doc,
        "I used AI as a coding and drafting assistant throughout this project, not as a replacement for checking the data myself. "
        "Below is a specific breakdown of where it saved time, how I verified its work, and the mistakes I caught."
    )

    doc.add_heading("9.1 Where AI genuinely helped", level=2)
    add_bullet(doc, "Fast initial profiling script: writing boilerplate pandas checks across 340,249 rows, null checks, regex checks on timestamps, and dimension cross-checks took minutes instead of an hour.")
    add_bullet(doc, "SQL CTE formatting: translating my pandas cleaning logic into clean, readable standard SQL in sql/answers.sql.")
    add_bullet(doc, "Statistical helper functions: writing Welch t-test and delta-method confidence interval calculations for relative lift across 12 metrics.")
    add_bullet(doc, "Dashboard scaffolding: organizing the multi-page Streamlit 1.67 layout, Altair charts, and the deterministic Ask the Data chat.")

    doc.add_heading("9.2 How I verified every output", level=2)
    add_bullet(doc, "Dual-engine check (pandas vs SQLite): src/build_data.py loads raw and cleaned tables into an in-memory SQLite database and checks Q1-Q12 using automated assert statements.")
    add_bullet(doc, "Referential integrity assertions: confirmed 0 missing customer_ids, store_ids, or rider_ids after removing C_TEST_QA, and 0 city mismatches across dimension tables.")
    add_bullet(doc, "Duplicate conflict check: verified max nunique() == 1 across all 13 substantive fields within all 3,702 duplicate order_id pairs post-normalization.")
    add_bullet(doc, "Dashboard smoke test: ran Streamlit's headless AppTest on streamlit_app.py, all 6 pages, and every bonus tab — 0 exceptions, 0 warnings.")

    doc.add_heading("9.3 Specific places AI / first drafts got it wrong", level=2)
    mistake_rows = [
        ["1. Exact-row deduplication", "Suggested df.drop_duplicates() across all columns, dropping only 1,133 rows.", "Left 2,569 cross-system duplicates (app vs legacy_pos) double-counted in orders and GMV.", "Normalized city & UTC->IST first, then deduplicated on order_id (3,702 removed)."],
        ["2. Refund timestamp filtering", "Filtered status == 'REFUNDED' directly on created_at >= launch_ts and hour_ist.", "Distorted refund rate (3.71% night vs 1.66% day) and pulled in 33 pre-launch refunds because of the +6.0h refund delay.", "Stripped '-R' suffix and joined summed refunds onto parent DELIVERED orders (2.72% vs 1.81%)."],
        ["3. Pooled A/B headline", "Initially summarized the experiment only over pooled W9-W16 (+14.85%, p=1.66e-10).", "Would have misled leadership into keeping free delivery despite Week 16 lift dropping to -0.03%.", "Added weekly novelty table, 95% CIs, and OLS slope test (-4.26 pp/week)."],
    ]
    add_table(doc, ["Trap caught", "What went wrong", "Impact if uncaught", "Fix applied"], mistake_rows, col_widths=[1.4, 1.75, 1.85, 1.7], font_size=8.1)

    # =========================================================================
    # PAGE 22: SECTION 10 — WALKTHROUGH PREP, LIMITATIONS & GLOSSARY
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("10. Walkthrough prep, limitations & glossary", level=1)
    doc.add_heading("10.1 Answers to the three expected walkthrough questions", level=2)
    add_body(
        doc,
        "1. A cleaning decision I made: Deduping on order_id *after* standardizing cities and converting UTC to IST (instead of calling "
        "drop_duplicates() on raw rows). Only 1,133 duplicates are exact matches; the other 2,569 pairs came from app and legacy_pos. "
        "Before claiming they were identical, I checked every other column inside each pair and got zero conflicts."
    )
    add_body(
        doc,
        "2. How I computed contribution margin: Net revenue is 0.22 x (GMV - discount) + delivery_fee. Then I subtracted hourly rider payout "
        "(Rs 58 at night), Rs 7 packaging, and fixed night store cost (Rs 2,300 per night-enabled store per night across all 16 x 56 = 896 "
        "store-nights = Rs 20,60,800). I verified all 896 store-nights had >=10 orders, so no store-night cost was accidentally dropped. "
        "I also checked refund sensitivity separately since cost_sheet.json excludes refunds."
    )
    add_body(
        doc,
        "3. Whether the experiment result could be wrong: Yes, in two main ways. First, the pooled +14.85% lift mixes an early launch spike "
        "with a flat Week 16 (-0.03%), so using the pooled number overstates steady-state demand. Second, both groups share the same 16 stores "
        "and 240 riders (SUTVA), so extra free-delivery orders can congest riders and slightly slow down control users. Neither changes the "
        "bottom line that free delivery loses Rs 25/order while adding zero orders in Week 16."
    )

    doc.add_heading("10.2 Honest limitations of this analysis", level=2)
    add_bullet(doc, "No SKU-level or category data: we know AOV is Rs 100 lower at night, but cannot confirm whether night baskets have higher/lower gross margin than the flat 22% assumed in cost_sheet.json.")
    add_bullet(doc, "No distance / lat-long data: store consolidation (4 -> 2 hubs in GUR/HYD) will stretch delivery radius, so ETA impact has to be measured via a live pilot rather than estimated from this dataset.")
    add_bullet(doc, "Only 8 weeks of night history: our 4-week forecast uses a simple log-trend + DOW model; holiday/seasonality effects in December are not in the training window.")
    add_bullet(doc, "Fixed rider cost per order: cost_rider_by_hour.csv gives a flat Rs 58/order at night rather than idle-shift guarantees, so if order volume changes sharply, real rider payout per order could shift slightly.")

    doc.add_heading("10.3 Glossary of key metrics", level=2)
    g_rows = [
        ["GMV", "Gross Merchandise Value — total order value before discounts or refunds."],
        ["Net GMV", "Gross GMV minus refunded GMV (linked via parent_order_id)."],
        ["AOV", "Average Order Value = total GMV / delivered orders."],
        ["Net revenue", "0.22 x (GMV - discount) + delivery_fee (per cost_sheet.json)."],
        ["Contribution margin (CM)", "Net revenue minus rider cost, packaging (Rs 7), and allocated night store cost."],
        ["SRM", "Sample Ratio Mismatch — chi-square test checking if 50/50 split deviated randomly."],
        ["ITT", "Intent-to-Treat — measuring experiment effects across all assigned users (including non-buyers)."],
        ["DiD", "Difference-in-Differences — (post - pre) change of group A minus (post - pre) change of group B."],
        ["SUTVA", "Stable Unit Treatment Value Assumption — one user's treatment does not spill onto another's outcome."],
    ]
    add_table(doc, ["Term", "Plain-English definition"], g_rows, col_widths=[1.7, 4.9], font_size=8.2)

    # =========================================================================
    # PAGE 23: APPENDIX A — DATA QUALITY & PIPELINE REFERENCE
    # =========================================================================
    doc.add_page_break()
    doc.add_heading("Appendix A: Key reproducible files & verification summary", level=1)
    add_body(
        doc,
        "Everything in this report can be reproduced locally in under a minute from the raw dataset folder. "
        "Below is the complete inventory of code, outputs, and automated checks."
    )
    app_rows = [
        ["src/build_data.py", "Cleans raw orders.csv, checks dimension integrity, builds store-night grid, computes M1-M4 & bonus stats, verifies Q1-Q12 in SQLite, writes data_clean/*.parquet and JSON."],
        ["sql/answers.sql", "Standalone standard SQL cleaning CTEs and Queries Q1-Q12 (matches Python outputs to the penny)."],
        ["src/build_full_22page_report.py", "Generates the 12 Matplotlib figures in outputs/charts_full/ and builds this Word report."],
        ["streamlit_app.py", "Multi-page Streamlit 1.67 dashboard entrypoint with global filters and top navigation."],
        ["app_pages/*.py", "6 focused pages: overview, unit_economics, experiment, data_quality, bonus, memo."],
        ["utils/data.py", "Cached parquet loaders, filter helpers, KPI calculators, and INR formatting."],
        ["outputs/q12_answers.csv", "Clean CSV export of all 12 official business question answers."],
        ["data_clean/audit_log.json", "Machine-readable M1 audit counts (before/after, city raw counts, UTC flips, refund shifts)."],
        ["data_clean/analysis_summary.json", "Complete verified metrics payload powering both the dashboard and this report."],
    ]
    add_table(doc, ["Path", "Purpose"], app_rows, col_widths=[2.1, 4.5], font_size=8.2)

    doc.add_heading("SQLite cross-verification output (from src/build_data.py)", level=2)
    sq_rows = [[k.upper(), v] for k, v in summary["sqlite_verified"].items()]
    add_table(doc, ["Query", "Raw SQLite return value"], sq_rows, col_widths=[0.8, 5.8], font_size=7.9)

    doc.add_heading("Reproducibility commands (Windows PowerShell)", level=2)
    add_code_block(
        doc,
        "cd \"C:\\Users\\sunny\\Downloads\\ACCIO PROJECT\"\n"
        "python src/build_data.py                  # Rebuild cleaned parquet + JSON + SQLite check\n"
        "python src/build_full_22page_report.py    # Rebuild charts + 23-page Word report\n"
        "streamlit run streamlit_app.py            # Launch 6-page interactive dashboard"
    )

    out_path = ROOT / "Zippto_Night_Owl_Report.docx"
    doc.save(out_path)
    return out_path


if __name__ == "__main__":
    charts = make_all_charts()
    out = build_report(charts)
    print(f"Generated {len(charts)} charts in {CHART_DIR}")
    print(f"Generated full report: {out}")
