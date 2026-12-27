# Zippto Night Owl: Project Report

**Dataset:** `zippto_night_owl_v1.1` (340,249 raw order rows over 16 weeks, 3 Aug – 22 Nov 2026)  
**Post-launch window:** 28 Sep – 22 Nov 2026 (Weeks 9–16, 56 nights)  
**Files:** `src/build_data.py` · `sql/answers.sql` · `streamlit_app.py` · `CFO_MEMO.md` · `Zippto_Night_Owl_Report.docx`

---

## Short summary

Zippto started delivering between midnight and 4 AM in Bengaluru, Mumbai, Gurugram, and Hyderabad eight weeks ago. At the same time, half of users got free delivery at night and the other half paid ₹25. Finance says nights are burning cash and Growth says they build a daytime habit.

After cleaning the raw data and checking both arguments, the reality is somewhere in the middle. Nights *are* losing money right now (**−₹21.52/order**, or **−₹6.32 lakh** over 8 weeks). But shutting nights down across all four cities would be an overreaction. About **82%** of the loss comes from waiving the ₹25 delivery fee, and the extra orders from free delivery completely faded away by Week 16. If you look at the control group paying ₹25, **Bengaluru (+₹10.58/order)** and **Mumbai (+₹4.31/order)** are already profitable. On the other hand, Growth's daytime habit claim did not show up in the data.

My recommendation is to keep Night Owl running, end free night delivery, turn off `NIGHT15`, and trim Gurugram and Hyderabad from 4 night stores down to 2 hub stores each (piloting Hyderabad first since it loses the most).

---

## 1. Data cleaning

Before calculating any metric, I checked every column of `orders.csv` (340,249 rows) against `customers.csv`, `stores.csv`, and `riders.csv`. Here is everything I found and fixed:

| Issue | Rows affected | Before → After | How I fixed it |
| :--- | :--- | :--- | :--- |
| Duplicate `order_id` rows | 3,702 | 340,249 → 336,547 | Only 1,133 were exact row duplicates. Another 2,569 pairs came from `app` vs `legacy_pos` with different city spellings and UTC vs IST time. I normalized both first, checked there were zero differing fields inside each pair, and dropped duplicate `order_id`s. |
| UTC vs IST timestamps | 102,224 | 102,224 UTC → 0 UTC | Every `legacy_pos` row ended with `Z` (and no `app` row did). Converted to `Asia/Kolkata` (+05:30). Without this, 15,602 delivered orders (12,164 post-launch) fall into the wrong night/day bucket. |
| Dirty city names | 102,359 | 13 values → 4 cities | Lowercase strings, trailing spaces (like `'bengaluru '`), and aliases (`Bangalore`, `BLR`, `Bombay`, `Gurgaon`, `Hyd`). Mapped to canonical names and verified 100% match with `stores.csv` and `riders.csv`. |
| Test / QA orders | 917 raw (900 unique) | 336,547 → 335,647 | All `is_test = True` rows also had `customer_id = C_TEST_QA`, `order_id` prefix `T`, and GMV = ₹1.00. Excluded all of them. |
| Negative refund rows | 10,128 raw (10,005 clean) | Separate → Joined | Refunds sit as separate rows with `-R` appended to `order_id`. Stripped `-R` and joined summed refunds onto the parent delivered order so they aren't counted as separate orders. |
| Cancelled orders | 8,793 raw (8,661 clean) | Kept separately | No delivery time, not fulfilled. Moved to a separate table and excluded from delivered KPIs. |

One subtle thing I almost missed: every refund row is stamped **exactly 6.0 hours** after its parent order. If you filter refunds by their own timestamp instead of linking back by `order_id`, 33 pre-launch refunds spill into the post-launch window, and late-night/evening orders cross the night/day boundary. Linking refunds by `parent_order_id` fixes the refund rate from a distorted **3.71% night / 1.66% day** to the actual **2.72% night / 1.81% day**.

Final counts after cleaning: **335,647** total rows (**316,981** delivered, **10,005** refunds, **8,661** cancelled). Delivered orders cover exactly 16 weeks (3 Aug 2026 to 22 Nov 2026 IST), with 56 nights post-launch.

---

## 2. Unit economics

Following `cost_sheet.json` and `cost_rider_by_hour.csv`, net revenue is `0.22 × (GMV − discount) + delivery_fee`. Subtracting rider cost (₹58 at night, ₹42 in 22–24, ₹34 in daytime), packaging (₹7/order), and night store cost (₹2,300 × 16 night-enabled stores × 56 nights = **₹20,60,800** total, or **₹70.23/order** blended). Every single one of the 896 store-nights had at least 10 orders, so there were zero empty store-nights.

| Line item (post-launch) | Night (00–04 IST) | Day (04–24 IST) |
| :--- | ---: | ---: |
| Delivered orders | 29,343 | 144,383 |
| Average order value (GMV) | ₹475.08 | ₹575.30 |
| Average discount | −₹10.84 | −₹11.73 |
| Gross margin on net goods (22%) | ₹102.13 | ₹123.99 |
| Delivery fee | +₹11.58 | +₹15.00 |
| **Net revenue** | **₹113.71** | **₹138.99** |
| Rider cost | −₹58.00 | −₹34.81 |
| Packaging | −₹7.00 | −₹7.00 |
| Night store cost | −₹70.23 | ₹0.00 |
| **Contribution margin / order** | **−₹21.52** | **+₹97.17** |
| **Total 8-week CM** | **−₹6,31,513** | **+₹1,40,30,314** |

### Hour band breakdown

| Hour band (IST) | Orders | AOV (₹) | Net rev (₹) | Rider (₹) | Store cost (₹) | CM / order (₹) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| 00–04 Night | 29,343 | 475.08 | 113.71 | 58.00 | 70.23 | −21.52 |
| 06–12 Morning | 30,545 | 573.51 | 138.61 | 34.00 | 0.00 | +97.61 |
| 12–17 Afternoon | 39,435 | 579.37 | 139.88 | 34.00 | 0.00 | +98.88 |
| 17–22 Evening | 59,747 | 573.48 | 138.58 | 34.00 | 0.00 | +97.58 |
| 22–24 Late | 14,656 | 575.48 | 139.02 | 42.00 | 0.00 | +90.02 |

### City × experiment group (night orders)

Splitting the blended average by city and fee group is where the story actually becomes clear:

| City | Group | Orders | Orders / SN | Break-even / SN | CM / order | Total 8-wk CM |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| Bengaluru | Control (₹25) | 4,734 | 45.0 | 37.2 | +₹10.58 | +₹50,076 |
| Bengaluru | Free delivery (₹0) | 5,336 | 45.0 | 59.9 | −₹12.72 | −₹67,891 |
| Mumbai | Control (₹25) | 4,067 | 40.1 | 37.1 | +₹4.31 | +₹17,513 |
| Mumbai | Free delivery (₹0) | 4,906 | 40.1 | 63.1 | −₹20.78 | −₹1,01,935 |
| Gurugram | Control (₹25) | 2,385 | 23.4 | 37.7 | −₹37.14 | −₹88,580 |
| Gurugram | Free delivery (₹0) | 2,854 | 23.4 | 63.0 | −₹61.95 | −₹1,76,800 |
| Hyderabad | Control (₹25) | 2,403 | 22.6 | 36.3 | −₹38.24 | −₹92,000 |
| Hyderabad | Free delivery (₹0) | 2,658 | 22.6 | 61.6 | −₹64.74 | −₹1,71,896 |

At a ₹25 delivery fee, a store needs about 36–38 orders a night to cover ₹2,300. Bengaluru (45.0) and Mumbai (40.1) already clear that; Gurugram (23.4) and Hyderabad (22.6) are well below it. At the individual store level, `SBEN01` (Bengaluru) was the only store slightly positive even with half its orders free (+₹0.25/order, +₹637), while `SHYD00` (Hyderabad) lost the most (−₹53.82/order, −₹67,813).

Two extra checks:
- `NIGHT15` was used on 5,317 night orders (18.1%), averaging a ₹59.82 discount with *lower* AOV (₹472.33 vs ₹475.68 without promo). It just worsened night CM from −₹19.00 to −₹32.91/order.
- If you subtract refunds from CM (which `cost_sheet.json` leaves out), taking off 22% of refunded GMV brings night CM to **−₹24.36/order**, and a full 100% write-off brings it to **−₹34.44/order**.

---

## 3. Answers to the 12 business questions

All SQL queries live in [`sql/answers.sql`](sql/answers.sql) and were cross-checked against pandas in SQLite.

| Q# | Question | Answer | Query |
| ---: | :--- | :--- | :--- |
| 1 | Delivered orders after cleaning (all 16 weeks) | **316,981** | Q1 |
| 2 | Net GMV by city since launch (ranked) | #1 Bengaluru: ₹32,123,771.74 · #2 Mumbai: ₹29,164,027.49 · #3 Gurugram: ₹17,017,372.66 · #4 Hyderabad: ₹16,815,852.52 | Q2 |
| 3 | Share of orders since launch that are night (%) | **16.89%** (`29,343 / 173,726`) | Q3 |
| 4 | AOV (GMV) of night and day orders since launch | Night: **₹475.08** · Day: **₹575.30** | Q4 |
| 5 | On-time % (delivered ≤ promised) since launch | Night: **80.31%** (15-min SLA) · Day: **66.58%** (10-min SLA) | Q5 |
| 6 | Contribution margin per order (incl. store-nights) | Night: **−₹21.52** · Day: **+₹97.17** | Q6 |
| 7 | City with most negative night CM per order | **Hyderabad** (−₹52.14/order) | Q7 |
| 8 | Night repeat rate (2+ night orders since launch) | **85.72%** (`7,687 / 8,968`) | Q8 |
| 9 | Refund rate (refunded GMV / GMV) since launch | Night: **2.72%** · Day: **1.81%** | Q9 |
| 10 | Duplicate order rows removed | **3,702** (1,133 exact + 2,569 cross-system) | Q10 |
| 11 | Raw rows stamped in UTC | **102,224** (`legacy_pos`, trailing `Z`) | Q11 |
| 12 | Night orders / assigned user & % lift | Free: **0.746706** · Control: **0.650129** · Lift: **+14.85%** | Q12 |

---

## 4. Free-delivery experiment readout

Randomization checks passed on the big stuff: 21,098 users in `free_delivery` vs 20,902 in `control` (SRM χ² = 0.915, **p = 0.339**), city split is balanced (**p = 0.492**), and pre-launch Weeks 1–8 look identical for day orders/user (`3.408 vs 3.414`, p = 0.826) and GMV/user (`₹1,961.78 vs ₹1,972.91`, p = 0.534). Delivery fee enforcement is 100% clean. One small imbalance I noticed: average customer tenure is slightly lower in `free_delivery` (`253.6 vs 256.6 days`, p = 0.0088). That's only −1.15% and pre-launch spending matches, so I don't think it changes the conclusion, just flagging it honestly.

| Metric (ITT, Welch t-test) | Free delivery | Control | Rel. lift | p-value |
| :--- | ---: | ---: | ---: | ---: |
| Night conversion (≥1 order) | 21.53% | 21.18% | +1.67% | 0.377 (no) |
| Night orders / assigned user | 0.7467 | 0.6501 | +14.85% | 1.66e-10 (yes) |
| Frequency (among buyers) | 3.469 | 3.070 | +12.97% | 2.17e-29 (yes) |
| Repeat rate (among buyers) | 88.11% | 83.26% | +5.83% | 5.34e-11 (yes) |
| Night AOV (order-level) | ₹475.54 | ₹474.54 | +0.21% | 0.707 (no) |
| Night CM / assigned user | −₹24.58 | −₹5.41 | −354.6% | 4.88e-174 (yes) |
| Day orders / user (halo check) | 3.454 | 3.421 | +0.95% | 0.275 (no) |

The pooled +14.85% lift looks great until you split it by week. Free delivery started strong at **+36.57%** in Week 9, fell to **+12.05%** by Week 11, **+7.47%** in Week 15, and hit **−0.03%** in Week 16. A simple linear fit across Weeks 9–16 gives a slope of **−4.26 pp/week** (R² = 0.814, p = 0.0022). Basically, the test caught a temporary launch bump among existing buyers while losing ₹25 on every single order.

One caveat: both groups share the same 16 stores and 240 riders (a SUTVA violation), so higher demand from free delivery could have slightly congested riders for control users too.

---

## 5. Bonus analyses

- **Daytime halo test:** Night buyers placed **3.439** day orders post-launch vs **3.437** for non-night buyers (+0.05%, p = 0.960). Pre-launch (W1–W8) they were at **3.454** vs **3.399** (+1.61%, p = 0.130). Within-user DiD is **−0.053** orders/user (p = 0.089), and the randomized free-delivery effect on day orders is **+0.033** (+0.95%, p = 0.275). So there is no real daytime halo.
- **4-week night demand forecast (23 Nov – 20 Dec 2026):** Simple Ridge regression per city with `log(t+1)` and day-of-week dummies. Total 28-day forecast is **14,002** night orders (`Bengaluru: 4,728`, `Mumbai: 4,289`, `Gurugram: 2,604`, `Hyderabad: 2,381`). Kept the model simple on purpose because we only have 56 days of night data.
- **Ask the data chat:** Built into the Streamlit dashboard (`Bonus & Ask data` page). Uses deterministic pandas rules so it runs without an API key and never makes up numbers.

---

## 6. How I used AI (and where it slipped up)

- **Where AI helped:** Speeding up boilerplate—initial profiling script, SQL CTE formatting in `sql/answers.sql`, Welch t-test / delta-method CI helpers, and the Streamlit dashboard layout.
- **How I checked it:** Every single one of the 12 questions ran twice (pandas + SQLite) with assertions verifying they match. I checked dimension integrity against `stores.csv`, `riders.csv`, and `customers.csv`, and verified all 3,702 duplicate `order_id` pairs had zero field differences after cleaning.
- **Where it was wrong:** The first cleaning draft used `df.drop_duplicates()` across all columns, which only removed **1,133** rows instead of **3,702** because 2,569 duplicate pairs came from two systems (`app` IST / dirty city vs `legacy_pos` UTC / clean city). Similarly, filtering `status == 'REFUNDED'` directly by `created_at` produced a wrong **3.71% night / 1.66% day** refund rate because of the +6-hour refund delay (and included 33 pre-launch refunds). Both had to be fixed manually after inspecting the actual rows.
