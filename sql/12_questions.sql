-- Q1_delivered_orders_all_16w
SELECT COUNT(*) AS delivered_orders
FROM fct_delivered_orders;

-- Q2_net_gmv_by_city_since_launch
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

-- Q3_night_order_share_since_launch
SELECT
    SUM(CASE WHEN time_band = 'night' THEN 1 ELSE 0 END) AS night_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * SUM(CASE WHEN time_band = 'night' THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_share_pct
FROM fct_delivered_orders
WHERE since_launch = 1;

-- Q4_aov_night_vs_day_since_launch
SELECT
    time_band,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_order_value_gmv,
    ROUND(AVG(gmv - discount), 2) AS avg_gmv_after_discount
FROM fct_delivered_orders
WHERE since_launch = 1
GROUP BY time_band
ORDER BY time_band DESC;

-- Q5_ontime_pct_night_vs_day_since_launch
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

-- Q6_contribution_margin_per_order_since_launch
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

-- Q7_city_most_negative_night_cm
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

-- Q8_night_repeat_rate_since_launch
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

-- Q9_refund_rate_night_vs_day_since_launch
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

-- Q10_duplicate_order_rows_removed
SELECT
    (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM stg_orders_dedup) AS total_dup_rows_removed,
    (SELECT COUNT(*) FROM raw_orders WHERE is_test = 0) - (SELECT COUNT(*) FROM clean_orders_all) AS non_test_dup_rows_removed,
    (SELECT COUNT(*) FROM raw_orders WHERE is_test = 1) - (SELECT COUNT(*) FROM stg_orders_dedup WHERE is_test = 1) AS test_dup_rows_removed;

-- Q11_raw_rows_in_utc
SELECT
    COUNT(*) AS raw_rows_utc,
    SUM(CASE WHEN is_test = 0 THEN 1 ELSE 0 END) AS raw_non_test_utc,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS raw_legacy_pos
FROM raw_orders
WHERE created_at LIKE '%Z';

-- Q12_experiment_night_orders_per_user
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
