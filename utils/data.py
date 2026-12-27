"""Shared cached data loaders and filter helpers for the Zippto Night Owl dashboard."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT / "data_clean"
SQL_PATH = ROOT / "sql" / "answers.sql"

CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
HOUR_BANDS = [
    "00-04 Night",
    "06-12 Morning",
    "12-17 Afternoon",
    "17-22 Evening",
    "22-24 Late",
]
EXP_GROUPS = ["control", "free_delivery"]


@st.cache_data(show_spinner="Loading cleaned order data...")
def load_orders() -> pd.DataFrame:
    df = pd.read_parquet(CLEAN_DIR / "orders_delivered.parquet")
    return df


@st.cache_data
def load_store_nights() -> pd.DataFrame:
    return pd.read_parquet(CLEAN_DIR / "store_nights.parquet")


@st.cache_data
def load_user_experiment() -> pd.DataFrame:
    return pd.read_parquet(CLEAN_DIR / "user_experiment.parquet")


@st.cache_data
def load_forecast() -> pd.DataFrame:
    return pd.read_parquet(CLEAN_DIR / "night_forecast.parquet")


@st.cache_data
def load_refunds() -> pd.DataFrame:
    return pd.read_parquet(CLEAN_DIR / "orders_refunds.parquet")


@st.cache_data
def load_cancelled() -> pd.DataFrame:
    return pd.read_parquet(CLEAN_DIR / "orders_cancelled.parquet")


@st.cache_data
def load_summary() -> dict:
    with open(CLEAN_DIR / "analysis_summary.json", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data
def load_audit() -> dict:
    with open(CLEAN_DIR / "audit_log.json", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data
def load_sql_text() -> str:
    return SQL_PATH.read_text(encoding="utf-8")


def filter_orders(
    df: pd.DataFrame,
    cities: list[str],
    hour_bands: list[str],
    week_range: tuple[int, int],
    exp_groups: list[str],
) -> pd.DataFrame:
    mask = (
        df["city"].isin(cities)
        & df["hour_band"].isin(hour_bands)
        & df["week"].between(week_range[0], week_range[1])
        & df["experiment_group"].isin(exp_groups)
    )
    return df.loc[mask]


def compute_kpis(df: pd.DataFrame) -> dict[str, float]:
    n = len(df)
    if n == 0:
        return {
            "orders": 0,
            "gmv": 0.0,
            "net_gmv": 0.0,
            "aov": 0.0,
            "cm_per_order": 0.0,
            "cm_total": 0.0,
            "on_time_pct": 0.0,
            "refund_rate_pct": 0.0,
            "repeat_rate_pct": 0.0,
            "customers": 0,
        }
    gmv = float(df["gmv"].sum())
    ref = float(df["refunded_gmv"].sum())
    cust_counts = df.groupby("customer_id").size()
    n_cust = int(len(cust_counts))
    n_rep = int((cust_counts >= 2).sum())
    return {
        "orders": int(n),
        "gmv": gmv,
        "net_gmv": gmv - ref,
        "aov": gmv / n,
        "cm_per_order": float(df["contribution_margin"].mean()),
        "cm_total": float(df["contribution_margin"].sum()),
        "on_time_pct": float(df["on_time"].mean() * 100.0),
        "refund_rate_pct": (ref / gmv * 100.0) if gmv > 0 else 0.0,
        "repeat_rate_pct": (n_rep / n_cust * 100.0) if n_cust > 0 else 0.0,
        "customers": n_cust,
    }


def format_inr(val: float, decimals: int = 0) -> str:
    sign = "-" if val < 0 else ""
    av = abs(val)
    if av >= 1e7:
        return f"{sign}₹{av / 1e7:.2f} Cr"
    if av >= 1e5:
        return f"{sign}₹{av / 1e5:.2f} L"
    return f"{sign}₹{av:,.{decimals}f}"
