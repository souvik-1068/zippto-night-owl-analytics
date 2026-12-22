
import streamlit as st
import plotly.express as px

from utils import setup, get_data, margin_summary

setup("City Analysis")

orders, ledger = get_data()

summary = margin_summary(
    ledger, ["city", "hour_band"]
)

st.plotly_chart(
    px.bar(
        summary,
        x="city",
        y="margin_per_order",
        color="hour_band",
        barmode="group",
        text_auto=".2f",
        title="City-Level Profitability"
    ),
    use_container_width=True
)

performance = (
    orders.groupby(
        ["city", "hour_band"],
        as_index=False
    ).agg(
        orders=("order_id", "count"),
        net_gmv=("net_gmv", "sum"),
        aov=("gmv", "mean"),
        on_time_pct=("on_time", "mean")
    )
)

performance["on_time_pct"] *= 100

a, b = st.columns(2)

a.plotly_chart(
    px.bar(
        performance,
        x="city",
        y="net_gmv",
        color="hour_band",
        barmode="group",
        title="Net GMV by City"
    ),
    use_container_width=True
)

b.plotly_chart(
    px.bar(
        performance,
        x="city",
        y="on_time_pct",
        color="hour_band",
        barmode="group",
        title="On-Time Delivery (%)"
    ),
    use_container_width=True
)

st.subheader("Store-Level Drill-down")

stores = margin_summary(
    ledger,
    ["city", "store_id", "hour_band"]
)

st.dataframe(
    stores.sort_values(
        "margin_per_order"
    ).round(2),
    use_container_width=True,
    hide_index=True
)

st.download_button(
    "Download store analysis",
    stores.to_csv(index=False),
    file_name="store_analysis.csv",
    mime="text/csv"
)
