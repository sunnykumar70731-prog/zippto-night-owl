"""Experiment Readout page — SRM, balance checks, treatment effects, CIs, novelty decay."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from utils.data import load_summary

summary = load_summary()
exp_data = summary["experiment"]
tests = exp_data["tests"]
novelty_wk = pd.DataFrame(exp_data["novelty_weekly"])
phases = exp_data["novelty_phases"]

st.caption(
    "A/B test launched **28 Sep 2026** across all **42,000** customers: "
    "**free_delivery** (₹0 night fee, n=21,098) vs **control** (₹25 night fee, n=20,902). "
    "Zero compliance leakage verified on `delivery_fee`."
)

# SRM & Pre-launch sanity cards
with st.container(horizontal=True):
    st.metric(
        "SRM check (50/50)",
        f"p = {exp_data['srm_p_value']:.3f}",
        delta="PASS (balanced)" if exp_data["srm_p_value"] >= 0.01 else "FAIL (SRM)",
        delta_color="normal" if exp_data["srm_p_value"] >= 0.01 else "inverse",
        border=True,
    )
    st.metric(
        "Pre-launch orders balance",
        f"p = {tests['pre_orders_balance']['p_value']:.3f}",
        delta=f"{tests['pre_orders_balance']['rel_lift_pct']:+.2f}% diff",
        delta_color="off",
        border=True,
    )
    st.metric(
        "Overall night orders lift",
        f"{tests['night_orders_per_user']['rel_lift_pct']:+.2f}%",
        delta=f"p = {tests['night_orders_per_user']['p_value']:.1e}",
        border=True,
    )
    st.metric(
        "Week 16 lift (latest)",
        f"{novelty_wk.iloc[-1]['rel_lift_pct']:+.2f}%",
        delta=f"Down from {novelty_wk.iloc[0]['rel_lift_pct']:+.1f}% in W9",
        delta_color="inverse",
        border=True,
    )

# Novelty effect headline chart
with st.container(border=True):
    st.subheader("Novelty effect: weekly lift collapses to zero by Week 16")
    st.caption(
        f"OLS trend on weekly relative lift: **slope = {phases['weekly_lift_slope_pp_per_week']:.2f} pp/week** "
        f"(R² = {phases['weekly_lift_slope_r2']:.3f}, p = {phases['weekly_lift_slope_p_value']:.4f}). "
        f"Weeks 9–12 avg lift: **{phases['weeks_9_12']['rel_lift_pct']:+.2f}%** vs Weeks 13–16: **{phases['weeks_13_16']['rel_lift_pct']:+.2f}%**."
    )
    col_l, col_r = st.columns([1.2, 1])

    with col_l:
        # Relative lift % with 95% CI error bars
        zero_r = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="#64748B").encode(y="y:Q")
        ci_bar = (
            alt.Chart(novelty_wk)
            .mark_errorbar()
            .encode(
                x=alt.X("week:O", title="Week (since launch)"),
                y=alt.Y("rel_ci_low_pct:Q", title="Relative lift % (95% CI)"),
                y2="rel_ci_high_pct:Q",
                color=alt.value("#4F46E5"),
            )
        )
        pts = (
            alt.Chart(novelty_wk)
            .mark_line(point=alt.OverlayMarkDef(size=70), strokeWidth=2.5, color="#4F46E5")
            .encode(
                x=alt.X("week:O", title="Week (since launch)"),
                y=alt.Y("rel_lift_pct:Q"),
                tooltip=[
                    "week:O",
                    alt.Tooltip("rel_lift_pct:Q", title="Lift %", format="+.2f"),
                    alt.Tooltip("rel_ci_low_pct:Q", title="CI low %", format="+.2f"),
                    alt.Tooltip("rel_ci_high_pct:Q", title="CI high %", format="+.2f"),
                    alt.Tooltip("p_value:Q", title="p-value", format=".4f"),
                ],
            )
        )
        reg = (
            alt.Chart(novelty_wk)
            .transform_regression("week", "rel_lift_pct")
            .mark_line(strokeDash=[6, 4], color="#DC2626", strokeWidth=2)
            .encode(x="week:O", y="rel_lift_pct:Q")
        )
        st.altair_chart(
            (zero_r + ci_bar + pts + reg).properties(height=300),
            alt="Weekly relative lift in night orders per user declining from +36.6% in week 9 to 0% in week 16",
        )

    with col_r:
        # Raw rates per user for Free vs Control
        rate_melt = novelty_wk[["week", "treat_mean", "ctrl_mean"]].melt(
            id_vars="week", var_name="group", value_name="orders_per_user"
        )
        rate_melt["group"] = rate_melt["group"].map({"treat_mean": "Free delivery (₹0)", "ctrl_mean": "Control (₹25)"})
        rate_chart = (
            alt.Chart(rate_melt)
            .mark_line(point=True, strokeWidth=2.5)
            .encode(
                x=alt.X("week:O", title="Week (since launch)"),
                y=alt.Y("orders_per_user:Q", title="Night orders / assigned user", scale=alt.Scale(zero=False)),
                color=alt.Color(
                    "group:N",
                    title="Group",
                    scale=alt.Scale(domain=["Free delivery (₹0)", "Control (₹25)"], range=["#DC2626", "#059669"]),
                ),
                tooltip=[
                    "week:O",
                    "group:N",
                    alt.Tooltip("orders_per_user:Q", title="Orders/user", format=".4f"),
                ],
            )
            .properties(height=300)
        )
        st.altair_chart(rate_chart, alt="Night orders per assigned user over weeks 9 to 16 showing convergence between free delivery and control")

# Full ITT Results Table
with st.container(border=True):
    st.subheader("Full experiment readout (Welch t-test, 95% CI, intent-to-treat)")
    metric_labels = [
        ("pre_orders_balance", "Pre-launch balance: day orders / user (W1–W8)", "Check"),
        ("pre_gmv_balance", "Pre-launch balance: day GMV / user (W1–W8)", "Check"),
        ("tenure_days_balance", "Pre-launch balance: customer tenure (days)", "Check"),
        ("night_conversion", "Night conversion (% placing ≥1 night order)", "Primary"),
        ("night_orders_per_user", "Night orders per assigned user (Q12)", "Primary"),
        ("night_freq_among_buyers", "Night frequency among night buyers", "Mechanism"),
        ("night_repeat_among_buyers", "Night repeat rate among night buyers", "Mechanism"),
        ("night_aov_order_level", "Night AOV (₹, order-level)", "Secondary"),
        ("night_cm_per_order", "Night CM per order (₹, order-level)", "Economics"),
        ("night_cm_per_user", "Night CM per assigned user (₹)", "Economics"),
        ("day_orders_per_user_post", "Day orders / user post-launch (causal halo)", "Halo"),
        ("day_orders_did", "Day orders / user DiD (post − pre)", "Halo"),
    ]
    rows = []
    for key, label, category in metric_labels:
        d = tests[key]
        rows.append({
            "Category": category,
            "Metric": label,
            "Free delivery": d["treat_mean"],
            "Control": d["ctrl_mean"],
            "Diff": d["diff"],
            "Lift %": d["rel_lift_pct"],
            "95% CI (abs)": f"[{d['ci_low']:+.4f}, {d['ci_high']:+.4f}]",
            "p-value": d["p_value"],
            "Significant?": "Yes (p<0.05)" if d["significant_5pct"] else "No",
        })
    res_df = pd.DataFrame(rows)
    st.dataframe(
        res_df,
        hide_index=True,
        column_config={
            "Free delivery": st.column_config.NumberColumn(format="%.4f"),
            "Control": st.column_config.NumberColumn(format="%.4f"),
            "Diff": st.column_config.NumberColumn(format="%+.4f"),
            "Lift %": st.column_config.NumberColumn(format="%+.2f%%"),
            "p-value": st.column_config.NumberColumn(format="%.4g"),
        },
        alt="Full statistical readout table for the free delivery A/B test including confidence intervals and p-values",
    )

# City-level lift + Randomization checks
col_a, col_b = st.columns(2)

with col_a:
    with st.container(border=True):
        st.subheader("Night orders lift by city (95% CI)")
        city_exp = pd.DataFrame(exp_data["by_city"])
        zr = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="#64748B").encode(y="y:Q")
        eb = (
            alt.Chart(city_exp)
            .mark_errorbar(thickness=2)
            .encode(
                x=alt.X("city:N", title="City", sort=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]),
                y=alt.Y("rel_ci_low_pct:Q", title="Relative lift % (95% CI)"),
                y2="rel_ci_high_pct:Q",
                color=alt.value("#4F46E5"),
            )
        )
        ct_bar = (
            alt.Chart(city_exp)
            .mark_point(size=120, filled=True, color="#4F46E5")
            .encode(
                x=alt.X("city:N", sort=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]),
                y=alt.Y("rel_lift_pct:Q"),
                tooltip=[
                    "city:N",
                    alt.Tooltip("rel_lift_pct:Q", title="Lift %", format="+.2f"),
                    alt.Tooltip("rel_ci_low_pct:Q", title="CI low %", format="+.2f"),
                    alt.Tooltip("rel_ci_high_pct:Q", title="CI high %", format="+.2f"),
                    alt.Tooltip("p_value:Q", format=".4g"),
                ],
            )
        )
        st.altair_chart(
            (zr + eb + ct_bar).properties(height=270),
            alt="Relative lift in night orders per user by city with 95 percent confidence intervals",
        )

with col_b:
    with st.container(border=True):
        st.subheader("Validity & threats to inference")
        st.markdown(
            f"""
- **SRM passed:** `21,098` free vs `20,902` control (χ² = `{exp_data['srm_chi2']:.3f}`, p = `{exp_data['srm_p_value']:.3f}`).
- **City balance passed:** χ² = `{exp_data['city_balance_chi2']:.3f}`, p = `{exp_data['city_balance_p_value']:.3f}`.
- **Pre-period behavioral balance passed:** Day orders/user (`p = {tests['pre_orders_balance']['p_value']:.3f}`), GMV/user (`p = {tests['pre_gmv_balance']['p_value']:.3f}`). Note a minor tenure skew (`253.6 vs 256.6 days`, `p = {tests['tenure_days_balance']['p_value']:.4f}`, −1.15%) — flagged for transparency.
- **Key caveat — shared store/rider pool (SUTVA):** Both groups compete for the same 16 stores & 240 riders. Higher night orders from free delivery could modestly congest riders, slightly suppressing control or inflating costs.
- **Key caveat — novelty decay:** Evaluating the pooled 8-week average (+14.85%) overstates steady-state lift. By Week 16, lift is **−0.03%** — removing the ₹25 fee at steady state is almost pure margin giveaway!
            """
        )
