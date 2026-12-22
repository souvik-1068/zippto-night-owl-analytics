
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from utils import setup, load_csv

setup("Demand Forecast")

st.caption(
    "Forecast period: 23 Nov – 20 Dec 2026"
)

history = load_csv(
    "forecast/historical_daily.csv"
)

forecast = load_csv(
    "forecast/daily_forecast.csv"
)

evaluation = load_csv(
    "forecast/model_evaluation.csv"
)

weekly = load_csv(
    "forecast/weekly_forecast.csv"
)

city = st.sidebar.selectbox(
    "Forecast city",
    sorted(history["city"].unique())
)

h = history[history["city"] == city].copy()
f = forecast[forecast["city"] == city].copy()

h["order_date"] = pd.to_datetime(h["order_date"])
f["order_date"] = pd.to_datetime(f["order_date"])

a, b = st.columns(2)

a.metric(
    "Projected Four-Week Orders",
    f"{f['forecast_orders'].sum():,.0f}"
)

b.metric(
    "Selected Model",
    f["model"].iloc[0]
)

fig = go.Figure()

fig.add_trace(go.Scatter(
    x=h["order_date"],
    y=h["night_orders"],
    name="Historical Demand"
))

fig.add_trace(go.Scatter(
    x=f["order_date"],
    y=f["upper_bound"],
    line=dict(width=0),
    showlegend=False
))

fig.add_trace(go.Scatter(
    x=f["order_date"],
    y=f["lower_bound"],
    fill="tonexty",
    line=dict(width=0),
    name="Empirical Error Band"
))

fig.add_trace(go.Scatter(
    x=f["order_date"],
    y=f["forecast_orders"],
    line=dict(dash="dash"),
    name="Forecast"
))

fig.update_layout(
    title=f"Night Demand Forecast — {city}",
    yaxis_title="Orders"
)

st.plotly_chart(
    fig,
    use_container_width=True
)

st.subheader("Model Evaluation")

st.dataframe(
    evaluation[
        evaluation["city"] == city
    ].round(2),
    use_container_width=True,
    hide_index=True
)

st.subheader("Weekly Forecast")

st.dataframe(
    weekly[
        weekly["city"] == city
    ].round(2),
    use_container_width=True,
    hide_index=True
)

st.warning(
    "Forecasts assume unchanged operating conditions. "
    "Error bands are empirical, not calibrated "
    "95% prediction intervals."
)
