
-- ZIPPTO NIGHT OWL
-- 12 Business Questions

-- Q1: Delivered orders after cleaning (all 16 weeks)
SELECT COUNT(*) AS delivered_orders
FROM orders_clean;


-- Q2: Net GMV by city since launch, ranked
SELECT
    RANK() OVER (
        ORDER BY SUM(net_gmv) DESC
    ) AS city_rank,
    city,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS refunds,
    ROUND(SUM(net_gmv), 2) AS net_gmv
FROM orders_since_launch
GROUP BY city
ORDER BY city_rank;


-- Q3: Night order share since launch
SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (
        WHERE is_night
    ) AS night_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_night)
        / NULLIF(COUNT(*), 0), 2
    ) AS night_share_pct
FROM orders_since_launch;


-- Q4: Night vs day average order value
SELECT
    hour_band,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov
FROM orders_since_launch
GROUP BY hour_band
ORDER BY hour_band;


-- Q5: Night vs day on-time delivery percentage
SELECT
    hour_band,
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (
        WHERE on_time
    ) AS on_time_orders,
    ROUND(
        100.0 * AVG(CAST(on_time AS INTEGER)), 2
    ) AS on_time_pct
FROM orders_since_launch
GROUP BY hour_band
ORDER BY hour_band;


-- Q6: Contribution margin per order
-- Includes zero-order store-night costs
SELECT
    hour_band,
    orders,
    net_revenue,
    rider_cost,
    packaging_cost,
    night_store_cost,
    total_contribution_margin,
    margin_per_order
FROM margin_by_band
ORDER BY hour_band;


-- Q7: City with most negative night margin
SELECT
    city,
    orders,
    total_contribution_margin,
    margin_per_order
FROM margin_by_city_band
WHERE hour_band = 'Night'
ORDER BY margin_per_order ASC
LIMIT 1;


-- Q8: Night customer repeat rate
WITH customer_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM night_orders
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    COUNT(*) FILTER (
        WHERE night_order_count >= 2
    ) AS repeat_customers,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE night_order_count >= 2
        ) / NULLIF(COUNT(*), 0), 2
    ) AS night_repeat_rate_pct
FROM customer_orders;


-- Q9: Refund rate as percentage of GMV
SELECT
    hour_band,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv,
    ROUND(
        100.0 * SUM(refund_amount)
        / NULLIF(SUM(gmv), 0), 2
    ) AS refund_rate_pct
FROM orders_since_launch
GROUP BY hour_band
ORDER BY hour_band;


-- Q10: Duplicate rows removed
SELECT
    rows_affected AS duplicate_rows_removed
FROM data_quality_audit
WHERE issue = 'Duplicate transactions';


-- Q11: Raw UTC timestamp rows
SELECT
    rows_affected AS raw_utc_rows
FROM data_quality_audit
WHERE issue = 'Mixed UTC and IST timestamps';


-- Q12: Night orders per assigned user and lift
-- Includes assigned customers with zero orders
WITH user_orders AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COUNT(n.order_id) AS night_order_count
    FROM experiment_assignment e
    LEFT JOIN night_orders n
        ON e.customer_id = n.customer_id
    GROUP BY
        e.customer_id,
        e.experiment_group
),

group_metrics AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_order_count) AS night_orders,
        AVG(night_order_count) AS orders_per_user
    FROM user_orders
    GROUP BY experiment_group
),

control_metric AS (
    SELECT orders_per_user
    FROM group_metrics
    WHERE LOWER(TRIM(experiment_group)) = 'control'
)

SELECT
    g.experiment_group,
    g.assigned_users,
    g.night_orders,
    ROUND(g.orders_per_user, 6)
        AS night_orders_per_assigned_user,
    ROUND(
        100.0 * (
            g.orders_per_user
            / NULLIF(c.orders_per_user, 0) - 1
        ), 2
    ) AS lift_vs_control_pct
FROM group_metrics g
CROSS JOIN control_metric c
ORDER BY g.experiment_group;
