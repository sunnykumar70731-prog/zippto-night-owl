-- =============================================================================
-- Zippto Night Owl: SQL Cleaning Pipeline & The 12 Business Questions
-- =============================================================================
-- Dialect: Standard SQL (PostgreSQL / DuckDB / SQLite-compatible expressions
--          noted where timestamp functions differ).
-- Definitions:
--   * Night        = orders placed 00:00 to 03:59 IST (hour IN (0, 1, 2, 3))
--   * Day          = everything else (04:00 to 23:59 IST)
--   * Since launch = created_at_ist >= '2026-09-28 00:00:00+05:30' (Weeks 9-16)
--   * Clean data   = deduplicated on order_id, test orders excluded, city
--                    spellings standardized, timestamps in IST, refunds linked
--                    via parent_order_id = REPLACE(order_id, '-R', '')
-- =============================================================================

-- -----------------------------------------------------------------------------
-- CLEANING CTEs (shared across queries)
-- -----------------------------------------------------------------------------
WITH normalized AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        rider_id,
        CASE LOWER(TRIM(city))
            WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'bangalore' THEN 'Bengaluru'
            WHEN 'blr'       THEN 'Bengaluru'
            WHEN 'mumbai'    THEN 'Mumbai'
            WHEN 'bombay'    THEN 'Mumbai'
            WHEN 'gurugram'  THEN 'Gurugram'
            WHEN 'gurgaon'   THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad'
            WHEN 'hyd'       THEN 'Hyderabad'
        END AS city,
        -- Convert legacy_pos UTC timestamps (+00:00) to IST (+05:30)
        CASE
            WHEN source_system = 'legacy_pos'
                THEN CAST(created_at AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata'
            ELSE CAST(created_at AS TIMESTAMP)
        END AS created_at_ist,
        source_system,
        status,
        gmv,
        discount,
        delivery_fee,
        COALESCE(promo_code, 'NONE') AS promo_code,
        promised_minutes,
        delivered_minutes,
        is_test,
        ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY source_system) AS rn
    FROM orders_raw
),
dedup_clean AS (
    SELECT *
    FROM normalized
    WHERE rn = 1
      AND is_test = FALSE
),
refunds_by_parent AS (
    SELECT
        REPLACE(order_id, '-R', '') AS parent_order_id,
        SUM(-gmv) AS refunded_gmv
    FROM dedup_clean
    WHERE status = 'REFUNDED'
    GROUP BY REPLACE(order_id, '-R', '')
),
delivered_enriched AS (
    SELECT
        d.*,
        DATE(d.created_at_ist) AS date_ist,
        EXTRACT(HOUR FROM d.created_at_ist) AS hour_ist,
        CASE WHEN EXTRACT(HOUR FROM d.created_at_ist) IN (0, 1, 2, 3) THEN 1 ELSE 0 END AS is_night,
        CASE WHEN d.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' THEN 1 ELSE 0 END AS since_launch,
        COALESCE(r.refunded_gmv, 0.0) AS refunded_gmv,
        d.gmv - COALESCE(r.refunded_gmv, 0.0) AS net_gmv,
        CASE WHEN d.delivered_minutes <= d.promised_minutes THEN 1 ELSE 0 END AS on_time,
        c.rider_cost_per_order,
        7.0 AS packaging_cost,
        0.22 * (d.gmv - d.discount) + d.delivery_fee AS net_revenue,
        e.experiment_group
    FROM dedup_clean d
    LEFT JOIN refunds_by_parent r
        ON d.order_id = r.parent_order_id
    LEFT JOIN cost_rider_by_hour c
        ON EXTRACT(HOUR FROM d.created_at_ist) = c.hour
    LEFT JOIN experiment_assignment e
        ON d.customer_id = e.customer_id
    WHERE d.status = 'DELIVERED'
),
-- Complete grid of 16 night-enabled stores x 56 nights (2026-09-28 to 2026-11-22) = 896 store-nights
store_nights AS (
    SELECT
        s.store_id,
        dt.date_ist,
        2300.0 AS store_night_cost,
        COUNT(d.order_id) AS sn_orders
    FROM stores s
    CROSS JOIN (
        SELECT DISTINCT date_ist
        FROM delivered_enriched
        WHERE since_launch = 1
    ) dt
    LEFT JOIN delivered_enriched d
        ON s.store_id = d.store_id
       AND dt.date_ist = d.date_ist
       AND d.since_launch = 1
       AND d.is_night = 1
    WHERE s.night_enabled = TRUE
    GROUP BY s.store_id, dt.date_ist
),
final_orders AS (
    SELECT
        d.*,
        CASE
            WHEN d.since_launch = 1 AND d.is_night = 1 AND sn.sn_orders > 0
                THEN sn.store_night_cost / sn.sn_orders
            ELSE 0.0
        END AS night_store_cost,
        d.net_revenue
          - d.rider_cost_per_order
          - d.packaging_cost
          - CASE
                WHEN d.since_launch = 1 AND d.is_night = 1 AND sn.sn_orders > 0
                    THEN sn.store_night_cost / sn.sn_orders
                ELSE 0.0
            END AS contribution_margin
    FROM delivered_enriched d
    LEFT JOIN store_nights sn
        ON d.store_id = sn.store_id
       AND d.date_ist = sn.date_ist
)

-- -----------------------------------------------------------------------------
-- Q1. How many delivered orders are there after cleaning (all 16 weeks)?
-- Expected: 316,981
-- -----------------------------------------------------------------------------
SELECT COUNT(*) AS clean_delivered_orders
FROM clean_delivered_orders;

-- -----------------------------------------------------------------------------
-- Q2. Net GMV (GMV minus refunds) by city since launch, ranked.
-- Expected:
--   #1 Bengaluru  : 32,123,771.74
--   #2 Mumbai     : 29,164,027.49
--   #3 Gurugram   : 17,017,372.66
--   #4 Hyderabad  : 16,815,852.52
-- -----------------------------------------------------------------------------
SELECT
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS gmv_rank,
    city,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refunded_gmv), 2) AS refunded_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv
FROM clean_delivered_orders
WHERE since_launch = 1
GROUP BY city
ORDER BY net_gmv DESC;

-- -----------------------------------------------------------------------------
-- Q3. Share of orders since launch that are night orders (%).
-- Expected: 16.89% (29,343 / 173,726)
-- -----------------------------------------------------------------------------
SELECT
    SUM(is_night) AS night_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_share_pct
FROM clean_delivered_orders
WHERE since_launch = 1;

-- -----------------------------------------------------------------------------
-- Q4. Average order value (GMV) of night and day orders since launch.
-- Expected: Night = 475.08 | Day = 575.30
-- -----------------------------------------------------------------------------
SELECT
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS day_part,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv
FROM clean_delivered_orders
WHERE since_launch = 1
GROUP BY is_night;

-- -----------------------------------------------------------------------------
-- Q5. On-time % (delivered <= promised minutes) for night and day since launch.
-- Expected: Night = 80.31% | Day = 66.58%
-- -----------------------------------------------------------------------------
SELECT
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS day_part,
    SUM(on_time) AS on_time_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * AVG(on_time), 2) AS on_time_pct
FROM clean_delivered_orders
WHERE since_launch = 1
GROUP BY is_night;

-- -----------------------------------------------------------------------------
-- Q6. Contribution margin per order for night and day since launch
--     (incl. all 896 night store-nights = INR 2,060,800).
-- Expected: Night = -21.52 | Day = +97.17
-- -----------------------------------------------------------------------------
SELECT
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS day_part,
    COUNT(*) AS orders,
    ROUND(AVG(net_revenue), 2) AS net_revenue_per_order,
    ROUND(AVG(rider_cost_per_order), 2) AS rider_cost_per_order,
    ROUND(AVG(packaging_cost), 2) AS packaging_cost_per_order,
    ROUND(AVG(night_store_cost), 2) AS night_store_cost_per_order,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS cm_total
FROM clean_delivered_orders
WHERE since_launch = 1
GROUP BY is_night;

-- -----------------------------------------------------------------------------
-- Q7. Which city has the most negative contribution margin per night order?
-- Expected: Hyderabad (-52.14 / order)
-- -----------------------------------------------------------------------------
SELECT
    city,
    COUNT(*) AS night_orders,
    ROUND(COUNT(*) / (4.0 * 56.0), 1) AS orders_per_store_night,
    ROUND(AVG(contribution_margin), 2) AS cm_per_night_order,
    ROUND(SUM(contribution_margin), 2) AS total_night_cm
FROM clean_delivered_orders
WHERE since_launch = 1
  AND is_night = 1
GROUP BY city
ORDER BY cm_per_night_order ASC;

-- -----------------------------------------------------------------------------
-- Q8. Night repeat rate: % of night customers with 2+ night orders since launch.
-- Expected: 85.72% (7,687 / 8,968)
-- -----------------------------------------------------------------------------
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM clean_delivered_orders
    WHERE since_launch = 1
      AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct
FROM cust_night;

-- -----------------------------------------------------------------------------
-- Q9. Refund rate (refunded GMV as % of GMV) for night and day since launch.
-- Expected: Night = 2.72% | Day = 1.81%
-- -----------------------------------------------------------------------------
SELECT
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS day_part,
    ROUND(SUM(refunded_gmv), 2) AS refunded_gmv,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) AS refund_rate_gmv_pct
FROM clean_delivered_orders
WHERE since_launch = 1
GROUP BY is_night;

-- -----------------------------------------------------------------------------
-- Q10. How many duplicate order rows did you remove?
-- Expected: 3,702 (1,133 exact full-row + 2,569 cross-system pairs)
-- -----------------------------------------------------------------------------
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM orders_raw;

-- -----------------------------------------------------------------------------
-- Q11. How many raw rows have timestamps stamped in UTC?
-- Expected: 102,224 (100% match source_system = 'legacy_pos' & trailing 'Z')
-- -----------------------------------------------------------------------------
SELECT COUNT(*) AS raw_utc_rows
FROM orders_raw
WHERE source_system = 'legacy_pos'
  AND created_at LIKE '%Z';

-- -----------------------------------------------------------------------------
-- Q12. Experiment: night orders per assigned user (free delivery vs control)
--      since launch, and % lift.
-- Expected: free_delivery = 0.746706 | control = 0.650129 | lift = +14.85%
-- -----------------------------------------------------------------------------
WITH assigned_users AS (
    SELECT experiment_group, COUNT(*) AS n_users
    FROM experiment_assignment
    GROUP BY experiment_group
),
night_orders_grp AS (
    SELECT experiment_group, COUNT(*) AS n_orders
    FROM clean_delivered_orders
    WHERE since_launch = 1
      AND is_night = 1
    GROUP BY experiment_group
),
rates AS (
    SELECT
        u.experiment_group,
        u.n_users,
        o.n_orders,
        1.0 * o.n_orders / u.n_users AS orders_per_user
    FROM assigned_users u
    JOIN night_orders_grp o
      ON u.experiment_group = o.experiment_group
)
SELECT
    experiment_group,
    n_users,
    n_orders,
    ROUND(orders_per_user, 6) AS night_orders_per_assigned_user,
    ROUND(
        100.0 * (
            MAX(CASE WHEN experiment_group = 'free_delivery' THEN orders_per_user END) /
            MAX(CASE WHEN experiment_group = 'control' THEN orders_per_user END) - 1
        ),
        2
    ) AS overall_lift_pct
FROM rates
GROUP BY experiment_group, n_users, n_orders, orders_per_user
ORDER BY experiment_group;
