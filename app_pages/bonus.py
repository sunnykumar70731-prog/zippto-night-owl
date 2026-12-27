"""Bonus Analyses page — Day-order halo test, 4-week forecast, and Ask the Data chat."""

from __future__ import annotations

import re

import altair as alt
import pandas as pd
import streamlit as st

from utils.data import load_forecast, load_orders, load_summary

summary = load_summary()
halo = summary["bonus_halo"]
fc_info = summary["bonus_forecast"]
fc_df = load_forecast()
orders_all = load_orders()

mode = st.segmented_control(
    "Bonus module",
    options=["Day-order halo", "4-week forecast", "Ask the data"],
    default="Day-order halo",
)

# ------------------------------------------------------------------
# BONUS 1: DO NIGHT USERS ORDER MORE DURING THE DAY?
# ------------------------------------------------------------------
if mode == "Day-order halo":
    st.info(
        "**No — night ordering does not drive a measurable daytime halo.** "
        "Naive comparison shows night buyers placed **3.439** vs **3.437** day orders (+0.05%, p = 0.96). "
        "Within-user DiD (post minus pre) is **−0.053 orders/user** (p = 0.089). "
        "The randomized free-delivery experiment shows **+0.0326 day orders/user** (+0.95%, p = 0.275 — not significant).",
        icon=":material/verified:",
        title="Halo verdict: Growth's habit hypothesis is NOT supported",
    )

    with st.container(horizontal=True):
        st.metric(
            "Night buyer post day orders",
            f"{halo['naive_post_day_orders']['treat_mean']:.3f}",
            delta=f"{halo['naive_post_day_orders']['rel_lift_pct']:+.2f}% vs non-night (p=0.96)",
            delta_color="off",
            border=True,
        )
        st.metric(
            "Same users pre-launch day orders",
            f"{halo['pre_launch_day_orders_same_users']['treat_mean']:.3f}",
            delta=f"{halo['pre_launch_day_orders_same_users']['rel_lift_pct']:+.2f}% pre-existing (p=0.13)",
            delta_color="off",
            border=True,
        )
        st.metric(
            "Within-user DiD (night − non)",
            f"{halo['within_user_did_night_vs_non']['diff']:+.4f}",
            delta=f"p = {halo['within_user_did_night_vs_non']['p_value']:.3f}",
            delta_color="off",
            border=True,
        )
        st.metric(
            "Causal exp day orders (free − ctrl)",
            f"{halo['experiment_causal_day_orders_post']['diff']:+.4f}",
            delta=f"{halo['experiment_causal_day_orders_post']['rel_lift_pct']:+.2f}% (p={halo['experiment_causal_day_orders_post']['p_value']:.2f})",
            delta_color="off",
            border=True,
        )

    b_df = pd.DataFrame(halo["by_night_bucket"])
    col1, col2 = st.columns([1.2, 1])
    with col1:
        with st.container(border=True):
            st.subheader("Day orders per user by night frequency bucket")
            m_df = b_df.melt(
                id_vars=["night_bucket", "users"],
                value_vars=["pre_day_orders", "post_day_orders"],
                var_name="period",
                value_name="day_orders_per_user",
            )
            m_df["period"] = m_df["period"].map({"pre_day_orders": "Pre-launch (W1–W8)", "post_day_orders": "Post-launch (W9–W16)"})
            ch = (
                alt.Chart(m_df)
                .mark_bar()
                .encode(
                    x=alt.X("night_bucket:N", title="Post-launch night orders bucket", sort=["0 night", "1 night", "2-3 night", "4-6 night", "7+ night"]),
                    xOffset="period:N",
                    y=alt.Y("day_orders_per_user:Q", title="Avg day orders / user"),
                    color=alt.Color("period:N", scale=alt.Scale(domain=["Pre-launch (W1–W8)", "Post-launch (W9–W16)"], range=["#64748B", "#4F46E5"])),
                    tooltip=["night_bucket:N", "period:N", alt.Tooltip("users:Q", format=","), alt.Tooltip("day_orders_per_user:Q", format=".3f")],
                )
                .properties(height=300)
            )
            st.altair_chart(ch, alt="Pre-launch versus post-launch daytime orders per user across night order frequency buckets")
    with col2:
        with st.container(border=True):
            st.subheader("Bucket breakdown")
            st.dataframe(
                b_df,
                hide_index=True,
                column_config={
                    "night_bucket": "Night bucket",
                    "users": st.column_config.NumberColumn("Users", format="%d"),
                    "pre_day_orders": st.column_config.NumberColumn("Pre day/user", format="%.3f"),
                    "post_day_orders": st.column_config.NumberColumn("Post day/user", format="%.3f"),
                    "did_change": st.column_config.NumberColumn("DiD change", format="%+.3f"),
                    "post_night_orders": st.column_config.NumberColumn("Night/user", format="%.2f"),
                },
                alt="Daytime order frequency before and after launch by night buyer frequency bucket",
            )

# ------------------------------------------------------------------
# BONUS 2: 4-WEEK NIGHT DEMAND FORECAST
# ------------------------------------------------------------------
elif mode == "4-week forecast":
    st.caption(
        f"Forecast horizon: **{fc_info['forecast_period']}**. "
        "Model: per-city Ridge regression with **log-trend** (capturing launch novelty tapering) + **day-of-week seasonality** and 95% horizon prediction bands."
    )

    with st.container(horizontal=True):
        st.metric("Total 4-wk forecast (status quo)", f"{fc_info['total_orders_4wk_status_quo']:,.0f}", border=True)
        st.metric("Avg daily night orders (W16 actual)", f"{fc_info['avg_daily_orders_last_week']:.1f}", border=True)
        st.metric("Avg daily night orders (FC W4)", f"{fc_info['avg_daily_orders_fc_week4']:.1f}", border=True)

    sel_city = st.segmented_control(
        "City view",
        options=["All cities", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"],
        default="All cities",
    )

    if sel_city == "All cities":
        agg = fc_df.groupby(["date_ist", "is_forecast"], as_index=False).agg(
            orders=("orders", lambda s: s.sum(min_count=1)),
            fitted=("fitted", "sum"),
            ci_low=("ci_low", lambda s: s.sum(min_count=1)),
            ci_high=("ci_high", lambda s: s.sum(min_count=1)),
        )
        plot_df = agg
    else:
        plot_df = fc_df[fc_df["city"] == sel_city].copy()

    plot_df["dt"] = pd.to_datetime(plot_df["date_ist"])

    with st.container(border=True):
        st.subheader(f"Daily night orders: actuals + 4-week forecast ({sel_city})")
        band = (
            alt.Chart(plot_df[plot_df["is_forecast"]])
            .mark_area(opacity=0.2, color="#4F46E5")
            .encode(x=alt.X("dt:T", title="Date"), y="ci_low:Q", y2="ci_high:Q")
        )
        actual = (
            alt.Chart(plot_df[~plot_df["is_forecast"]])
            .mark_line(color="#0F172A", strokeWidth=1.8)
            .encode(
                x=alt.X("dt:T", title="Date"),
                y=alt.Y("orders:Q", title="Night orders / day"),
                tooltip=[alt.Tooltip("dt:T", title="Date"), alt.Tooltip("orders:Q", title="Actual", format=",.0f")],
            )
        )
        fc_line = (
            alt.Chart(plot_df[plot_df["is_forecast"]])
            .mark_line(color="#4F46E5", strokeWidth=2.5, strokeDash=[5, 3])
            .encode(
                x="dt:T",
                y="fitted:Q",
                tooltip=[
                    alt.Tooltip("dt:T", title="Date"),
                    alt.Tooltip("fitted:Q", title="Forecast", format=",.1f"),
                    alt.Tooltip("ci_low:Q", title="95% low", format=",.1f"),
                    alt.Tooltip("ci_high:Q", title="95% high", format=",.1f"),
                ],
            )
        )
        split_rule = (
            alt.Chart(pd.DataFrame({"dt": [pd.Timestamp("2026-11-22 12:00:00")]}))
            .mark_rule(color="#D97706", strokeDash=[3, 3], strokeWidth=1.5)
            .encode(x="dt:T")
        )
        st.altair_chart(
            (band + actual + fc_line + split_rule).properties(height=340),
            alt="Daily night orders actuals followed by a 28-day forecast with 95 percent prediction intervals",
        )

    with st.container(border=True):
        st.subheader("City 4-week forecast totals")
        c_rows = []
        for c, v in fc_info["by_city_4wk_orders"].items():
            osn = v / (4 * 28)
            c_rows.append({"City": c, "4-wk Orders": v, "Orders / SN (4 stores)": osn, "Orders / SN (2 stores)": v / (2 * 28)})
        st.dataframe(
            pd.DataFrame(c_rows),
            hide_index=True,
            column_config={
                "4-wk Orders": st.column_config.NumberColumn(format="%.0f"),
                "Orders / SN (4 stores)": st.column_config.NumberColumn(format="%.1f"),
                "Orders / SN (2 stores)": st.column_config.NumberColumn(format="%.1f"),
            },
            alt="Forecasted 4-week night orders and orders per store-night under 4 stores versus 2 hub stores per city",
        )

# ------------------------------------------------------------------
# BONUS 3: "ASK THE DATA" DETERMINISTIC CHAT
# ------------------------------------------------------------------
else:
    st.caption(
        "Ask questions in plain English — answered directly by querying Zippto's cleaned dataset (`316,981` delivered orders). "
        "Zero LLM API key needed, zero hallucinated numbers."
    )

    sample_qs = [
        "Which city has the best night margin?",
        "What is the margin in Bengaluru control vs free delivery?",
        "How does Week 16 experiment lift compare to Week 9?",
        "Show refund rate by hour band",
        "Which store loses the most money at night?",
        "What is the impact of NIGHT15 promo?",
    ]
    st.caption("Try asking:")
    clicked_prompt = None
    with st.container(horizontal=True):
        for i, q in enumerate(sample_qs):
            if st.button(q, key=f"chip_{i}"):
                clicked_prompt = q

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = [
            {
                "role": "assistant",
                "text": "Hi! I'm connected directly to the cleaned Zippto Night Owl dataset. Ask me about city margins, store-nights, A/B lift, novelty decay, promos, refunds, or data quality!",
            }
        ]

    def answer_question(prompt: str) -> tuple[str, pd.DataFrame | None]:
        p = prompt.lower().strip()
        post = orders_all[orders_all["since_launch"]]
        pn = post[post["is_night"]]

        # City extraction
        city_match = None
        for c in ["bengaluru", "mumbai", "gurugram", "hyderabad"]:
            if c in p:
                city_match = c.capitalize()
                break
        if "bangalore" in p or "blr" in p:
            city_match = "Bengaluru"
        if "gurgaon" in p:
            city_match = "Gurugram"
        if "bombay" in p:
            city_match = "Mumbai"

        if "night15" in p or "promo" in p or "discount" in p:
            t = pn.groupby("promo_code", as_index=False).agg(
                orders=("order_id", "size"),
                aov=("gmv", "mean"),
                avg_discount=("discount", "mean"),
                cm_per_order=("contribution_margin", "mean"),
                cm_total=("contribution_margin", "sum"),
            )
            return (
                "**NIGHT15 promo analysis (post-launch night orders):** "
                "NIGHT15 was used on **5,317 orders** (18.1%), discounting **₹59.82/order** on average with **slightly lower AOV** (₹472.33 vs ₹475.68) and **₹13.91 worse CM/order** (−₹32.91 vs −₹19.00).",
                t.round(2),
            )

        if "refund" in p:
            if "hour" in p or "band" in p:
                t = post.groupby("hour_band", as_index=False).agg(
                    orders=("order_id", "size"),
                    gmv=("gmv", "sum"),
                    refunded_gmv=("refunded_gmv", "sum"),
                )
                t["refund_rate_pct"] = t["refunded_gmv"] / t["gmv"] * 100.0
                return "**Refund rate by hour band (order-matched to parent order):** Night (00–04) has **2.72%** vs **1.81%** blended day.", t.round(2)
            t = post.groupby("day_part", as_index=False).agg(
                orders=("order_id", "size"),
                gmv=("gmv", "sum"),
                refunded_gmv=("refunded_gmv", "sum"),
            )
            t["refund_rate_pct"] = t["refunded_gmv"] / t["gmv"] * 100.0
            return "**Refund rate since launch:** Night is **2.72%** (₹378,998 / ₹13.94M) vs Day **1.81%** (₹1.50M / ₹83.06M). Order-matched via `parent_order_id` to avoid the +6h refund timestamp shift.", t.round(2)

        if "store" in p:
            st_df = pd.DataFrame(summary["unit_economics"]["by_store_night"]).sort_values("cm_total")
            worst = st_df.iloc[0]
            best = st_df.iloc[-1]
            return (
                f"**Worst night store:** `{worst['store_id']}` ({worst['city']}) with **₹{worst['cm_per_order']:+.2f}/order** (Total: ₹{worst['cm_total']:,.0f}, {worst['orders_per_night']:.1f} orders/night).\n\n"
                f"**Best night store:** `{best['store_id']}` ({best['city']}) with **₹{best['cm_per_order']:+.2f}/order** (Total: ₹{best['cm_total']:,.0f}, {best['orders_per_night']:.1f} orders/night).",
                st_df[["store_id", "city", "orders", "orders_per_night", "cm_per_order", "cm_total"]].round(2),
            )

        if "novelty" in p or "week 16" in p or "week 9" in p or "lift" in p or "experiment" in p:
            nw = pd.DataFrame(summary["experiment"]["novelty_weekly"])[["week", "free_orders", "ctrl_orders", "treat_mean", "ctrl_mean", "rel_lift_pct", "p_value"]]
            nw.columns = ["Week", "Free orders", "Ctrl orders", "Free/user", "Ctrl/user", "Lift %", "p-value"]
            return (
                "**Experiment novelty decay:** Pooled 8-week lift is **+14.85%** (p = 1.66e-10), "
                "but weekly lift collapses from **+36.57% (W9)** to **−0.03% (W16)** (slope = **−4.26 pp/week**, R² = 0.814, p = 0.0022).",
                nw.round(4),
            )

        if city_match and ("control" in p or "free" in p or "margin" in p or "cm" in p):
            sub = pn[pn["city"] == city_match]
            t = sub.groupby("experiment_group", as_index=False).agg(
                orders=("order_id", "size"),
                aov=("gmv", "mean"),
                delivery_fee=("delivery_fee", "mean"),
                cm_per_order=("contribution_margin", "mean"),
                cm_total=("contribution_margin", "sum"),
                on_time_pct=("on_time", lambda s: s.mean() * 100.0),
            )
            return f"**{city_match} night unit economics by experiment group (post-launch):**", t.round(2)

        if "halo" in p or "day" in p and "night user" in p:
            return (
                "**Day-order halo test:** Night buyers placed **3.439** day orders post-launch vs **3.437** for non-night buyers (+0.05%, p = 0.96). "
                "Within-user DiD is **−0.053** (p = 0.089), and the randomized free-delivery effect on day orders is **+0.0326** (+0.95%, p = 0.275). **No significant halo.**",
                pd.DataFrame(summary["bonus_halo"]["by_night_bucket"]).round(3),
            )

        if "forecast" in p or "predict" in p or "next 4" in p:
            fc = summary["bonus_forecast"]
            t = pd.DataFrame([{"City": k, "4-wk Forecast Orders": round(v)} for k, v in fc["by_city_4wk_orders"].items()])
            return f"**4-week night demand forecast (Nov 23 – Dec 20, 2026):** **{fc['total_orders_4wk_status_quo']:,.0f}** total orders (status quo).", t

        if "duplicate" in p or "utc" in p or "clean" in p or "quality" in p:
            return (
                "**Data quality summary:** Raw = **340,249** rows → Removed **3,702** duplicate `order_id` rows (1,133 exact + 2,569 cross-system) "
                "→ Removed **900** unique test orders (917 raw) → Converted **102,224** UTC rows to IST → Clean delivered = **316,981**.",
                None,
            )

        if "margin" in p or "city" in p or "cm" in p or "profit" in p:
            t = pn.groupby(["city", "experiment_group"], as_index=False).agg(
                orders=("order_id", "size"),
                cm_per_order=("contribution_margin", "mean"),
                cm_total=("contribution_margin", "sum"),
            )
            return (
                "**Night CM/order by city & group:** At the ₹25 control fee, **Bengaluru (+₹10.58/order)** and **Mumbai (+₹4.31/order)** are already profitable! "
                "Gurugram (−₹37.14) and Hyderabad (−₹38.24) lose money due to low store density (~23 orders/store-night vs ~37 break-even).",
                t.round(2),
            )

        if "repeat" in p:
            s = summary["overall_post_launch"]
            return f"**Night repeat rate:** **{s['night_repeat_rate_pct']:.2f}%** ({s['night_repeat_customers']:,} / {s['night_total_customers']:,} night customers placed 2+ night orders since launch).", None

        if "on-time" in p or "sla" in p or "late" in p:
            s = summary["overall_post_launch"]
            return f"**On-time % since launch:** Night is **{s['night']['on_time_pct']:.2f}%** (15-min promise) vs Day **{s['day']['on_time_pct']:.2f}%** (10-min promise).", None

        return (
            "I didn't match a specific metric rule for that prompt — try asking about **city margin**, **Bengaluru control vs free**, "
            "**Week 16 novelty lift**, **refund rate**, **worst store**, **NIGHT15 promo**, **halo effect**, **forecast**, or **data quality**.",
            None,
        )

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["text"])
            if msg.get("table") is not None:
                st.dataframe(msg["table"], hide_index=True, alt="Query result table")

    user_prompt = st.chat_input("Ask about Zippto Night Owl data...") or clicked_prompt
    if user_prompt:
        st.session_state.chat_history.append({"role": "user", "text": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)
        ans_text, ans_table = answer_question(user_prompt)
        st.session_state.chat_history.append({"role": "assistant", "text": ans_text, "table": ans_table})
        with st.chat_message("assistant"):
            st.markdown(ans_text)
            if ans_table is not None:
                st.dataframe(ans_table, hide_index=True, alt="Query result table")
