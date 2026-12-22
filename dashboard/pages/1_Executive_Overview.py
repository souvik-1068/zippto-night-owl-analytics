
import streamlit as st
import plotly.express as px

from utils import (
    setup, get_data, show_kpis,
    margin_summary
)

setup("Executive Overview")

orders, ledger = get_data()

show_kpis(orders, ledger)

st.divider()

weekly = (
    orders.groupby(
        ["launch_week", "hour_band"],
        as_index=False
    ).agg(orders=("order_id", "count"))
)

margin = margin_summary(
    ledger, ["launch_week", "hour_band"]
)

a, b = st.columns(2)

a.plotly_chart(
    px.line(
        weekly,
        x="launch_week",
        y="orders",
        color="hour_band",
        markers=True,
        title="Weekly Order Demand"
    ),
    use_container_width=True
)

b.plotly_chart(
    px.line(
        margin,
        x="launch_week",
        y="margin_per_order",
        color="hour_band",
        markers=True,
        title="Weekly Contribution Margin / Order"
    ),
    use_container_width=True
)

city = margin_summary(
    ledger, ["city", "hour_band"]
)

st.plotly_chart(
    px.bar(
        city,
        x="city",
        y="margin_per_order",
        color="hour_band",
        barmode="group",
        title="Profitability by City"
    ),
    use_container_width=True
)

st.subheader("Order-Level Drill-down")

selected_city = st.selectbox(
    "Inspect city",
    sorted(orders["city"].unique())
)

detail = orders[
    orders["city"] == selected_city
][[
    "order_id",
    "created_at_ist",
    "hour_band",
    "gmv",
    "net_gmv",
    "contribution_margin",
    "on_time"
]]

st.dataframe(
    detail.head(500),
    use_container_width=True,
    hide_index=True
)

st.download_button(
    "Download filtered orders",
    detail.to_csv(index=False),
    file_name="filtered_orders.csv",
    mime="text/csv"
)
