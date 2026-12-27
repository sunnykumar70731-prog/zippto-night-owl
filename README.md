# Zippto Night Owl Analytics

End-to-end data cleaning, unit economics, A/B experiment readout, CFO decision memo, bonus analyses, and interactive **Streamlit** dashboard answering: **Do midnight–4 AM deliveries burn cash or build a habit?**

**Verdict:** **Restructure, don't shut down.** Free delivery drove **82% of the −₹6.32 L loss** while its lift decayed from **+36.6% (Week 9)** to **−0.03% (Week 16)**. At the ₹25 delivery fee (control), **Bengaluru (+₹10.58/order)** and **Mumbai (+₹4.31/order)** are already profitable. End free delivery, sunset `NIGHT15`, and consolidate Gurugram & Hyderabad to 2 night hub stores each.

## Project Structure

```
.
├── streamlit_app.py          # Multi-page Streamlit 1.67.0 dashboard entrypoint
├── app_pages/                # Overview, Unit Economics, Experiment, DQ & Q12, Bonus & Chat, CFO Memo
├── utils/data.py             # Cached parquet loaders & KPI helpers
├── .streamlit/config.toml    # Dual-mode (light/dark) dense dashboard theme
├── src/build_data.py         # Full cleaning, unit economics, stats, forecast & SQLite cross-check
├── sql/answers.sql           # Clean SQL CTEs + all 12 business questions
├── data_clean/               # Cleaned parquet tables, audit_log.json, analysis_summary.json
├── outputs/q12_answers.csv   # Exported 12-question answer table
├── CFO_MEMO.md               # 1-page CFO decision memo (M6)
├── REPORT.md                 # Complete report (M1–M7 + Bonus)
└── requirements.txt          # Python dependencies
```

## Quick Start

```bash
pip install -r requirements.txt
python src/build_data.py          # Rebuilds data_clean/ and verifies all 12 SQL answers
streamlit run streamlit_app.py    # Launches the interactive dashboard
```

## Deliverables Checklist

- **M1 Data Quality:** 6 issues documented with before/after counts (`REPORT.md`, Data quality page)
- **M2 Unit Economics:** Full margin bridge by hour band, city, experiment group, store-nights, and live break-even simulator
- **M3 12 Questions:** Exact answers + SQL queries (`sql/answers.sql`, `outputs/q12_answers.csv`), cross-verified in SQLite
- **M4 Experiment Readout:** SRM, pre-launch balance, Welch t-tests with 95% CIs, novelty decay regression
- **M5 Dashboard:** 6-page interactive Streamlit app with City, Hour Band, Week, and Experiment Group filters + order drill-down
- **M6 CFO Memo:** 1-page decision memo (`CFO_MEMO.md`, Dashboard Memo page)
- **M7 AI Judgment:** Specific checks, verifications, and traps caught (`REPORT.md`, Dashboard Memo page)
- **Bonus (+30):** Daytime halo test (naive vs DiD vs causal), 4-week night demand forecast (14,002 orders), and "Ask the Data" interactive chat
