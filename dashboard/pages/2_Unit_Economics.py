
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from utils import (
    setup, get_data, margin_summary, money
)

setup("Unit Economics")

orders, ledger = get_data()

summary = margin_summary(
    ledger, ["hour_band"]
)

a, b = st.columns(2)

a.metric(
    "Total Contribution Margin",
    money(ledger["contribution_margin"].sum())
)

b.metric(
    "Total Night Store Cost",
    money(ledger["night_store_cost"].sum())
)

st.plotly_chart(
    px.bar(
        summary,
        x="hour_band",
        y="margin_per_order",
        color="hour_band",
        text_auto=".2f",
        title="Contribution Margin per Order"
    ),
    use_container_width=True
)

selected_band = st.selectbox(
    "Margin breakdown",
    summary["hour_band"].tolist()
)

row = summary[
    summary["hour_band"] == selected_band
].iloc[0]

n = row["orders"]

if n > 0:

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
            row["net_revenue"] / n,
            -row["rider_cost"] / n,
            -row["packaging_cost"] / n,
            -row["night_store_cost"] / n,
            0
        ]
    ))

    fig.update_layout(
        title=f"{selected_band} Margin Breakdown",
        yaxis_title="INR per Order"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

hourly = (
    orders.groupby("hour", as_index=False)
    .agg(
        margin_per_order=(
            "contribution_margin", "mean"
        )
    )
)

st.plotly_chart(
    px.bar(
        hourly,
        x="hour",
        y="margin_per_order",
        title="Hourly Contribution Margin (IST)"
    ),
    use_container_width=True
)

st.caption(
    "Hourly results include allocated order costs. "
    "Zero-order store-night costs are included "
    "in the aggregate financial ledger."
)

st.dataframe(
    summary.round(2),
    use_container_width=True,
    hide_index=True
)
