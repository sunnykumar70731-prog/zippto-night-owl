"""Unit Economics page — Margin build-up, hour bands, city x group, break-even simulator, stores."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from utils.data import load_orders, load_store_nights, load_summary

summary = load_summary()
orders_all = load_orders()
sn_df = load_store_nights()
ue = summary["unit_economics"]
post = orders_all[orders_all["since_launch"]]
post_night = post[post["is_night"]]

st.caption(
    "Formula per `cost_sheet.json`: **Net revenue = 22% × (GMV − Discount) + Delivery fee**. "
    "**CM = Net revenue − Rider cost − ₹7 Packaging − Night store cost** (₹2,300/store-night across all 896 store-nights = ₹20,60,800)."
)

# Top comparison KPIs: Night Control vs Night Free Delivery vs Day
ctrl_s = summary["experiment"]["night_control_summary"]
free_s = summary["experiment"]["night_free_summary"]
day_s = summary["overall_post_launch"]["day"]
night_s = summary["overall_post_launch"]["night"]

with st.container(horizontal=True):
    st.metric("Day CM / order", f"₹{day_s['cm_per_order']:+,.2f}", delta=f"{day_s['orders']:,} orders", delta_color="off", border=True)
    st.metric("Night CM / order (blended)", f"₹{night_s['cm_per_order']:+,.2f}", delta=f"₹{night_s['cm_total']:,.0f} total", delta_color="inverse", border=True)
    st.metric("Night CM — Control (₹25)", f"₹{ctrl_s['cm_per_order']:+,.2f}", delta=f"₹{ctrl_s['cm_total']:,.0f} total", delta_color="inverse", border=True)
    st.metric("Night CM — Free deliv (₹0)", f"₹{free_s['cm_per_order']:+,.2f}", delta=f"₹{free_s['cm_total']:,.0f} total", delta_color="inverse", border=True)

# Margin bridge chart (Night vs Day)
col1, col2 = st.columns([1.2, 1])

with col1:
    with st.container(border=True):
        st.subheader("Per-order margin waterfall (post-launch)")
        bridge_target = st.segmented_control(
            "Segment",
            options=["Night (All)", "Night (Control ₹25)", "Night (Free ₹0)", "Day"],
            default="Night (All)",
            label_visibility="collapsed",
        )
        src = {
            "Night (All)": night_s,
            "Night (Control ₹25)": ctrl_s,
            "Night (Free ₹0)": free_s,
            "Day": day_s,
        }[bridge_target or "Night (All)"]

        steps = [
            ("GM on net goods", src["gm_goods_per_order"], "Revenue"),
            ("Delivery fee", src["delivery_fee_per_order"], "Revenue"),
            ("Rider cost", -src["rider_cost_per_order"], "Cost"),
            ("Packaging", -src["packaging_cost_per_order"], "Cost"),
            ("Night store cost", -src["night_store_cost_per_order"], "Cost"),
        ]
        cum = 0.0
        wf_rows = []
        for label, val, kind in steps:
            start = cum
            cum += val
            wf_rows.append({"step": label, "start": start, "end": cum, "delta": val, "kind": kind})
        wf_rows.append({"step": "Contribution margin", "start": 0.0, "end": src["cm_per_order"], "delta": src["cm_per_order"], "kind": "Total"})
        wf_df = pd.DataFrame(wf_rows)
        wf_order = [r["step"] for r in wf_rows]

        rule = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="#64748B").encode(y="y:Q")
        bars = (
            alt.Chart(wf_df)
            .mark_bar()
            .encode(
                x=alt.X("step:N", title="", sort=wf_order),
                y=alt.Y("start:Q", title="₹ per order"),
                y2="end:Q",
                color=alt.Color(
                    "kind:N",
                    title="Component",
                    scale=alt.Scale(domain=["Revenue", "Cost", "Total"], range=["#059669", "#DC2626", "#4F46E5"]),
                ),
                tooltip=[
                    "step:N",
                    alt.Tooltip("delta:Q", title="Amount (₹)", format="+.2f"),
                    alt.Tooltip("end:Q", title="Running total (₹)", format="+.2f"),
                ],
            )
        )
        labels = (
            alt.Chart(wf_df)
            .mark_text(dy=-8, fontWeight="bold", fontSize=11)
            .encode(
                x=alt.X("step:N", sort=wf_order),
                y=alt.Y("end:Q"),
                text=alt.Text("delta:Q", format="+.1f"),
            )
        )
        st.altair_chart(
            (rule + bars + labels).properties(height=300),
            alt="Waterfall breakdown of contribution margin per order from net revenue to margin",
        )

with col2:
    with st.container(border=True):
        st.subheader("CM per order by hour band (IST)")
        hb_df = pd.DataFrame(ue["by_hour_band"])
        rule_hb = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="#64748B").encode(y="y:Q")
        bar_hb = (
            alt.Chart(hb_df)
            .mark_bar()
            .encode(
                x=alt.X(
                    "hour_band:N",
                    title="Hour band",
                    sort=["00-04 Night", "06-12 Morning", "12-17 Afternoon", "17-22 Evening", "22-24 Late"],
                ),
                y=alt.Y("cm_per_order:Q", title="CM / order (₹)"),
                color=alt.condition(alt.datum.cm_per_order >= 0, alt.value("#059669"), alt.value("#DC2626")),
                tooltip=[
                    "hour_band:N",
                    alt.Tooltip("orders:Q", format=","),
                    alt.Tooltip("aov:Q", title="AOV (₹)", format=".2f"),
                    alt.Tooltip("net_revenue_per_order:Q", title="Net rev (₹)", format=".2f"),
                    alt.Tooltip("rider_cost_per_order:Q", title="Rider (₹)", format=".0f"),
                    alt.Tooltip("night_store_cost_per_order:Q", title="Store cost (₹)", format=".2f"),
                    alt.Tooltip("cm_per_order:Q", title="CM/order (₹)", format="+.2f"),
                ],
            )
        )
        st.altair_chart(
            (rule_hb + bar_hb).properties(height=300),
            alt="Contribution margin per order by hour band showing only night is negative",
        )

# Single-hour CM curve (00..23)
with st.container(border=True):
    st.subheader("Single-hour economics (00:00–23:59 IST, post-launch)")
    hr_df = pd.DataFrame(ue["by_hour"])
    hr_rule = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="#64748B").encode(y="y:Q")
    hr_line = (
        alt.Chart(hr_df)
        .mark_bar()
        .encode(
            x=alt.X("hour_ist:O", title="Hour of day (IST)"),
            y=alt.Y("cm_per_order:Q", title="CM / order (₹)"),
            color=alt.Color(
                "day_part:N",
                scale=alt.Scale(domain=["Day", "Night"], range=["#4F46E5", "#DC2626"]),
                title="Day-part",
            ),
            tooltip=[
                "hour_ist:O",
                alt.Tooltip("orders:Q", format=","),
                alt.Tooltip("aov:Q", title="AOV (₹)", format=".2f"),
                alt.Tooltip("rider_cost_per_order:Q", title="Rider (₹)", format=".0f"),
                alt.Tooltip("night_store_cost_per_order:Q", title="Store cost (₹)", format=".2f"),
                alt.Tooltip("cm_per_order:Q", title="CM/order (₹)", format="+.2f"),
            ],
        )
    )
    st.altair_chart(
        (hr_rule + hr_line).properties(height=250),
        alt="Contribution margin per order across every hour of day from 00 to 23 IST",
    )

# City x Experiment Group + Live Break-Even Simulator
col3, col4 = st.columns([1.3, 1])

with col3:
    with st.container(border=True):
        st.subheader("Night CM/order: city × experiment group")
        ce_df = pd.DataFrame(ue["by_city_experiment_night"])
        ce_rule = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="#64748B").encode(y="y:Q")
        ce_bar = (
            alt.Chart(ce_df)
            .mark_bar()
            .encode(
                x=alt.X("city:N", title="City", sort=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]),
                xOffset="experiment_group:N",
                y=alt.Y("cm_per_order:Q", title="CM / night order (₹)"),
                color=alt.Color(
                    "experiment_group:N",
                    title="Group",
                    scale=alt.Scale(domain=["control", "free_delivery"], range=["#059669", "#DC2626"]),
                ),
                tooltip=[
                    "city:N",
                    "experiment_group:N",
                    alt.Tooltip("orders:Q", format=","),
                    alt.Tooltip("actual_orders_per_store_night:Q", title="Orders/store-night", format=".1f"),
                    alt.Tooltip("breakeven_orders_per_store_night:Q", title="Break-even/sn", format=".1f"),
                    alt.Tooltip("cm_per_order:Q", title="CM/order (₹)", format="+.2f"),
                    alt.Tooltip("cm_total:Q", title="Total CM (₹)", format=",.0f"),
                ],
            )
        )
        st.altair_chart(
            (ce_rule + ce_bar).properties(height=290),
            alt="Night contribution margin per order by city and experiment group, showing Bengaluru and Mumbai positive in control",
        )
        st.dataframe(
            ce_df[["city", "experiment_group", "orders", "actual_orders_per_store_night", "breakeven_orders_per_store_night", "cm_per_order", "cm_total"]],
            hide_index=True,
            column_config={
                "city": "City",
                "experiment_group": "Group",
                "orders": st.column_config.NumberColumn("Orders", format="%d"),
                "actual_orders_per_store_night": st.column_config.NumberColumn("Orders / SN", format="%.1f"),
                "breakeven_orders_per_store_night": st.column_config.NumberColumn("Break-even / SN", format="%.1f"),
                "cm_per_order": st.column_config.NumberColumn("CM / order", format="₹%.2f"),
                "cm_total": st.column_config.NumberColumn("Total CM", format="₹%.0f"),
            },
            alt="Night unit economics summary by city and experiment group",
        )

with col4:
    with st.container(border=True):
        st.subheader("Interactive break-even simulator")
        st.caption("Model CFO levers: delivery fee, NIGHT15 promo removal, and store consolidation (2 vs 4 stores/city).")
        sim_fee = st.slider("Night delivery fee (₹)", min_value=0, max_value=45, value=25, step=5)
        sim_store_cost = st.slider("Store cost per night (₹)", min_value=1500, max_value=3000, value=2300, step=100)
        sim_drop_promo = st.toggle("End NIGHT15 promo (saves ₹10.84 avg disc)", value=False)
        sim_consolidate = st.toggle("Consolidate weak cities to 2 stores (GUR & HYD)", value=False)
        sim_vol_drop = st.slider("Assumed volume change from consolidation / fee (%)", min_value=-25, max_value=10, value=0, step=5)

        sim_rows = []
        for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
            sub = post_night[post_night["city"] == city]
            base_orders = len(sub)
            adj_orders = base_orders * (1.0 + sim_vol_drop / 100.0)
            n_stores = 2 if (sim_consolidate and city in ("Gurugram", "Hyderabad")) else 4
            disc = 0.0 if sim_drop_promo else float(sub["discount"].mean())
            aov = float(sub["gmv"].mean())
            rider = float(sub["rider_cost_per_order"].mean())
            cm_var = 0.22 * (aov - disc) + sim_fee - rider - 7.0
            total_store_cost = n_stores * 56 * sim_store_cost
            total_cm = adj_orders * cm_var - total_store_cost
            cm_per_ord = total_cm / adj_orders if adj_orders > 0 else 0.0
            be_sn = sim_store_cost / cm_var if cm_var > 0 else None
            sim_rows.append({
                "City": city,
                "Stores": n_stores,
                "Orders/SN": adj_orders / (n_stores * 56),
                "BE/SN": be_sn,
                "CM/order": cm_per_ord,
                "8-wk CM": total_cm,
            })
        sim_df = pd.DataFrame(sim_rows)
        tot_sim_cm = float(sim_df["8-wk CM"].sum())
        actual_cm = float(post_night["contribution_margin"].sum())
        st.metric(
            "Simulated 8-week night CM",
            f"₹{tot_sim_cm:+,.0f}",
            delta=f"₹{tot_sim_cm - actual_cm:+,.0f} vs actual",
            border=True,
        )
        st.dataframe(
            sim_df,
            hide_index=True,
            column_config={
                "Orders/SN": st.column_config.NumberColumn("Orders/SN", format="%.1f"),
                "BE/SN": st.column_config.NumberColumn("BE/SN", format="%.1f"),
                "CM/order": st.column_config.NumberColumn("CM/ord", format="₹%.2f"),
                "8-wk CM": st.column_config.NumberColumn("8-wk CM", format="₹%.0f"),
            },
            alt="Simulated 8-week night contribution margin by city under selected pricing and store levers",
        )

# Store-level table
with st.container(border=True):
    st.subheader("Night-enabled store leaderboard (all 16 stores, 896 store-nights)")
    st_df = pd.DataFrame(ue["by_store_night"]).sort_values("cm_total", ascending=False)
    st.dataframe(
        st_df[["store_id", "city", "nights", "orders", "orders_per_night", "gmv", "store_cost", "cm_per_order", "cm_total", "on_time_pct", "refund_rate_pct"]],
        hide_index=True,
        column_config={
            "store_id": "Store ID",
            "city": "City",
            "nights": "Nights",
            "orders": st.column_config.NumberColumn("Night orders", format="%d"),
            "orders_per_night": st.column_config.NumberColumn("Orders / night", format="%.1f"),
            "gmv": st.column_config.NumberColumn("GMV", format="₹%.0f"),
            "store_cost": st.column_config.NumberColumn("Fixed cost", format="₹%.0f"),
            "cm_per_order": st.column_config.NumberColumn("CM / order", format="₹%.2f"),
            "cm_total": st.column_config.NumberColumn("Total CM", format="₹%.0f"),
            "on_time_pct": st.column_config.ProgressColumn("On-time %", min_value=0, max_value=100, format="%.1f%%"),
            "refund_rate_pct": st.column_config.NumberColumn("Refund %", format="%.2f%%"),
        },
        alt="Performance table across all 16 night-enabled stores over 56 nights",
    )

# Refund sensitivity callout
with st.expander("Check sensitivity: how do refunds and NIGHT15 promo affect night margin?", on_change="rerun"):
    st.markdown(
        f"""
- **Headline cost-sheet formula (Q6):** Night CM = **₹{night_s['cm_per_order']:,.2f}/order** (Total: **₹{night_s['cm_total']:,.0f}**).
- **If subtracting 22% of refunded GMV (lost margin on goods):** Night CM = **₹{night_s['cm_after_refund_margin_per_order']:,.2f}/order**.
- **If subtracting 100% of refunded GMV (full write-off, no vendor recovery):** Night CM = **₹-34.44/order**.
- **NIGHT15 promo code:** Used on **5,317** night orders (18.1%) with avg discount **₹59.82**. AOV was **₹472.33** vs **₹475.68** with no promo — it eroded margin (**−₹32.91/order vs −₹19.00/order**) without lifting basket size.
        """
    )
