
-- ZIPPTO NIGHT OWL
-- Data Quality Validation

-- 1. Cleaned delivered order count
SELECT COUNT(*) AS cleaned_orders
FROM orders_clean;

-- 2. Duplicate order IDs
-- Expected: zero rows
SELECT order_id, COUNT(*) AS occurrences
FROM orders_clean
GROUP BY order_id
HAVING COUNT(*) > 1;

-- 3. Standardised city names
SELECT city, COUNT(*) AS orders
FROM orders_clean
GROUP BY city
ORDER BY orders DESC;

-- 4. Invalid transaction status
SELECT COUNT(*) AS invalid_status
FROM orders_clean
WHERE status <> 'DELIVERED';

-- 5. Remaining test orders
SELECT COUNT(*) AS test_orders
FROM orders_clean
WHERE is_test = TRUE;

-- 6. Missing critical values
SELECT
    COUNT(*) FILTER (
        WHERE order_id IS NULL
    ) AS missing_order_id,

    COUNT(*) FILTER (
        WHERE customer_id IS NULL
    ) AS missing_customer_id,

    COUNT(*) FILTER (
        WHERE created_at_ist IS NULL
    ) AS missing_timestamp,

    COUNT(*) FILTER (
        WHERE delivered_minutes IS NULL
    ) AS missing_delivery_time

FROM orders_clean;

-- 7. Refund reconciliation
SELECT
    COUNT(*) AS delivered_orders,
    SUM(gmv) AS gross_gmv,
    SUM(refund_amount) AS total_refunds,
    SUM(net_gmv) AS net_gmv,
    ROUND(
        SUM(gmv) - SUM(refund_amount)
        - SUM(net_gmv), 2
    ) AS reconciliation_difference
FROM orders_clean;

-- 8. Refund table reconciliation
SELECT
    ROUND(
        (SELECT SUM(refund_amount) FROM refunds_clean)
        -
        (SELECT SUM(refund_amount) FROM orders_clean),
        2
    ) AS refund_difference;

-- 9. Timestamp classification
SELECT COUNT(*) AS invalid_night_classification
FROM orders_clean
WHERE is_night IS DISTINCT FROM (
    EXTRACT(HOUR FROM created_at_ist) < 4
);

-- 10. Launch date classification
SELECT COUNT(*) AS invalid_launch_classification
FROM orders_clean
WHERE since_launch IS DISTINCT FROM (
    created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
);

-- 11. Referential integrity
SELECT
    COUNT(*) FILTER (
        WHERE c.customer_id IS NULL
    ) AS unmatched_customers,

    COUNT(*) FILTER (
        WHERE s.store_id IS NULL
    ) AS unmatched_stores,

    COUNT(*) FILTER (
        WHERE r.rider_id IS NULL
    ) AS unmatched_riders,

    COUNT(*) FILTER (
        WHERE e.customer_id IS NULL
    ) AS unmatched_assignments

FROM orders_clean o

LEFT JOIN customers c
    ON o.customer_id = c.customer_id

LEFT JOIN stores s
    ON o.store_id = s.store_id

LEFT JOIN riders r
    ON o.rider_id = r.rider_id

LEFT JOIN experiment_assignment e
    ON o.customer_id = e.customer_id;

-- 12. Experiment assignment counts
SELECT
    experiment_group,
    COUNT(*) AS assigned_users
FROM experiment_assignment
GROUP BY experiment_group;

-- 13. Post-launch order distribution
SELECT
    hour_band,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gmv,
    ROUND(AVG(gmv), 2) AS aov
FROM orders_since_launch
GROUP BY hour_band;

-- 14. Cleaning audit
SELECT *
FROM data_quality_audit;
