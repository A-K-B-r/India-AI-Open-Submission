-- =====================================================================
-- Zippto Night Owl: Data Cleaning & Analytics Pipeline (SQLite / ANSI SQL)
-- =====================================================================

-- 1. Standardize city spellings, convert legacy_pos UTC timestamps to IST (+05:30)
DROP TABLE IF EXISTS stg_orders_normalized;
CREATE TABLE stg_orders_normalized AS
SELECT
    order_id,
    CASE WHEN status = 'REFUNDED' THEN REPLACE(order_id, '-R', '') ELSE order_id END AS base_order_id,
    customer_id,
    store_id,
    rider_id,
    city AS city_raw,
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
        ELSE TRIM(city)
    END AS city,
    created_at AS created_at_raw,
    source_system,
    CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END AS is_utc_raw,
    CASE
        WHEN source_system = 'legacy_pos'
            THEN datetime(REPLACE(REPLACE(created_at, 'T', ' '), 'Z', ''), '+5 hours', '+30 minutes')
        ELSE datetime(created_at)
    END AS created_at_ist,
    status,
    gmv,
    discount,
    delivery_fee,
    promo_code,
    promised_minutes,
    delivered_minutes,
    is_test
FROM raw_orders;

-- 2. Deduplicate on order_id AFTER normalizing city and timestamp
--    (Prefers 'app' row when both app and legacy_pos exist; ties broken deterministically)
DROP TABLE IF EXISTS stg_orders_dedup;
CREATE TABLE stg_orders_dedup AS
WITH ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END,
                        created_at_ist,
                        city
           ) AS rn
    FROM stg_orders_normalized
)
SELECT * FROM ranked WHERE rn = 1;

-- 3. Remove QA test orders (is_test = 1, customer_id = 'C_TEST_QA', gmv = 1.00)
DROP TABLE IF EXISTS clean_orders_all;
CREATE TABLE clean_orders_all AS
SELECT * FROM stg_orders_dedup
WHERE is_test = 0;

-- 4. Build clean refunds lookup linked to parent delivered order_id
DROP TABLE IF EXISTS clean_refunds;
CREATE TABLE clean_refunds AS
SELECT
    base_order_id AS order_id,
    order_id AS refund_order_id,
    created_at_ist AS refunded_at_ist,
    gmv AS refund_gmv_neg,
    ABS(gmv) AS refund_gmv
FROM clean_orders_all
WHERE status = 'REFUNDED';

-- 5. Complete calendar of night-enabled store-nights since launch
--    (16 night-enabled stores x 56 nights from 2026-09-28 to 2026-11-22 = 896 store-nights)
DROP TABLE IF EXISTS dim_store_nights;
CREATE TABLE dim_store_nights AS
WITH RECURSIVE dates(dt) AS (
    SELECT date('2026-09-28')
    UNION ALL
    SELECT date(dt, '+1 day') FROM dates WHERE dt < date('2026-11-22')
)
SELECT
    s.store_id,
    s.city,
    d.dt AS night_date
FROM stores s
CROSS JOIN dates d
WHERE s.night_enabled = 1;

-- 6. Night orders count per store-night (for fixed night store cost allocation)
DROP TABLE IF EXISTS agg_store_night_orders;
CREATE TABLE agg_store_night_orders AS
SELECT
    dsn.store_id,
    dsn.city,
    dsn.night_date,
    COALESCE(COUNT(o.order_id), 0) AS night_order_count,
    2300.0 AS store_night_cost
FROM dim_store_nights dsn
LEFT JOIN clean_orders_all o
    ON o.store_id = dsn.store_id
   AND o.status = 'DELIVERED'
   AND date(o.created_at_ist) = dsn.night_date
   AND CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3
GROUP BY dsn.store_id, dsn.city, dsn.night_date;

-- 7. Analytical fact table: clean delivered orders enriched with dimensions, refunds, and unit economics
DROP TABLE IF EXISTS fct_delivered_orders;
CREATE TABLE fct_delivered_orders AS
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    o.rider_id,
    o.city,
    s.night_enabled,
    e.experiment_group,
    c.signup_date,
    o.created_at_ist,
    date(o.created_at_ist) AS order_date,
    CAST(strftime('%H', o.created_at_ist) AS INTEGER) AS hour_ist,
    CASE
        WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 'night'
        ELSE 'day'
    END AS time_band,
    CASE
        WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN '00-03 (Night)'
        WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 6 AND 11 THEN '06-11 (Morning)'
        WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 12 AND 16 THEN '12-16 (Afternoon)'
        WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 17 AND 21 THEN '17-21 (Evening Peak)'
        ELSE '22-23 (Late Night)'
    END AS hour_band,
    CASE WHEN o.created_at_ist >= '2026-09-28 00:00:00' THEN 1 ELSE 0 END AS since_launch,
    CAST((julianday(date(o.created_at_ist)) - julianday('2026-08-03')) / 7 AS INTEGER) + 1 AS week_num,
    CAST(strftime('%w', o.created_at_ist) AS INTEGER) AS dow_sun0,
    o.source_system,
    o.is_utc_raw,
    o.gmv,
    o.discount,
    o.delivery_fee,
    o.promo_code,
    o.promised_minutes,
    o.delivered_minutes,
    CASE WHEN o.delivered_minutes <= o.promised_minutes THEN 1 ELSE 0 END AS is_on_time,
    COALESCE(r.refund_gmv, 0.0) AS refund_gmv,
    CASE WHEN r.refund_gmv IS NOT NULL THEN 1 ELSE 0 END AS is_refunded,
    o.gmv - COALESCE(r.refund_gmv, 0.0) AS net_gmv,
    -- Unit economics per cost_sheet.json: Net revenue = 22% * (GMV - discount) + delivery_fee
    0.22 * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
    cr.rider_cost_per_order AS rider_cost,
    7.0 AS packaging_cost,
    CASE
        WHEN CAST(strftime('%H', o.created_at_ist) AS INTEGER) BETWEEN 0 AND 3
         AND o.created_at_ist >= '2026-09-28 00:00:00'
            THEN 2300.0 / NULLIF(sn.night_order_count, 0)
        ELSE 0.0
    END AS allocated_night_store_cost
FROM clean_orders_all o
JOIN stores s ON s.store_id = o.store_id
JOIN customers c ON c.customer_id = o.customer_id
JOIN experiment_assignment e ON e.customer_id = o.customer_id
JOIN cost_rider_by_hour cr ON cr.hour = CAST(strftime('%H', o.created_at_ist) AS INTEGER)
LEFT JOIN clean_refunds r ON r.order_id = o.order_id
LEFT JOIN agg_store_night_orders sn
    ON sn.store_id = o.store_id
   AND sn.night_date = date(o.created_at_ist)
WHERE o.status = 'DELIVERED';
