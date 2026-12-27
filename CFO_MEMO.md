# Zippto Night Owl — CFO Decision Memo (1-Page)

**To:** Chief Financial Officer & VP Growth  
**From:** Data Analytics  
**Date:** December 2026 (evaluation window: 28 Sep – 22 Nov 2026, cleaned post-launch data)  
**Subject:** Night Owl Midnight–4 AM Delivery: Unit Economics & Free-Delivery Experiment Verdict

---

## Decision: Restructure Night Owl — Don't Shut It Down

Night orders currently lose **₹21.52/order** (**−₹6.32 L** over 8 weeks, compared with **+₹1.40 Cr** profit from day orders). However, the loss is driven by **free-delivery subsidies and excess night store capacity in two cities**, not weak unit economics across the board.

**Three immediate actions:**
1. **End free night delivery immediately** — roll all users onto the **₹25 night delivery fee** (validated on 20,902 control users).
2. **Discontinue the `NIGHT15` promo code** — saves **₹10.84/order** in average night discounting (used on 18.1% of night orders with zero AOV lift: ₹472.33 vs ₹475.68).
3. **Consolidate Gurugram & Hyderabad from 4 to 2 night-enabled hub stores each** — halves fixed night store cost (₹5.15 L → ₹2.58 L per city per 8 weeks) and pushes density above the **~37 orders/store-night** break-even threshold.

> *Illustrative run-rate impact:* Under a ₹25 fee, no `NIGHT15`, and 2 hub stores in Gurugram/Hyderabad, Night Owl flips from **−₹6.32 L** to **+₹3.48 L** per 8 weeks (or **+₹1.58 L** even under a conservative **−10% volume dip** from fewer stores).

---

## Three Pieces of Evidence

### 1. Free delivery caused 82% of the loss — and its demand lift evaporated
- **Margin impact:** `free_delivery` burned **−₹5.19 L (−₹32.91/order)** vs `control` **−₹1.13 L (−₹8.31/order)**.
- **Novelty decay:** The pooled 8-week A/B lift looks compelling (**+14.85%**, p = 1.66×10⁻¹⁰), but week-by-week lift decays linearly at **−4.26 pp/week** (R² = 0.814, p = 0.0022):
  - **Week 9:** +36.57% → **Week 11:** +12.05% → **Week 15:** +7.47% → **Week 16:** **−0.03%**
- **Mechanism:** Conversion did **not** lift significantly (**21.53% vs 21.18%**, +1.67%, p = 0.377). The temporary lift came strictly from existing night buyers ordering more often during launch novelty.

### 2. High-density cities are already profitable at the ₹25 fee
Fixed night store cost (**₹2,300/store-night = ₹70.23/order** blended) creates a sharp break-even threshold: **~36–38 orders/store-night** at ₹25 fee vs **~60–63** under free delivery.

| City | Orders / SN | Control (₹25 fee) CM/ord | Control 8-wk CM | Free (₹0 fee) CM/ord | Free 8-wk CM |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Bengaluru** | 45.0 | **+₹10.58** | **+₹50,076** | −₹12.72 | −₹67,891 |
| **Mumbai** | 40.1 | **+₹4.31** | **+₹17,513** | −₹20.78 | −₹101,935 |
| **Gurugram** | 23.4 | −₹37.14 | −₹88,580 | −₹61.95 | −₹176,800 |
| **Hyderabad** | 22.6 | −₹38.24 | −₹92,000 | −₹64.74 | −₹171,896 |

### 3. Growth's "daytime habit" claim is not supported by data
- **Post-launch daytime orders:** Night buyers placed **3.439** vs **3.437** for non-night buyers (+0.05%, p = 0.96).
- **Within-user DiD (post − pre):** **−0.053 orders/user** (p = 0.089 — flat to slightly negative).
- **Causal experiment effect on day orders:** **+0.0326 orders/user** (+0.95%, p = 0.275 — not significant).
- Night has strong *within-night* loyalty (**85.72% repeat rate**), but no measurable daytime spillover.

---

## Key Risks & Mitigations

| Risk | Mitigation |
| :--- | :--- |
| **Longer delivery times after 4→2 store consolidation** (could hurt **80.3%** on-time SLA & **2.72%** refund rate) | Pilot 2-hub model in **Hyderabad** first (worst CM: **−₹52.14/order**) with an explicit 20-min SLA promise; monitor cancellations, refunds, and churn for 4 weeks before rolling to Gurugram. |
| **Refund loss omitted in headline cost-sheet CM** | Subtracting 22% of refunded GMV shifts night CM from **−₹21.52** to **−₹24.36/order** (100% write-off: **−₹34.44**). Maintaining the ₹25 fee protects against this downside. |
| **SUTVA / rider pool congestion in the A/B test** | Ending free delivery frees up night riders, likely *improving* delivery times and reducing late-order refunds post-rollout. Track Weeks 17–20 SLA. |
| **Churn from price shock among `free_delivery` cohort** | Hold a contingency lever: free delivery only on high baskets (**₹650+**) if 4-week retention among former free-delivery buyers drops >5%. |
