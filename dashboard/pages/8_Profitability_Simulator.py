
import math
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from utils import setup, query, money

setup("Profitability Simulator")

st.caption(
    "Simulate changes in night demand, delivery fees "
    "and operating costs to evaluate break-even scenarios."
)

# 1. Load verified financial data

data = query("""
    SELECT
        city,
        SUM(orders) AS orders,
        SUM(gmv) AS gmv,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(night_store_cost) AS store_cost,
        SUM(contribution_margin) AS total_margin
    FROM economics_ledger
    WHERE hour_band = 'Night'
    GROUP BY city
    ORDER BY city
""")

# 2. City selection

st.sidebar.header("Scenario Settings")

city = st.sidebar.selectbox(
    "Select city",
    ["All Cities"] + data["city"].tolist()
)

selected = (
    data
    if city == "All Cities"
    else data[data["city"] == city]
)

baseline = selected.select_dtypes(
    include="number"
).sum()

orders = float(baseline["orders"])
revenue = float(baseline["net_revenue"])
rider = float(baseline["rider_cost"])
packaging = float(baseline["packaging_cost"])
store = float(baseline["store_cost"])
total_margin = float(baseline["total_margin"])

if orders <= 0:
    st.warning("No night orders available.")
    st.stop()

baseline_margin = total_margin / orders

revenue_per_order = revenue / orders
rider_per_order = rider / orders
packaging_per_order = packaging / orders

variable_margin = (
    revenue_per_order
    - rider_per_order
    - packaging_per_order
)

# 3. Scenario controls

additional_fee = st.sidebar.slider(
    "Additional delivery fee per order (INR)",
    min_value=0,
    max_value=60,
    value=0,
    step=1
)

demand_growth = st.sidebar.slider(
    "Change in night demand (%)",
    min_value=-50,
    max_value=100,
    value=0,
    step=5
)

store_reduction = st.sidebar.slider(
    "Night store cost reduction (%)",
    min_value=0,
    max_value=50,
    value=0,
    step=5
)

rider_reduction = st.sidebar.slider(
    "Rider cost savings per order (INR)",
    min_value=0,
    max_value=int(rider_per_order),
    value=0,
    step=1
)

# 4. Calculate scenario economics

projected_orders = max(
    1,
    round(orders * (1 + demand_growth / 100))
)

projected_revenue_per_order = (
    revenue_per_order + additional_fee
)

projected_rider_per_order = max(
    0,
    rider_per_order - rider_reduction
)

projected_store_cost = (
    store * (1 - store_reduction / 100)
)

projected_variable_margin = (
    projected_revenue_per_order
    - projected_rider_per_order
    - packaging_per_order
)

projected_revenue = (
    projected_revenue_per_order * projected_orders
)

projected_rider_cost = (
    projected_rider_per_order * projected_orders
)

projected_packaging_cost = (
    packaging_per_order * projected_orders
)

projected_total_margin = (
    projected_revenue
    - projected_rider_cost
    - projected_packaging_cost
    - projected_store_cost
)

projected_margin = (
    projected_total_margin / projected_orders
)

margin_improvement = (
    projected_total_margin - total_margin
)

# 5. Break-even calculations

if projected_variable_margin > 0:

    break_even_orders = math.ceil(
        projected_store_cost
        / projected_variable_margin
    )

    required_growth = (
        break_even_orders / orders - 1
    ) * 100

else:

    break_even_orders = None
    required_growth = None

additional_fee_needed = max(
    0,
    -projected_margin
)

# 6. Display baseline KPIs

st.subheader(f"Current Performance — {city}")

a, b, c = st.columns(3)

a.metric(
    "Current Night Orders",
    f"{orders:,.0f}"
)

b.metric(
    "Current Margin / Order",
    money(baseline_margin)
)

c.metric(
    "Current Total Margin",
    money(total_margin)
)

st.divider()

# 7. Display projected KPIs

st.subheader("Projected Performance")

a, b, c = st.columns(3)

a.metric(
    "Projected Orders",
    f"{projected_orders:,}",
    delta=f"{projected_orders - orders:+,.0f}"
)

b.metric(
    "Projected Margin / Order",
    money(projected_margin),
    delta=money(
        projected_margin - baseline_margin
    )
)

c.metric(
    "Projected Total Margin",
    money(projected_total_margin),
    delta=money(margin_improvement)
)

if projected_total_margin >= 0:

    st.success(
        "Under these assumptions, night operations "
        "reach contribution break-even or profitability."
    )

else:

    st.error(
        "Under these assumptions, night operations "
        "remain contribution-margin negative."
    )

# 8. Break-even analysis

st.subheader("Break-even Analysis")

a, b, c = st.columns(3)

a.metric(
    "Break-even Orders",
    (
        f"{break_even_orders:,}"
        if break_even_orders is not None
        else "Not achievable"
    )
)

b.metric(
    "Required Growth vs Current Orders",
    (
        f"{max(0, required_growth):.2f}%"
        if required_growth is not None
        else "N/A"
    )
)

c.metric(
    "Extra Fee Needed at Scenario Volume",
    money(additional_fee_needed)
)

# 9. Baseline vs projected comparison

comparison = pd.DataFrame({
    "Metric": [
        "Night Orders",
        "Net Revenue",
        "Rider Cost",
        "Packaging Cost",
        "Night Store Cost",
        "Total Contribution Margin",
        "Margin per Order"
    ],

    "Current": [
        orders,
        revenue,
        rider,
        packaging,
        store,
        total_margin,
        baseline_margin
    ],

    "Projected": [
        projected_orders,
        projected_revenue,
        projected_rider_cost,
        projected_packaging_cost,
        projected_store_cost,
        projected_total_margin,
        projected_margin
    ]
})

comparison["Change"] = (
    comparison["Projected"]
    - comparison["Current"]
)

st.subheader("Financial Comparison")

st.dataframe(
    comparison.round(2),
    use_container_width=True,
    hide_index=True
)

# 10. Contribution margin comparison

fig = go.Figure()

fig.add_trace(go.Bar(
    x=["Current", "Projected"],
    y=[baseline_margin, projected_margin],
    marker_color=[
        "#16a34a" if baseline_margin >= 0
        else "#ef4444",

        "#16a34a" if projected_margin >= 0
        else "#ef4444"
    ],
    text=[
        money(baseline_margin),
        money(projected_margin)
    ],
    textposition="outside"
))

fig.add_hline(
    y=0,
    line_dash="dash",
    line_color="gray"
)

fig.update_layout(
    title="Current vs Projected Margin per Order",
    yaxis_title="Contribution Margin (INR)",
    showlegend=False,
    height=400
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# 11. Projected margin waterfall

fig = go.Figure(go.Waterfall(

    measure=[
        "absolute",
        "relative",
        "relative",
        "relative",
        "total"
    ],

    x=[
        "Net Revenue",
        "Rider Cost",
        "Packaging",
        "Store Cost",
        "Contribution Margin"
    ],

    y=[
        projected_revenue_per_order,
        -projected_rider_per_order,
        -packaging_per_order,
        -projected_store_cost / projected_orders,
        0
    ],

    increasing={
        "marker": {"color": "#16a34a"}
    },

    decreasing={
        "marker": {"color": "#ef4444"}
    },

    totals={
        "marker": {"color": "#6366f1"}
    }
))

fig.update_layout(
    title="Projected Contribution Margin Build-up",
    yaxis_title="INR per Order",
    height=450
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# 12. Demand sensitivity curve

volumes = sorted(set(
    [
        max(1, int(orders * i / 100))
        for i in range(10, 301, 5)
    ]
    + [projected_orders, int(orders)]
    + (
        [break_even_orders]
        if break_even_orders
        else []
    )
))

margins = [
    projected_variable_margin * volume
    - projected_store_cost
    for volume in volumes
]

fig = go.Figure()

fig.add_trace(go.Scatter(
    x=volumes,
    y=margins,
    mode="lines",
    name="Projected Total Margin",
    line=dict(color="#6366f1", width=3)
))

fig.add_trace(go.Scatter(
    x=[projected_orders],
    y=[projected_total_margin],
    mode="markers",
    name="Selected Scenario",
    marker=dict(color="#f97316", size=12)
))

fig.add_hline(
    y=0,
    line_dash="dash",
    line_color="gray"
)

if break_even_orders is not None:

    fig.add_vline(
        x=break_even_orders,
        line_dash="dash",
        line_color="#16a34a",
        annotation_text="Break-even"
    )

fig.update_layout(
    title="Demand vs Contribution Margin",
    xaxis_title="Night Orders Over Eight Weeks",
    yaxis_title="Total Contribution Margin (INR)",
    height=450
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# 13. Download scenario results

st.download_button(
    "Download Scenario Analysis",
    comparison.round(2).to_csv(index=False),
    file_name="profitability_scenario.csv",
    mime="text/csv"
)

# 14. Explain modelling assumptions

with st.expander("Methodology and Limitations"):

    st.markdown("""
    **Contribution margin formula**

    Net revenue minus rider, packaging and night
    store operating costs.

    **Assumptions**

    - The analysis covers the same eight-week period.
    - Delivery fee increases are collected on all
      projected orders.
    - Demand changes are manually specified.
    - Average basket value and other variable costs
      remain constant.
    - Store cost savings must be operationally achievable.
    - Additional demand does not require extra fixed costs.
    - The model does not estimate price elasticity.
    - Results represent scenarios, not causal forecasts.
    """)
