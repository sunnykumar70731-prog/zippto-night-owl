"""Zippto Night Owl Analytics — Multi-page Streamlit Dashboard."""

from __future__ import annotations

import streamlit as st

from utils.data import CITIES, EXP_GROUPS, HOUR_BANDS

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon=":material/dark_mode:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize shared filter state once
if "f_cities" not in st.session_state:
    st.session_state.f_cities = CITIES.copy()
if "f_hour_bands" not in st.session_state:
    st.session_state.f_hour_bands = HOUR_BANDS.copy()
if "f_week_range" not in st.session_state:
    st.session_state.f_week_range = (9, 16)
if "f_exp_groups" not in st.session_state:
    st.session_state.f_exp_groups = EXP_GROUPS.copy()

# Sidebar global filters
with st.sidebar:
    st.markdown("### :material/dark_mode: Zippto Night Owl")
    st.caption("Midnight–4 AM launch evaluation · 16 weeks (Aug–Nov 2026)")
    st.divider()

    st.markdown("**Global filters**")
    st.multiselect(
        "Cities",
        options=CITIES,
        key="f_cities",
        help="Filter orders across all overview KPIs and drill-downs.",
    )
    st.multiselect(
        "Hour bands (IST)",
        options=HOUR_BANDS,
        key="f_hour_bands",
        help="00–04 IST is defined as Night; all other bands are Day.",
    )
    st.slider(
        "Weeks (Launch = W9–W16)",
        min_value=1,
        max_value=16,
        key="f_week_range",
        help="Weeks 1–8 are pre-launch (Aug 3 – Sep 27); Weeks 9–16 are post-launch (Sep 28 – Nov 22).",
    )
    st.pills(
        "Experiment group",
        options=EXP_GROUPS,
        selection_mode="multi",
        key="f_exp_groups",
        format_func=lambda g: "Control (₹25 fee)" if g == "control" else "Free delivery (₹0)",
    )

    if st.button("Reset to post-launch", icon=":material/restart_alt:", width="stretch"):
        st.session_state.f_cities = CITIES.copy()
        st.session_state.f_hour_bands = HOUR_BANDS.copy()
        st.session_state.f_week_range = (9, 16)
        st.session_state.f_exp_groups = EXP_GROUPS.copy()
        st.rerun()

    st.divider()
    st.caption(
        "Clean dataset: 316,981 delivered orders · 3,702 dups removed · "
        "900 unique test orders removed · 102,224 UTC rows converted to IST."
    )

# Navigation
page = st.navigation(
    [
        st.Page(
            "app_pages/overview.py",
            title="Overview",
            icon=":material/dashboard:",
            help="Executive KPIs, filtered trends, city comparisons, and multi-level drill-down.",
        ),
        st.Page(
            "app_pages/unit_economics.py",
            title="Unit economics",
            icon=":material/account_balance_wallet:",
            help="Margin build-up by hour band, city, experiment group, break-even simulator, and store-nights.",
        ),
        st.Page(
            "app_pages/experiment.py",
            title="Experiment",
            icon=":material/science:",
            help="Free-delivery A/B readout: SRM, balance checks, treatment effects, CIs, and novelty decay.",
        ),
        st.Page(
            "app_pages/data_quality.py",
            title="Data quality & Q12",
            icon=":material/fact_check:",
            help="Full M1 cleaning audit (before/after counts) and all 12 business questions with SQL.",
        ),
        st.Page(
            "app_pages/bonus.py",
            title="Bonus & Ask data",
            icon=":material/auto_awesome:",
            help="Day-order halo test, 4-week night demand forecast, and interactive Q&A chat.",
        ),
        st.Page(
            "app_pages/memo.py",
            title="CFO memo & AI",
            icon=":material/description:",
            help="1-page CFO decision memo, risks, action plan, and honest AI judgment log.",
        ),
    ],
    position="top",
)

st.title(page.title, icon=page.icon)
page.run()
