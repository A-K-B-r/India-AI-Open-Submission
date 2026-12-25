import json
import sqlite3
from pathlib import Path
import pandas as pd
import numpy as np

RAW = Path("zippto-night-owl/data/raw")
OUT = Path("zippto-night-owl/data")
OUT.mkdir(parents=True, exist_ok=True)
DB_PATH = OUT / "zippto.db"

if DB_PATH.exists():
    DB_PATH.unlink()

conn = sqlite3.connect(DB_PATH)

# Load raw CSVs cleanly as strings where needed to preserve exact raw representations
orders_raw = pd.read_csv(
    RAW / "orders.csv",
    dtype={
        "order_id": str,
        "customer_id": str,
        "store_id": str,
        "rider_id": str,
        "city": str,
        "created_at": str,
        "source_system": str,
        "status": str,
        "promo_code": str,
    },
)
orders_raw["is_test"] = orders_raw["is_test"].astype(int)

customers = pd.read_csv(RAW / "customers.csv")
stores = pd.read_csv(RAW / "stores.csv")
stores["night_enabled"] = stores["night_enabled"].astype(int)
riders = pd.read_csv(RAW / "riders.csv")
exp = pd.read_csv(RAW / "experiment_assignment.csv")
cost_rider = pd.read_csv(RAW / "cost_rider_by_hour.csv")
with open(RAW / "cost_sheet.json") as f:
    cost_sheet = json.load(f)

orders_raw.to_sql("raw_orders", conn, index=False, if_exists="replace")
customers.to_sql("customers", conn, index=False, if_exists="replace")
stores.to_sql("stores", conn, index=False, if_exists="replace")
riders.to_sql("riders", conn, index=False, if_exists="replace")
exp.to_sql("experiment_assignment", conn, index=False, if_exists="replace")
cost_rider.to_sql("cost_rider_by_hour", conn, index=False, if_exists="replace")

# Save clean pipeline SQL
clean_sql = """-- =====================================================================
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
"""

sql_dir = Path("zippto-night-owl/sql")
sql_dir.mkdir(parents=True, exist_ok=True)
(sql_dir / "clean_pipeline.sql").write_text(clean_sql, encoding="utf-8")

conn.executescript(clean_sql)

# Verify zero-order store-nights!
zero_sn = pd.read_sql("SELECT * FROM agg_store_night_orders WHERE night_order_count = 0", conn)
print("Total night-enabled store-nights since launch:", pd.read_sql("SELECT COUNT(*) AS n FROM agg_store_night_orders", conn).iloc[0,0])
print("Store-nights with 0 orders:", len(zero_sn))
if len(zero_sn):
    print(zero_sn.head(10).to_string())
print("Min/median/max orders per store-night:", pd.read_sql("SELECT MIN(night_order_count) AS min_o, MAX(night_order_count) AS max_o, AVG(night_order_count) AS avg_o FROM agg_store_night_orders", conn).to_string(index=False))

# Check sum of allocated night store cost vs total fixed store cost
cost_check = pd.read_sql("""
SELECT
    (SELECT COUNT(*) * 2300.0 FROM dim_store_nights) AS total_fixed_store_cost,
    (SELECT SUM(allocated_night_store_cost) FROM fct_delivered_orders) AS sum_allocated_store_cost,
    (SELECT COUNT(*) FROM dim_store_nights WHERE (store_id, night_date) IN (SELECT store_id, night_date FROM agg_store_night_orders WHERE night_order_count = 0)) * 2300.0 AS zero_order_store_night_cost
""", conn)
print("\nStore-night cost reconciliation:")
print(cost_check.to_string(index=False))

# Check delivered rows count & duplicate counts
print("\nAudit table verification:")
audit = pd.read_sql("""
SELECT 'raw_orders' AS stage, COUNT(*) AS rows, COUNT(DISTINCT order_id) AS distinct_order_ids FROM raw_orders
UNION ALL
SELECT 'stg_orders_dedup', COUNT(*), COUNT(DISTINCT order_id) FROM stg_orders_dedup
UNION ALL
SELECT 'clean_orders_all (no test)', COUNT(*), COUNT(DISTINCT order_id) FROM clean_orders_all
UNION ALL
SELECT 'fct_delivered_orders', COUNT(*), COUNT(DISTINCT order_id) FROM fct_delivered_orders
""", conn)
print(audit.to_string(index=False))

# Check Q1-Q12 directly via SQL!
q_sqls = {
    "Q1_delivered_orders_all_16w": """
SELECT COUNT(*) AS delivered_orders
FROM fct_delivered_orders;
""",
    "Q2_net_gmv_by_city_since_launch": """
SELECT
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM fct_delivered_orders
WHERE since_launch = 1
GROUP BY city
ORDER BY net_gmv DESC;
""",
    "Q3_night_order_share_since_launch": """
SELECT
    SUM(CASE WHEN time_band = 'night' THEN 1 ELSE 0 END) AS night_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * SUM(CASE WHEN time_band = 'night' THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_share_pct
FROM fct_delivered_orders
WHERE since_launch = 1;
""",
    "Q4_aov_night_vs_day_since_launch": """
SELECT
    time_band,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_order_value_gmv,
    ROUND(AVG(gmv - discount), 2) AS avg_gmv_after_discount
FROM fct_delivered_orders
WHERE since_launch = 1
GROUP BY time_band
ORDER BY time_band DESC;
""",
    "Q5_ontime_pct_night_vs_day_since_launch": """
SELECT
    time_band,
    SUM(is_on_time) AS on_time_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * SUM(is_on_time) / COUNT(*), 4) AS on_time_pct,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min
FROM fct_delivered_orders
WHERE since_launch = 1
GROUP BY time_band
ORDER BY time_band DESC;
""",
    "Q6_contribution_margin_per_order_since_launch": """
WITH store_costs AS (
    SELECT SUM(store_night_cost) AS total_night_store_cost
    FROM agg_store_night_orders
)
SELECT
    f.time_band,
    COUNT(*) AS orders,
    ROUND(AVG(f.net_revenue), 4) AS avg_net_revenue,
    ROUND(AVG(f.rider_cost), 4) AS avg_rider_cost,
    ROUND(AVG(f.packaging_cost), 4) AS avg_packaging_cost,
    ROUND(CASE WHEN f.time_band = 'night' THEN (SELECT total_night_store_cost FROM store_costs) / COUNT(*) ELSE 0.0 END, 4) AS avg_night_store_cost,
    ROUND(AVG(f.net_revenue - f.rider_cost - f.packaging_cost)
          - CASE WHEN f.time_band = 'night' THEN (SELECT total_night_store_cost FROM store_costs) / COUNT(*) ELSE 0.0 END, 4) AS cm_per_order_no_refund_adj,
    ROUND(AVG(f.net_revenue - 0.22 * f.refund_gmv - f.rider_cost - f.packaging_cost)
          - CASE WHEN f.time_band = 'night' THEN (SELECT total_night_store_cost FROM store_costs) / COUNT(*) ELSE 0.0 END, 4) AS cm_per_order_with_22pct_refund_adj,
    ROUND(AVG(f.net_revenue - f.refund_gmv - f.rider_cost - f.packaging_cost)
          - CASE WHEN f.time_band = 'night' THEN (SELECT total_night_store_cost FROM store_costs) / COUNT(*) ELSE 0.0 END, 4) AS cm_per_order_full_refund_hit
FROM fct_delivered_orders f
WHERE f.since_launch = 1
GROUP BY f.time_band
ORDER BY f.time_band DESC;
""",
    "Q7_city_most_negative_night_cm": """
WITH city_store_costs AS (
    SELECT city, SUM(store_night_cost) AS total_night_store_cost
    FROM agg_store_night_orders
    GROUP BY city
)
SELECT
    f.city,
    COUNT(*) AS night_orders,
    ROUND(AVG(f.gmv), 2) AS avg_gmv,
    ROUND(AVG(f.net_revenue), 2) AS avg_net_revenue,
    ROUND(AVG(f.rider_cost), 2) AS avg_rider_cost,
    ROUND(AVG(f.packaging_cost), 2) AS avg_packaging_cost,
    ROUND(csc.total_night_store_cost / COUNT(*), 2) AS avg_night_store_cost,
    ROUND(AVG(f.net_revenue - f.rider_cost - f.packaging_cost) - csc.total_night_store_cost / COUNT(*), 2) AS cm_per_order_no_refund_adj,
    ROUND(AVG(f.net_revenue - 0.22 * f.refund_gmv - f.rider_cost - f.packaging_cost) - csc.total_night_store_cost / COUNT(*), 2) AS cm_per_order_22pct_refund_adj,
    ROUND(AVG(f.net_revenue - f.refund_gmv - f.rider_cost - f.packaging_cost) - csc.total_night_store_cost / COUNT(*), 2) AS cm_per_order_full_refund_hit
FROM fct_delivered_orders f
JOIN city_store_costs csc ON csc.city = f.city
WHERE f.since_launch = 1 AND f.time_band = 'night'
GROUP BY f.city, csc.total_night_store_cost
ORDER BY cm_per_order_no_refund_adj ASC;
""",
    "Q8_night_repeat_rate_since_launch": """
WITH user_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM fct_delivered_orders
    WHERE since_launch = 1 AND time_band = 'night'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM user_night;
""",
    "Q9_refund_rate_night_vs_day_since_launch": """
SELECT
    time_band,
    SUM(is_refunded) AS refunded_orders,
    COUNT(*) AS total_orders,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 4) AS refund_rate_gmv_pct,
    ROUND(100.0 * SUM(is_refunded) / COUNT(*), 4) AS refund_rate_orders_pct
FROM fct_delivered_orders
WHERE since_launch = 1
GROUP BY time_band
ORDER BY time_band DESC;
""",
    "Q10_duplicate_order_rows_removed": """
SELECT
    (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM stg_orders_dedup) AS total_dup_rows_removed,
    (SELECT COUNT(*) FROM raw_orders WHERE is_test = 0) - (SELECT COUNT(*) FROM clean_orders_all) AS non_test_dup_rows_removed,
    (SELECT COUNT(*) FROM raw_orders WHERE is_test = 1) - (SELECT COUNT(*) FROM stg_orders_dedup WHERE is_test = 1) AS test_dup_rows_removed;
""",
    "Q11_raw_rows_in_utc": """
SELECT
    COUNT(*) AS raw_rows_utc,
    SUM(CASE WHEN is_test = 0 THEN 1 ELSE 0 END) AS raw_non_test_utc,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS raw_legacy_pos
FROM raw_orders
WHERE created_at LIKE '%Z';
""",
    "Q12_experiment_night_orders_per_user": """
WITH user_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM fct_delivered_orders
    WHERE since_launch = 1 AND time_band = 'night'
    GROUP BY customer_id
),
grp AS (
    SELECT
        e.experiment_group,
        COUNT(*) AS assigned_users,
        COALESCE(SUM(u.night_orders), 0) AS total_night_orders,
        1.0 * COALESCE(SUM(u.night_orders), 0) / COUNT(*) AS night_orders_per_user
    FROM experiment_assignment e
    LEFT JOIN user_night u ON u.customer_id = e.customer_id
    GROUP BY e.experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    ROUND(night_orders_per_user, 6) AS night_orders_per_user,
    ROUND(100.0 * (night_orders_per_user / (SELECT night_orders_per_user FROM grp WHERE experiment_group = 'control') - 1.0), 4) AS lift_vs_control_pct
FROM grp
ORDER BY experiment_group DESC;
"""
}

all_sql_text = []
for name, sql in q_sqls.items():
    print(f"\n=== {name} ===")
    df = pd.read_sql(sql, conn)
    print(df.to_string(index=False))
    all_sql_text.append(f"-- {name}\n{sql.strip()}\n")

(sql_dir / "12_questions.sql").write_text("\n".join(all_sql_text), encoding="utf-8")
conn.close()
print("\nDatabase and SQL files written cleanly.")
