
import streamlit as st
from utils import setup, query, money

setup("Zippto Night Owl Analytics")

st.markdown("""
### Are late-night orders making or losing money?

An end-to-end profitability, customer behaviour
and experiment analysis for Zippto's late-night
delivery initiative.
""")

summary = query("""
    SELECT * FROM margin_by_band
""")

night = summary[
    summary["hour_band"] == "Night"
].iloc[0]

day = summary[
    summary["hour_band"] == "Day"
].iloc[0]

a, b, c, d = st.columns(4)

a.metric(
    "Night Orders",
    f"{int(night['orders']):,}"
)

b.metric(
    "Night Margin / Order",
    money(night["margin_per_order"])
)

c.metric(
    "Day Margin / Order",
    money(day["margin_per_order"])
)

d.metric(
    "Night Total Margin",
    money(night["total_contribution_margin"])
)

if night["total_contribution_margin"] < 0:

    st.warning(
        "Night operations are contribution-margin negative "
        "during the observed launch period."
    )

else:

    st.success(
        "Night operations generated positive contribution margin."
    )

st.subheader("Explore the Analysis")

st.page_link(
    "pages/1_Executive_Overview.py",
    label="Executive Overview"
)

st.page_link(
    "pages/2_Unit_Economics.py",
    label="Unit Economics"
)

st.page_link(
    "pages/3_City_Analysis.py",
    label="City Analysis"
)

st.page_link(
    "pages/4_AB_Experiment.py",
    label="A/B Experiment"
)

st.page_link(
    "pages/5_Customer_Behaviour.py",
    label="Customer Behaviour"
)

st.page_link(
    "pages/6_Demand_Forecast.py",
    label="Demand Forecast"
)

st.page_link(
    "pages/7_Ask_the_Data.py",
    label="Ask the Data"
)

st.page_link(
    "pages/8_Profitability_Simulator.py",
    label="Profitability Simulator"
)

st.page_link(
    "pages/9_Store_Recommendations.py",
    label="Store Recommendations"
)

st.page_link(
    "pages/10_Retention_Cohorts.py",
    label="Customer Retention Cohorts"
)

st.divider()

st.caption(
    "Data period: 3 Aug – 22 Nov 2026 | "
    "Night hours: 00:00–04:00 IST | "
    "Built with Python, DuckDB, Plotly and Streamlit."
)
