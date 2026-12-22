
-- ZIPPTO NIGHT OWL
-- Unit Economics Model

-- 1. Complete store-night calendar
CREATE OR REPLACE TABLE store_night_costs AS
WITH calendar AS (
    SELECT CAST(d AS DATE) AS night_date
    FROM generate_series(
        DATE '2026-09-28',
        DATE '2026-11-22',
        INTERVAL 1 DAY
    ) AS t(d)
),

night_counts AS (
    SELECT
        store_id,
        CAST(order_date AS DATE) AS night_date,
        COUNT(*) AS night_orders
    FROM night_orders
    GROUP BY 1, 2
)

SELECT
    s.store_id,
    s.city,
    c.night_date,
    COALESCE(n.night_orders, 0) AS night_orders,
    2300.0 AS total_store_cost,

    CASE
        WHEN n.night_orders > 0
        THEN 2300.0 / n.night_orders
        ELSE 0
    END AS store_cost_per_order,

    CASE
        WHEN COALESCE(n.night_orders, 0) = 0
        THEN 2300.0
        ELSE 0
    END AS unallocated_store_cost

FROM stores s
CROSS JOIN calendar c

LEFT JOIN night_counts n
    ON s.store_id = n.store_id
    AND c.night_date = n.night_date

WHERE s.night_enabled = TRUE;


-- 2. Order-level unit economics
CREATE OR REPLACE TABLE order_economics AS
WITH base AS (
    SELECT
        o.*,

        0.22 * (o.gmv - o.discount)
            AS goods_margin,

        0.22 * (o.gmv - o.discount)
            + o.delivery_fee
            AS net_revenue,

        r.rider_cost_per_order AS rider_cost,

        7.0 AS packaging_cost,

        CASE
            WHEN o.is_night
            THEN COALESCE(s.store_cost_per_order, 0)
            ELSE 0
        END AS night_store_cost

    FROM orders_since_launch o

    LEFT JOIN rider_cost r
        ON o.hour = r.hour

    LEFT JOIN store_night_costs s
        ON o.store_id = s.store_id
        AND CAST(o.order_date AS DATE) = s.night_date
        AND o.is_night = TRUE
)

SELECT
    *,

    net_revenue
        - rider_cost
        - packaging_cost
        AS margin_before_store_cost,

    net_revenue
        - rider_cost
        - packaging_cost
        - night_store_cost
        AS contribution_margin,

    net_revenue
        - rider_cost
        - packaging_cost
        - night_store_cost
        - 0.22 * refund_amount
        AS refund_adjusted_margin

FROM base;


-- 3. Financial ledger
-- Retains zero-order store-night costs separately.
CREATE OR REPLACE VIEW economics_ledger AS

SELECT
    city,
    CAST(order_date AS DATE) AS order_date,
    CAST(week_start AS DATE) AS week_start,
    launch_week,
    store_id,
    hour_band,
    experiment_group,
    1 AS orders,
    gmv,
    net_gmv,
    discount,
    refund_amount,
    goods_margin,
    delivery_fee,
    net_revenue,
    rider_cost,
    packaging_cost,
    night_store_cost,
    contribution_margin,
    refund_adjusted_margin

FROM order_economics

UNION ALL

SELECT
    city,
    night_date,
    CAST(DATE_TRUNC('week', night_date) AS DATE),
    CAST(FLOOR(
        DATE_DIFF(
            'day',
            DATE '2026-09-28',
            night_date
        ) / 7.0
    ) AS INTEGER) + 1,
    store_id,
    'Night',
    'Unallocated',
    0,
    0.0, -- GMV
    0.0, -- Net GMV
    0.0, -- Discount
    0.0, -- Refund
    0.0, -- Goods margin
    0.0, -- Delivery fee
    0.0, -- Net revenue
    0.0, -- Rider cost
    0.0, -- Packaging
    unallocated_store_cost,
    -unallocated_store_cost,
    -unallocated_store_cost

FROM store_night_costs
WHERE unallocated_store_cost > 0;


-- 4. Unit economics by city and hour band
CREATE OR REPLACE VIEW margin_by_city_band AS
SELECT
    city,
    hour_band,
    SUM(orders) AS orders,

    ROUND(SUM(gmv), 2) AS gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    ROUND(SUM(discount), 2) AS discounts,
    ROUND(SUM(goods_margin), 2) AS goods_margin,
    ROUND(SUM(delivery_fee), 2) AS delivery_fees,
    ROUND(SUM(net_revenue), 2) AS net_revenue,

    ROUND(SUM(rider_cost), 2) AS rider_cost,
    ROUND(SUM(packaging_cost), 2) AS packaging_cost,
    ROUND(SUM(night_store_cost), 2) AS night_store_cost,

    ROUND(SUM(contribution_margin), 2)
        AS total_contribution_margin,

    ROUND(
        SUM(contribution_margin)
        / NULLIF(SUM(orders), 0), 2
    ) AS margin_per_order,

    ROUND(
        SUM(refund_adjusted_margin)
        / NULLIF(SUM(orders), 0), 2
    ) AS refund_adjusted_margin_per_order

FROM economics_ledger
GROUP BY city, hour_band;


-- 5. Overall night vs day profitability
CREATE OR REPLACE VIEW margin_by_band AS
SELECT
    hour_band,
    SUM(orders) AS orders,

    ROUND(
        SUM(gmv) / NULLIF(SUM(orders), 0), 2
    ) AS aov,

    ROUND(SUM(net_revenue), 2) AS net_revenue,
    ROUND(SUM(rider_cost), 2) AS rider_cost,
    ROUND(SUM(packaging_cost), 2) AS packaging_cost,
    ROUND(SUM(night_store_cost), 2) AS night_store_cost,

    ROUND(SUM(contribution_margin), 2)
        AS total_contribution_margin,

    ROUND(
        SUM(contribution_margin)
        / NULLIF(SUM(orders), 0), 2
    ) AS margin_per_order,

    ROUND(
        SUM(refund_adjusted_margin)
        / NULLIF(SUM(orders), 0), 2
    ) AS refund_adjusted_margin_per_order

FROM economics_ledger
GROUP BY hour_band;


-- 6. Hourly profitability
-- Includes allocated costs for occupied store-nights.
-- Empty store-night costs have no specific order hour.
CREATE OR REPLACE VIEW margin_by_hour AS
SELECT
    hour,
    hour_band,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gmv,
    ROUND(AVG(gmv), 2) AS aov,
    ROUND(AVG(net_revenue), 2) AS revenue_per_order,
    ROUND(AVG(rider_cost), 2) AS rider_cost_per_order,
    ROUND(AVG(packaging_cost), 2) AS packaging_per_order,
    ROUND(AVG(night_store_cost), 2) AS store_cost_per_order,
    ROUND(AVG(contribution_margin), 2) AS margin_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_margin

FROM order_economics
GROUP BY hour, hour_band;


-- 7. Weekly profitability
CREATE OR REPLACE VIEW margin_by_week AS
SELECT
    launch_week,
    hour_band,
    SUM(orders) AS orders,
    ROUND(SUM(gmv), 2) AS gmv,
    ROUND(SUM(contribution_margin), 2) AS total_margin,

    ROUND(
        SUM(contribution_margin)
        / NULLIF(SUM(orders), 0), 2
    ) AS margin_per_order

FROM economics_ledger
GROUP BY launch_week, hour_band;
