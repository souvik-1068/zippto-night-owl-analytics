
import streamlit as st
import plotly.express as px
import pandas as pd

from utils import setup, get_data

setup("Customer Behaviour")

orders, ledger = get_data()

night = orders[orders["is_night"]]

if night.empty:
    st.info("Select Night in the hour-band filter.")
    st.stop()

frequency = (
    night.groupby("customer_id")
    .agg(
        night_orders=("order_id", "count"),
        gmv=("gmv", "sum")
    )
    .reset_index()
)

frequency["segment"] = pd.cut(
    frequency["night_orders"],
    bins=[0, 1, 3, float("inf")],
    labels=[
        "One-time",
        "Occasional",
        "Frequent"
    ]
)

repeat = frequency["night_orders"].ge(2)

a, b, c = st.columns(3)

a.metric(
    "Night Customers",
    f"{len(frequency):,}"
)

b.metric(
    "Repeat Customers",
    f"{repeat.sum():,}"
)

c.metric(
    "Night Repeat Rate",
    f"{repeat.mean() * 100:.2f}%"
)

segments = (
    frequency.groupby(
        "segment", observed=True
    )
    .agg(
        customers=("customer_id", "count"),
        orders=("night_orders", "sum")
    )
    .reset_index()
)

a, b = st.columns(2)

a.plotly_chart(
    px.pie(
        segments,
        names="segment",
        values="customers",
        hole=0.5,
        title="Customer Segments"
    ),
    use_container_width=True
)

b.plotly_chart(
    px.bar(
        segments,
        x="segment",
        y="orders",
        color="segment",
        title="Orders by Customer Segment"
    ),
    use_container_width=True
)

st.plotly_chart(
    px.histogram(
        frequency,
        x="night_orders",
        title="Night Order Frequency Distribution"
    ),
    use_container_width=True
)

st.dataframe(
    segments,
    use_container_width=True,
    hide_index=True
)

st.caption(
    "Repeat rate is calculated within the selected "
    "date range and filters, not lifetime retention."
)
