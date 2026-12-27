"""Executive Overview page — KPIs, trends, city split, and drill-down."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from utils.data import compute_kpis, filter_orders, format_inr, load_orders

df_all = load_orders()
cities = st.session_state.f_cities
hour_bands = st.session_state.f_hour_bands
week_range = st.session_state.f_week_range
exp_groups = st.session_state.f_exp_groups

st.caption(
    f"Filtered view: **{len(cities)}** cities · **{len(hour_bands)}** hour bands · "
    f"Weeks **{week_range[0]}–{week_range[1]}** · Groups: **{', '.join(exp_groups) or 'none'}**"
)

if not cities or not hour_bands or not exp_groups:
    st.warning("Select at least one city, hour band, and experiment group in the sidebar.", title="Empty filter selection")
    st.stop()

df = filter_orders(df_all, cities, hour_bands, week_range, exp_groups)
if df.empty:
    st.info("No delivered orders match the current filters.", title="No matching data")
    st.stop()

# Decision summary banner
st.info(
    "**Verdict: Fix pricing and footprint — do not shut down nights.** "
    "Night orders lose **₹21.52/order** overall (−₹6.32 L in 8 weeks), but **free delivery caused 82% of the loss** (−₹5.19 L) "
    "with a **novelty lift that decayed from +36.6% (W9) to 0.0% (W16)**. "
    "At the ₹25 fee (control), **Bengaluru (+₹10.58/order)** and **Mumbai (+₹4.31/order)** are already profitable.",
    icon=":material/lightbulb:",
    title="Executive takeaway (post-launch baseline)",
)

# KPI Row with weekly sparklines
kpis = compute_kpis(df)
weekly_kpi = (
    df.groupby("week", as_index=False)
    .agg(
        orders=("order_id", "size"),
        net_gmv=("net_gmv", "sum"),
        aov=("gmv", "mean"),
        cm_per_order=("contribution_margin", "mean"),
        on_time_pct=("on_time", lambda s: s.mean() * 100.0),
    )
    .sort_values("week")
)

# Compute weekly repeat rate trend for sparkline
wk_rep = (
    df.groupby(["week", "customer_id"]).size().reset_index(name="n")
    .groupby("week")["n"].apply(lambda s: (s >= 2).mean() * 100.0)
    .reindex(weekly_kpi["week"]).fillna(0.0).tolist()
)

with st.container(horizontal=True):
    st.metric(
        "Delivered orders",
        f"{kpis['orders']:,}",
        border=True,
        chart_data=weekly_kpi["orders"].tolist(),
        chart_type="bar",
    )
    st.metric(
        "Net GMV",
        format_inr(kpis["net_gmv"]),
        border=True,
        chart_data=weekly_kpi["net_gmv"].tolist(),
        chart_type="line",
    )
    st.metric(
        "AOV (GMV)",
        f"₹{kpis['aov']:,.2f}",
        border=True,
        chart_data=weekly_kpi["aov"].tolist(),
        chart_type="line",
    )
    st.metric(
        "CM per order",
        f"₹{kpis['cm_per_order']:+,.2f}",
        border=True,
        chart_data=weekly_kpi["cm_per_order"].tolist(),
        chart_type="line",
    )
    st.metric(
        "Repeat rate",
        f"{kpis['repeat_rate_pct']:.1f}%",
        border=True,
        chart_data=wk_rep,
        chart_type="line",
    )
    st.metric(
        "On-time %",
        f"{kpis['on_time_pct']:.1f}%",
        border=True,
        chart_data=weekly_kpi["on_time_pct"].tolist(),
        chart_type="line",
    )

# Row 2: Weekly volume & margin trend
col1, col2 = st.columns(2)

with col1:
    with st.container(border=True):
        st.subheader("Weekly orders by day-part")
        wk_dp = (
            df.groupby(["week", "day_part"], as_index=False)
            .size()
            .rename(columns={"size": "orders"})
        )
        chart_orders = (
            alt.Chart(wk_dp)
            .mark_bar()
            .encode(
                x=alt.X("week:O", title="Week"),
                y=alt.Y("orders:Q", title="Delivered orders"),
                color=alt.Color(
                    "day_part:N",
                    title="Day-part",
                    scale=alt.Scale(domain=["Day", "Night"], range=["#4F46E5", "#D97706"]),
                ),
                tooltip=["week:O", "day_part:N", alt.Tooltip("orders:Q", format=",")],
            )
            .properties(height=280)
        )
        st.altair_chart(chart_orders, alt="Weekly delivered orders split by day and night")

with col2:
    with st.container(border=True):
        st.subheader("Weekly contribution margin per order (₹)")
        wk_cm = (
            df.groupby(["week", "day_part"], as_index=False)
            .agg(cm_per_order=("contribution_margin", "mean"), orders=("order_id", "size"))
        )
        zero_rule = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="#64748B").encode(y="y:Q")
        line_cm = (
            alt.Chart(wk_cm)
            .mark_line(point=True, strokeWidth=2.5)
            .encode(
                x=alt.X("week:O", title="Week"),
                y=alt.Y("cm_per_order:Q", title="CM / order (₹)"),
                color=alt.Color(
                    "day_part:N",
                    title="Day-part",
                    scale=alt.Scale(domain=["Day", "Night"], range=["#4F46E5", "#D97706"]),
                ),
                tooltip=[
                    "week:O",
                    "day_part:N",
                    alt.Tooltip("cm_per_order:Q", title="CM/order (₹)", format="+.2f"),
                    alt.Tooltip("orders:Q", format=","),
                ],
            )
        )
        st.altair_chart(
            (zero_rule + line_cm).properties(height=280),
            alt="Weekly contribution margin per order for day versus night",
        )

# Row 3: City comparison & Day/Night Mix
col3, col4 = st.columns(2)

with col3:
    with st.container(border=True):
        st.subheader("Contribution margin per order by city & day-part")
        city_dp = (
            df.groupby(["city", "day_part"], as_index=False)
            .agg(
                orders=("order_id", "size"),
                net_gmv=("net_gmv", "sum"),
                cm_per_order=("contribution_margin", "mean"),
                cm_total=("contribution_margin", "sum"),
                on_time_pct=("on_time", lambda s: s.mean() * 100.0),
            )
        )
        z_line = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="#64748B").encode(y="y:Q")
        bar_city = (
            alt.Chart(city_dp)
            .mark_bar()
            .encode(
                x=alt.X("city:N", title="City", sort=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]),
                xOffset="day_part:N",
                y=alt.Y("cm_per_order:Q", title="CM / order (₹)"),
                color=alt.Color(
                    "day_part:N",
                    title="Day-part",
                    scale=alt.Scale(domain=["Day", "Night"], range=["#4F46E5", "#D97706"]),
                ),
                tooltip=[
                    "city:N",
                    "day_part:N",
                    alt.Tooltip("orders:Q", format=","),
                    alt.Tooltip("cm_per_order:Q", title="CM/order (₹)", format="+.2f"),
                    alt.Tooltip("cm_total:Q", title="Total CM (₹)", format=",.0f"),
                ],
            )
        )
        st.altair_chart(
            (z_line + bar_city).properties(height=280),
            alt="Contribution margin per order by city comparing day and night",
        )

with col4:
    with st.container(border=True):
        st.subheader("Net GMV & order share by hour band")
        hb_df = (
            df.groupby("hour_band", as_index=False)
            .agg(
                orders=("order_id", "size"),
                net_gmv=("net_gmv", "sum"),
                cm_per_order=("contribution_margin", "mean"),
                refund_rate_pct=("refunded_gmv", lambda s: 0.0),
            )
        )
        hb_ref = df.groupby("hour_band").agg(ref=("refunded_gmv", "sum"), gmv=("gmv", "sum"))
        hb_df["refund_rate_pct"] = (hb_ref["ref"] / hb_ref["gmv"] * 100.0).reindex(hb_df["hour_band"]).values
        chart_hb = (
            alt.Chart(hb_df)
            .mark_bar()
            .encode(
                x=alt.X(
                    "hour_band:N",
                    title="Hour band (IST)",
                    sort=["00-04 Night", "06-12 Morning", "12-17 Afternoon", "17-22 Evening", "22-24 Late"],
                ),
                y=alt.Y("net_gmv:Q", title="Net GMV (₹)"),
                color=alt.Color(
                    "cm_per_order:Q",
                    title="CM/order (₹)",
                    scale=alt.Scale(scheme="redyellowgreen", domainMid=0),
                ),
                tooltip=[
                    "hour_band:N",
                    alt.Tooltip("orders:Q", format=","),
                    alt.Tooltip("net_gmv:Q", title="Net GMV (₹)", format=",.0f"),
                    alt.Tooltip("cm_per_order:Q", title="CM/order (₹)", format="+.2f"),
                    alt.Tooltip("refund_rate_pct:Q", title="Refund %", format=".2f"),
                ],
            )
            .properties(height=280)
        )
        st.altair_chart(chart_hb, alt="Net GMV by hour band colored by contribution margin per order")

# Row 4: Interactive Multi-level Drill-down
with st.container(border=True):
    hdr_l, hdr_r = st.columns([3, 2], vertical_alignment="bottom")
    with hdr_l:
        st.subheader("Interactive drill-down")
        st.caption("Inspect metrics at city, store, hour band, or promo-code granularity. Click a row to preview matching orders.")
    with hdr_r:
        drill_dim = st.segmented_control(
            "Group by",
            options=["City", "Store", "Hour band", "Experiment group", "Promo code"],
            default="Store",
            label_visibility="collapsed",
        )

    dim_col = {
        "City": "city",
        "Store": "store_id",
        "Hour band": "hour_band",
        "Experiment group": "experiment_group",
        "Promo code": "promo_code",
    }[drill_dim or "Store"]

    group_cols = [dim_col] if dim_col == "city" else ["city", dim_col]
    drill_df = (
        df.groupby(group_cols, as_index=False)
        .agg(
            orders=("order_id", "size"),
            customers=("customer_id", "nunique"),
            gmv=("gmv", "sum"),
            refunded_gmv=("refunded_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            aov=("gmv", "mean"),
            cm_per_order=("contribution_margin", "mean"),
            cm_total=("contribution_margin", "sum"),
            on_time_pct=("on_time", lambda s: s.mean() * 100.0),
        )
    )
    drill_df["refund_rate_pct"] = drill_df["refunded_gmv"] / drill_df["gmv"] * 100.0
    drill_df = drill_df.sort_values("cm_total", ascending=False).reset_index(drop=True)

    event = st.dataframe(
        drill_df.drop(columns=["refunded_gmv"]),
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key="overview_drill_table",
        column_config={
            "city": "City",
            "store_id": "Store",
            "hour_band": "Hour band",
            "experiment_group": "Group",
            "promo_code": "Promo",
            "orders": st.column_config.NumberColumn("Orders", format="%d"),
            "customers": st.column_config.NumberColumn("Customers", format="%d"),
            "gmv": st.column_config.NumberColumn("Gross GMV", format="₹%.0f"),
            "net_gmv": st.column_config.NumberColumn("Net GMV", format="₹%.0f"),
            "aov": st.column_config.NumberColumn("AOV", format="₹%.2f"),
            "cm_per_order": st.column_config.NumberColumn("CM / order", format="₹%.2f"),
            "cm_total": st.column_config.NumberColumn("Total CM", format="₹%.0f"),
            "on_time_pct": st.column_config.ProgressColumn("On-time %", min_value=0, max_value=100, format="%.1f%%"),
            "refund_rate_pct": st.column_config.NumberColumn("Refund %", format="%.2f%%"),
        },
        alt="Interactive drill-down table grouped by selected dimension",
    )

    sel_rows = event.selection.rows
    if sel_rows:
        sel = drill_df.iloc[sel_rows[0]]
        st.markdown(f"**Sample orders for {sel['city']}" + (f" · {sel[dim_col]}" if dim_col != "city" else "") + "**")
        sample_mask = df["city"] == sel["city"]
        if dim_col != "city":
            sample_mask = sample_mask & (df[dim_col] == sel[dim_col])
        sample_df = df.loc[
            sample_mask,
            [
                "order_id", "date_ist", "hour_ist", "store_id", "experiment_group",
                "gmv", "discount", "delivery_fee", "refunded_gmv", "rider_cost_per_order",
                "night_store_cost", "contribution_margin", "promised_minutes", "delivered_minutes", "on_time",
            ],
        ].head(50)
        st.dataframe(
            sample_df,
            hide_index=True,
            column_config={
                "gmv": st.column_config.NumberColumn("GMV", format="₹%.2f"),
                "discount": st.column_config.NumberColumn("Discount", format="₹%.2f"),
                "delivery_fee": st.column_config.NumberColumn("Fee", format="₹%.0f"),
                "refunded_gmv": st.column_config.NumberColumn("Refund", format="₹%.2f"),
                "rider_cost_per_order": st.column_config.NumberColumn("Rider", format="₹%.0f"),
                "night_store_cost": st.column_config.NumberColumn("Store cost", format="₹%.2f"),
                "contribution_margin": st.column_config.NumberColumn("CM", format="₹%.2f"),
            },
            alt="Sample delivered orders for the selected drill-down row",
        )
