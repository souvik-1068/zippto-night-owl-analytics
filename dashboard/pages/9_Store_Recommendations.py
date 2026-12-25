
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px

from utils import setup, query, money

setup("Store Recommendations")

st.caption(
    "Store-level profitability, break-even demand "
    "and operational decision support."
)

# 1. Load store-level economics

data = query("""

    WITH store_calendar AS (
        SELECT
            store_id,
            city,
            COUNT(*) AS operating_nights,
            SUM(total_store_cost) AS store_cost,
            COUNT(*) FILTER (
                WHERE night_orders = 0
            ) AS empty_nights
        FROM store_night_costs
        GROUP BY store_id, city
    ),

    financials AS (
        SELECT
            store_id,
            COUNT(*) AS orders,
            SUM(gmv) AS gmv,
            SUM(net_revenue) AS net_revenue,
            SUM(rider_cost) AS rider_cost,
            SUM(packaging_cost) AS packaging_cost,
            SUM(margin_before_store_cost)
                AS variable_margin
        FROM order_economics
        WHERE is_night
        GROUP BY store_id
    )

    SELECT
        s.store_id,
        s.city,
        s.operating_nights,
        s.empty_nights,
        s.store_cost,

        COALESCE(f.orders, 0) AS orders,
        COALESCE(f.gmv, 0) AS gmv,
        COALESCE(f.net_revenue, 0) AS net_revenue,
        COALESCE(f.rider_cost, 0) AS rider_cost,
        COALESCE(f.packaging_cost, 0) AS packaging_cost,
        COALESCE(f.variable_margin, 0)
            AS variable_margin

    FROM store_calendar s

    LEFT JOIN financials f
        ON s.store_id = f.store_id

    ORDER BY s.city, s.store_id

""")

# 2. Calculate financial metrics

data["total_margin"] = (
    data["variable_margin"]
    - data["store_cost"]
)

data["margin_per_order"] = (
    data["total_margin"]
    / data["orders"].replace(0, np.nan)
)

data["variable_margin_per_order"] = (
    data["variable_margin"]
    / data["orders"].replace(0, np.nan)
)

data["orders_per_night"] = (
    data["orders"]
    / data["operating_nights"]
)

data["margin_per_night"] = (
    data["total_margin"]
    / data["operating_nights"]
)

# 3. Break-even demand

positive_variable_margin = (
    data["variable_margin_per_order"] > 0
)

data["break_even_orders"] = np.nan

data.loc[
    positive_variable_margin,
    "break_even_orders"
] = np.ceil(
    data.loc[
        positive_variable_margin, "store_cost"
    ]
    /
    data.loc[
        positive_variable_margin,
        "variable_margin_per_order"
    ]
)

data["break_even_orders_per_night"] = (
    data["break_even_orders"]
    / data["operating_nights"]
)

data["additional_orders_needed"] = (
    data["break_even_orders"]
    - data["orders"]
).clip(lower=0)

data["required_growth_pct"] = (
    data["additional_orders_needed"]
    / data["orders"].replace(0, np.nan)
    * 100
)

# 4. Sidebar settings

st.sidebar.header("Decision Settings")

city = st.sidebar.selectbox(
    "Select city",
    ["All Cities"] + sorted(data["city"].unique())
)

growth_threshold = st.sidebar.slider(
    "Maximum assumed achievable demand growth (%)",
    min_value=0,
    max_value=100,
    value=25,
    step=5
)

avoidable_cost_pct = st.sidebar.slider(
    "Store costs avoidable if night service stops (%)",
    min_value=0,
    max_value=100,
    value=100,
    step=5
)

# 5. Decision framework

def recommend(row):

    if row["total_margin"] >= 0:
        return "Continue"

    if row["orders"] == 0:
        return "Review"

    if row["variable_margin_per_order"] <= 0:
        return "Review"

    if row["required_growth_pct"] <= growth_threshold:
        return "Optimise"

    return "Review"


data["recommendation"] = data.apply(
    recommend,
    axis=1
)

# 6. Illustrative shutdown scenario

data["avoidable_store_cost"] = (
    data["store_cost"]
    * avoidable_cost_pct / 100
)

data["shutdown_margin_effect"] = (
    data["avoidable_store_cost"]
    - data["variable_margin"]
)

selected = (
    data.copy()
    if city == "All Cities"
    else data[data["city"] == city].copy()
)

# 7. KPI overview

st.subheader(f"Store Portfolio — {city}")

a, b, c, d = st.columns(4)

a.metric(
    "Night-Enabled Stores",
    len(selected)
)

b.metric(
    "Profitable Stores",
    int((selected["total_margin"] >= 0).sum())
)

c.metric(
    "Loss-Making Stores",
    int((selected["total_margin"] < 0).sum())
)

d.metric(
    "Total Contribution Margin",
    money(selected["total_margin"].sum())
)

# 8. Recommendation breakdown

st.subheader("Recommended Actions")

a, b, c = st.columns(3)

a.metric(
    "Continue",
    int(
        selected["recommendation"]
        .eq("Continue").sum()
    )
)

b.metric(
    "Optimise",
    int(
        selected["recommendation"]
        .eq("Optimise").sum()
    )
)

c.metric(
    "Review",
    int(
        selected["recommendation"]
        .eq("Review").sum()
    )
)

COLOR_MAP = {
    "Continue": "#16a34a",
    "Optimise": "#f59e0b",
    "Review": "#ef4444"
}

# 9. Store profitability chart

fig = px.bar(
    selected.sort_values("total_margin"),
    x="total_margin",
    y="store_id",
    orientation="h",
    color="recommendation",
    color_discrete_map=COLOR_MAP,
    hover_data=[
        "city",
        "orders",
        "margin_per_order",
        "required_growth_pct"
    ],
    title="Total Contribution Margin by Store",
    labels={
        "total_margin": "Contribution Margin (INR)",
        "store_id": "Store"
    }
)

fig.add_vline(
    x=0,
    line_dash="dash",
    line_color="gray"
)

fig.update_layout(height=550)

st.plotly_chart(
    fig,
    use_container_width=True
)

# 10. Actual vs break-even demand

st.subheader("Actual vs Break-even Orders per Night")

feasible = selected[
    selected["break_even_orders_per_night"].notna()
]

if not feasible.empty:

    demand = feasible.melt(
        id_vars=["store_id", "city"],
        value_vars=[
            "orders_per_night",
            "break_even_orders_per_night"
        ],
        var_name="metric",
        value_name="daily_orders"
    )

    demand["metric"] = demand["metric"].map({
        "orders_per_night": "Actual demand",
        "break_even_orders_per_night": "Break-even demand"
    })

    fig = px.bar(
        demand,
        x="store_id",
        y="daily_orders",
        color="metric",
        barmode="group",
        color_discrete_map={
            "Actual demand": "#6366f1",
            "Break-even demand": "#f97316"
        },
        title="Demand Required to Reach Break-even"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

unfeasible = selected[
    selected["break_even_orders"].isna()
]

if not unfeasible.empty:

    st.warning(
        "Some stores cannot reach break-even through "
        "volume growth alone under current economics, "
        "or lack sufficient order data to estimate "
        "break-even demand."
    )

# 11. Store portfolio visualisation

fig = px.scatter(
    selected,
    x="orders_per_night",
    y="margin_per_order",
    color="recommendation",
    color_discrete_map=COLOR_MAP,
    size="orders",
    hover_name="store_id",
    hover_data=["city", "total_margin"],
    title="Store Portfolio: Demand vs Profitability",
    labels={
        "orders_per_night": "Average Night Orders",
        "margin_per_order": "Margin per Order (INR)"
    }
)

fig.add_hline(
    y=0,
    line_dash="dash",
    line_color="gray"
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# 12. Individual store drill-down

st.subheader("Individual Store Assessment")

store_id = st.selectbox(
    "Inspect store",
    selected["store_id"].tolist()
)

row = selected[
    selected["store_id"] == store_id
].iloc[0]

a, b, c = st.columns(3)

a.metric(
    "Store Margin / Order",
    money(row["margin_per_order"])
)

b.metric(
    "Average Orders / Night",
    f"{row['orders_per_night']:.1f}"
)

c.metric(
    "Break-even Orders / Night",
    (
        f"{row['break_even_orders_per_night']:.1f}"
        if pd.notna(
            row["break_even_orders_per_night"]
        )
        else "N/A"
    )
)

st.metric(
    "Illustrative Margin Effect of Stopping Night Service",
    money(row["shutdown_margin_effect"])
)

if row["recommendation"] == "Continue":

    st.success(
        "CONTINUE: The store generates positive "
        "contribution margin. Monitor service quality "
        "and sustained demand."
    )

elif row["recommendation"] == "Optimise":

    st.warning(
        "OPTIMISE: The store is currently loss-making "
        "but may reach break-even within the selected "
        "demand growth assumption."
    )

else:

    st.error(
        "REVIEW: Current economics require further "
        "investigation. Consider pricing, staffing, "
        "cost reduction or shorter operating hours."
    )

if row["shutdown_margin_effect"] > 0:

    st.caption(
        "Stopping night operations could improve direct "
        "contribution margin under the selected cost "
        "avoidability assumption."
    )

else:

    st.caption(
        "Stopping night operations would not improve "
        "direct contribution margin under the selected "
        "cost avoidability assumption."
    )

# 13. Detailed data table

st.subheader("Store Decision Matrix")

display_columns = [
    "store_id",
    "city",
    "orders",
    "operating_nights",
    "empty_nights",
    "store_cost",
    "total_margin",
    "margin_per_order",
    "margin_per_night",
    "orders_per_night",
    "break_even_orders_per_night",
    "additional_orders_needed",
    "required_growth_pct",
    "shutdown_margin_effect",
    "recommendation"
]

results = selected[
    display_columns
].sort_values("total_margin")

st.dataframe(
    results.round(2),
    use_container_width=True,
    hide_index=True
)

st.download_button(
    "Download Store Recommendations",
    results.round(2).to_csv(index=False),
    file_name="store_recommendations.csv",
    mime="text/csv"
)

# 14. Methodology

with st.expander("Decision Rules and Limitations"):

    st.markdown("""
    **Continue**

    The store has non-negative total contribution margin.

    **Optimise**

    The store is loss-making but can theoretically
    achieve break-even within the selected demand
    growth threshold.

    **Review**

    The store requires greater demand growth,
    improved variable economics or additional evidence.

    **Important limitations**

    - These classifications are decision-support
      rules, not automated closure decisions.
    - The default 25% growth threshold is an assumption.
    - Break-even demand assumes constant variable
      contribution per order and fixed operating costs.
    - A shutdown may shift demand to other stores
      or affect daytime orders and customer retention.
    - Only avoidable operating costs represent
      genuine potential savings.
    """)
