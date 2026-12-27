"""Data Quality Audit (M1) and The 12 Business Questions (M3) page."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from utils.data import load_audit, load_sql_text, load_summary

audit = load_audit()
summary = load_summary()
sql_text = load_sql_text()

st.caption(
    "Every planted data quality issue audited with exact before/after counts, "
    "plus all 12 official business questions cross-verified against SQLite."
)

# Top reconciliation funnel metrics
with st.container(horizontal=True):
    st.metric("Raw rows (orders.csv)", f"{audit['raw_rows']:,}", border=True)
    st.metric("Duplicates removed", f"{audit['issues'][0]['rows_affected_raw']:,}", delta="1,133 exact + 2,569 cross-system", delta_color="off", border=True)
    st.metric("Test rows removed", f"{audit['issues'][3]['unique_after_dedup']:,}", delta="917 raw (17 were dups)", delta_color="off", border=True)
    st.metric("UTC rows converted", f"{audit['issues'][1]['rows_affected_raw']:,}", delta="12,164 post-launch flipped N/D", delta_color="off", border=True)
    st.metric("Clean delivered orders", f"{audit['clean_delivered_rows']:,}", delta=f"{audit['clean_refund_rows']:,} refunds joined", delta_color="off", border=True)

# M1 Data Quality Table
with st.container(border=True):
    st.subheader("M1: Data quality audit log")
    dq_rows = []
    for item in audit["issues"]:
        dq_rows.append({
            "Issue": item["issue"],
            "Raw rows affected": item["rows_affected_raw"],
            "Before": item.get("before_count", item.get("before_unique_values", item["rows_affected_raw"])),
            "After": item.get("after_count", item.get("after_unique_values", item.get("clean_refund_rows", item.get("clean_cancelled_rows", 0)))),
            "Fix applied": item["fix"],
        })
    st.dataframe(
        pd.DataFrame(dq_rows),
        hide_index=True,
        column_config={
            "Issue": st.column_config.TextColumn(width="medium"),
            "Raw rows affected": st.column_config.NumberColumn(format="%d"),
            "Before": st.column_config.NumberColumn(format="%d"),
            "After": st.column_config.NumberColumn(format="%d"),
            "Fix applied": st.column_config.TextColumn(width="large"),
        },
        alt="Data quality audit log detailing every issue, row counts before and after, and fix applied",
    )

col1, col2 = st.columns(2)

with col1:
    with st.container(border=True):
        st.subheader("Raw city spelling variants (13 → 4 canonical)")
        city_raw = pd.DataFrame(
            [{"raw_city": repr(k).strip("'"), "rows": v} for k, v in audit["city_raw_counts"].items()]
        ).sort_values("rows", ascending=False)
        ch_city = (
            alt.Chart(city_raw)
            .mark_bar()
            .encode(
                y=alt.Y("raw_city:N", title="Raw city string", sort="-x"),
                x=alt.X("rows:Q", title="Raw row count"),
                color=alt.condition(
                    alt.FieldOneOfPredicate(field="raw_city", oneOf=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]),
                    alt.value("#059669"),
                    alt.value("#D97706"),
                ),
                tooltip=["raw_city:N", alt.Tooltip("rows:Q", format=",")],
            )
            .properties(height=320)
        )
        st.altair_chart(ch_city, alt="Bar chart of raw city string variants showing 9 dirty variants requiring standardization")

with col2:
    with st.container(border=True):
        st.subheader("Why UTC & refund timestamps matter")
        st.markdown(
            f"""
**1. Cross-system duplicates (`2,569` pairs)**
- Only **1,133** duplicates are exact full-row matches.
- The other **2,569** pairs look different because one copy came from `app` (IST, lowercase/alias city) and the other from `legacy_pos` (UTC `Z`, canonical city).
- After converting timestamps and standardizing cities, **0 fields differ** inside any duplicate pair!

**2. UTC → IST conversion (`102,224` raw rows)**
- Forgetting to add `+05:30` misclassifies **15,602** delivered orders (**12,164** post-launch!) between Night (00–04) and Day.

**3. Refund +6.0h timestamp shift (`10,005` clean refund rows)**
- Every refund row is stamped **exactly 6.0 hours** after its parent order!
- **33** refunds placed after launch belong to *pre-launch* orders.
- Joining by `parent_order_id` (stripping `-R`) fixes night refund attribution: **2.72%** night vs **1.81%** day (instead of a distorted **3.71%** vs **1.66%** if filtering by refund timestamp!).
            """
        )

# M3: 12 Business Questions Answer Table
with st.container(border=True):
    h_l, h_r = st.columns([3, 1], vertical_alignment="bottom")
    with h_l:
        st.subheader("M3: The 12 business questions (SQLite-verified)")
    with h_r:
        q_df = pd.DataFrame(summary["q12_answers"])
        st.download_button(
            "Download answers CSV",
            data=q_df.to_csv(index=False).encode("utf-8"),
            file_name="zippto_q12_answers.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )
    st.dataframe(
        q_df,
        hide_index=True,
        column_config={
            "Q": st.column_config.NumberColumn("Q#", width="small"),
            "Question": st.column_config.TextColumn(width="large"),
            "Answer": st.column_config.TextColumn(width="large"),
        },
        alt="Answers to all 12 official Zippto Night Owl business questions",
    )

with st.expander("View full SQL queries (sql/answers.sql)", on_change="rerun"):
    st.code(sql_text, language="sql")
