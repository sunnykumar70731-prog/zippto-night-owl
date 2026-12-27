"""CFO 1-page Decision Memo (M6) and AI Judgment Log (M7)."""

from __future__ import annotations

import streamlit as st

st.success(
    "**Recommendation: KEEP Night Owl — end free delivery immediately, discontinue `NIGHT15`, and consolidate Gurugram & Hyderabad from 4 night stores to 2 hub stores.** "
    "Do *not* shut down nights across the board: Bengaluru and Mumbai are already margin-positive at a ₹25 delivery fee.",
    icon=":material/gavel:",
    title="CFO Decision Memo — Zippto Night Owl (8-Week Launch Review)",
)

with st.container(border=True):
    st.markdown(
        """
**To:** Chief Financial Officer & VP Growth  
**From:** Data Analytics  
**Date:** December 2026 (covering 28 Sep – 22 Nov 2026, cleaned post-launch data)  
**Subject:** Night Owl — Unit Economics Verdict & Free-Delivery Experiment Readout

---

### 1. Decision
**Restructure, don't kill.** Nights currently lose **₹21.52/order** (**−₹6.32 L** over 8 weeks vs **+₹1.40 Cr** from day orders). However, the loss is **policy-driven, not demand-driven**. Three concrete changes turn Night Owl from **−₹6.32 L** into **+₹3.48 L / 8 weeks** (or **+₹1.58 L** even with a conservative −10% volume dip from consolidation):
1. **End free night delivery immediately** — move 100% of users to the **₹25 night fee** (tested cleanly on 20,902 control users).
2. **Sunset the `NIGHT15` promo code** — saves **₹10.84/order** in average night discounting (₹59.82 on the 18.1% of orders using it).
3. **Consolidate Gurugram & Hyderabad from 4 to 2 night-enabled hub stores each** — halves fixed store cost from ₹5.15 L to ₹2.58 L per city over 8 weeks while pushing density above the **~37 orders/store-night** break-even threshold (simulate trade-offs live on the *Unit economics* page).

---

### 2. Three Pieces of Evidence
- **Evidence 1 — Free delivery drove 82% of the cash burn and its lift vanished:**  
  `free_delivery` lost **−₹5.19 L (−₹32.91/order)** vs `control` **−₹1.13 L (−₹8.31/order)**. While the pooled 8-week A/B lift looks strong (**+14.85%**, p = 1.66×10⁻¹⁰), it was a **classic novelty spike**: lift declined linearly at **−4.26 pp/week** (R² = 0.814, p = 0.0022) from **+36.6% in Week 9** to **+7.5% in Week 15** and **−0.03% in Week 16**. Conversion never lifted significantly (+1.67%, p = 0.38).
- **Evidence 2 — High-density cities are already profitable at ₹25 delivery fee:**  
  Fixed night store cost (**₹2,300/store-night = ₹70.23/order** blended) separates winners from losers. Break-even at ₹25 fee is **36–38 orders/store-night** (vs 60–63 with free delivery). Under control pricing, **Bengaluru (45.0/sn)** delivers **+₹10.58/order (+₹50,076)** and **Mumbai (40.1/sn)** delivers **+₹4.31/order (+₹17,513)**. Only Gurugram (23.4/sn, **−₹37.14/order**) and Hyderabad (22.6/sn, **−₹38.24/order**) remain negative.
- **Evidence 3 — Growth's "day habit" halo is not supported by data:**  
  Night buyers ordered **3.439** day orders post-launch vs **3.437** for non-night buyers (+0.05%, p = 0.96). Within-user DiD is **−0.053 orders/user** (p = 0.089), and the randomized free-delivery effect on day orders is **+0.033** (+0.95%, p = 0.275 — not significant). High night repeat rate (**85.72%**) proves a loyal *night* cohort exists, but it does not spill into daytime orders.

---

### 3. Key Risks & Mitigations
| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **Longer ETAs from store consolidation** (GUR/HYD 4→2 stores) | Could push night on-time % below current **80.3%** and raise refunds (**2.72%** vs 1.81% day). | Pilot 2-hub model in **Hyderabad** first (worst CM: **−₹52.14/order**) with a 20-min SLA promise; monitor refund & churn rate for 4 weeks. |
| **SUTVA / shared rider pool in A/B test** | Ending free delivery slightly reduces rider congestion, potentially improving SLA and lowering wait friction. | Track Week 17–20 delivery time & cancellation rate after rolling off free delivery. |
| **Refund margin sensitivity** | Q6 cost-sheet formula excludes refunded goods loss. At 22% lost margin, night CM drops ₹2.84/order (**−₹24.36**); at 100% write-off, **−₹34.44**. | Address top refund drivers (SLA misses / stockouts) before expanding night assortment; keep ₹25 fee buffer intact. |
| **Sudden price shock for `free_delivery` cohort** | Short-term churn among frequent night buyers who never saw the ₹25 fee. | Grandfather a small **₹0 fee minimum-basket threshold** (e.g., ₹650+ cart) only if post-rollout retention dips >5%. |
        """
    )

with st.container(border=True):
    st.subheader("M7: AI Judgment — Where AI helped, how we checked it, and one place it was wrong")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**Where AI helped**")
        st.markdown(
            """
- Accelerated full-table profiling across **340,249** raw rows, spotting cross-system duplicates and the **+6.0h refund timestamp shift** instantly.
- Generated clean, parameterized SQL CTEs (`sql/answers.sql`), Welch t-test / delta-method CI code, and the multi-page Streamlit 1.67.0 dashboard.
- Built the Ridge trend + DOW forecast and interactive break-even simulator rapidly so we could stress-test CFO levers.
            """
        )
    with c2:
        st.markdown("**How we checked it**")
        st.markdown(
            """
- **Dual-engine cross-verification:** Every single one of the 12 business questions was executed in **both pandas and SQLite**, with automated assertions confirming exact agreement.
- **Referential integrity assertions:** Verified 100% of cleaned orders map to valid `stores.csv`, `riders.csv`, and `customers.csv` rows with zero city mismatches.
- **Zero-diff duplicate check:** Asserted that after UTC→IST conversion and city normalization, **0 fields differ** inside all 3,702 duplicate `order_id` pairs.
            """
        )
    with c3:
        st.markdown("**Where naive AI / first drafts fail**")
        st.markdown(
            """
- **Trap caught #1 (Duplicate dedup):** A naive `df.drop_duplicates()` removes only **1,133** exact full-row duplicates and leaves **2,569** cross-system duplicates (`app` vs `legacy_pos`) double-counted in GMV and order totals!
- **Trap caught #2 (Refund window):** Filtering `status == 'REFUNDED'` by the refund row's own `created_at` gives a **distorted 3.71% night vs 1.66% day refund rate** (because refunds are stamped exactly +6h after the parent order!) and pulls in **33** pre-launch refunds.
- **Trap caught #3 (Pooled A/B readout):** Reporting the headline **+14.85% lift** without checking weekly cohorts would trick leadership into keeping free delivery — even though Week 16 lift had already decayed to **−0.03%**.
            """
        )
