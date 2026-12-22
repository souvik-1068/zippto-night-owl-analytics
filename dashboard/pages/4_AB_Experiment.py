
import streamlit as st
import plotly.express as px

from utils import setup, load_csv

setup("A/B Experiment")

st.caption(
    "Full eight-week intention-to-treat analysis. "
    "All assigned users are included."
)

summary = load_csv(
    "experiment/group_summary.csv"
)

tests = load_csv(
    "experiment/statistical_tests.csv"
)

balance = load_csv(
    "experiment/randomisation_checks.csv"
)

lift = load_csv(
    "experiment/weekly_lift.csv"
)

frequency = tests[
    tests["metric"] ==
    "Night orders per assigned user"
].iloc[0]

finance = tests[
    tests["metric"] ==
    "Total margin per assigned user (INR)"
].iloc[0]

a, b, c = st.columns(3)

a.metric(
    "Assigned Users",
    f"{summary['assigned_users'].sum():,}"
)

b.metric(
    "Night Demand Lift",
    f"{frequency['relative_lift_pct']:.2f}%"
)

c.metric(
    "Total Margin Effect / User",
    f"₹{finance['difference']:.2f}"
)

st.subheader("Randomisation Checks")

st.dataframe(
    balance,
    use_container_width=True,
    hide_index=True
)

metric = st.selectbox(
    "Compare experiment metric",
    [
        "night_conversion_pct",
        "night_orders_per_user",
        "night_aov",
        "night_margin_per_order",
        "night_margin_per_user",
        "day_orders_per_user",
        "day_margin_per_user"
    ]
)

st.plotly_chart(
    px.bar(
        summary,
        x="experiment_group",
        y=metric,
        color="experiment_group",
        text_auto=".3f",
        title=metric.replace("_", " ").title()
    ),
    use_container_width=True
)

st.subheader("Statistical Significance")

st.dataframe(
    tests.round(6),
    use_container_width=True,
    hide_index=True
)

selected = st.selectbox(
    "Inspect confidence interval",
    tests["metric"].tolist()
)

result = tests[
    tests["metric"] == selected
].copy()

result["upper_error"] = (
    result["ci_upper"] - result["difference"]
)

result["lower_error"] = (
    result["difference"] - result["ci_lower"]
)

fig = px.scatter(
    result,
    x="difference",
    y="metric",
    error_x="upper_error",
    error_x_minus="lower_error",
    title="Treatment Effect — 95% Confidence Interval"
)

fig.add_vline(x=0, line_dash="dash")

st.plotly_chart(
    fig,
    use_container_width=True
)

st.plotly_chart(
    px.line(
        lift,
        x="launch_week",
        y="lift_pct",
        markers=True,
        title="Weekly Demand Lift and Novelty Effect"
    ),
    use_container_width=True
)

st.info(
    "Higher order frequency does not automatically "
    "mean higher profitability."
)
