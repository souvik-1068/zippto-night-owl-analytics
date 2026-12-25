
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


# Advanced experiment validation

st.divider()

st.header("Advanced Experiment Validation")

balance_advanced = load_csv(
    "experiment_validation/pre_launch_balance.csv"
)

weekly_effects = load_csv(
    "experiment_validation/weekly_treatment_effects.csv"
)

novelty_advanced = load_csv(
    "experiment_validation/novelty_test.csv"
)

incremental = load_csv(
    "experiment_validation/incremental_margin_tests.csv"
)

fee_check = load_csv(
    "experiment_validation/delivery_fee_check.csv"
)

# 1. Pre-launch balance

st.subheader("Pre-launch Randomisation Balance")

max_smd = balance_advanced["absolute_smd"].max()

flagged = int(
    balance_advanced["balance_flag"].sum()
)

a, b = st.columns(2)

a.metric(
    "Maximum Absolute SMD",
    f"{max_smd:.4f}"
)

b.metric(
    "Characteristics Flagged",
    flagged
)

if flagged == 0:

    st.success(
        "No measured pre-launch characteristics "
        "exceed the 0.10 balance threshold."
    )

else:

    st.warning(
        "Some pre-launch characteristics exceed "
        "the balance threshold. Investigate imbalance."
    )

fig = px.scatter(
    balance_advanced,
    x="smd",
    y="metric",
    color="balance_flag",
    title="Pre-launch Standardised Mean Differences"
)

fig.add_vline(
    x=0,
    line_color="gray"
)

fig.add_vline(
    x=-0.10,
    line_dash="dash",
    line_color="#ef4444"
)

fig.add_vline(
    x=0.10,
    line_dash="dash",
    line_color="#ef4444"
)

st.plotly_chart(
    fig,
    use_container_width=True
)

st.dataframe(
    balance_advanced.round(4),
    use_container_width=True,
    hide_index=True
)

# 2. Weekly treatment effects

st.subheader("Weekly Treatment Effects with Confidence Intervals")

weekly_effects["upper_error"] = (
    weekly_effects["ci_upper"]
    - weekly_effects["difference"]
).clip(lower=0)

weekly_effects["lower_error"] = (
    weekly_effects["difference"]
    - weekly_effects["ci_lower"]
).clip(lower=0)

fig = px.line(
    weekly_effects,
    x="launch_week",
    y="difference",
    error_y="upper_error",
    error_y_minus="lower_error",
    markers=True,
    title="Weekly Night Order Treatment Effect",
    labels={
        "difference": "Additional Night Orders per Assigned User",
        "launch_week": "Launch Week"
    }
)

fig.add_hline(
    y=0,
    line_dash="dash",
    line_color="gray"
)

fig.update_xaxes(dtick=1)

st.plotly_chart(
    fig,
    use_container_width=True
)

st.caption(
    "Error bars represent individual 95% confidence "
    "intervals. Weekly significance tests use "
    "Holm-adjusted p-values."
)

st.dataframe(
    weekly_effects.round(6),
    use_container_width=True,
    hide_index=True
)

# 3. Formal novelty effect

st.subheader("Formal Novelty Effect Test")

novelty_change = novelty_advanced.iloc[2]

a, b, c = st.columns(3)

a.metric(
    "Change in Treatment Effect",
    f"{novelty_change['difference']:.4f}"
)

b.metric(
    "P-value",
    f"{novelty_change['p_value']:.4g}"
)

c.metric(
    "Significant Change",
    (
        "Yes"
        if novelty_change["p_value"] < 0.05
        else "No"
    )
)

if (
    novelty_change["difference"] < 0
    and novelty_change["p_value"] < 0.05
):

    st.warning(
        "The absolute treatment effect declined "
        "significantly from the early to late period."
    )

else:

    st.info(
        "The test does not establish a statistically "
        "significant decline in the treatment effect."
    )

st.dataframe(
    novelty_advanced.round(6),
    use_container_width=True,
    hide_index=True
)

# 4. Margin excluding shared fixed costs

st.subheader("Incremental Variable Contribution Margin")

fig = px.bar(
    incremental,
    x="metric",
    y="difference",
    color="metric",
    text_auto=".2f",
    title="Treatment Effect Excluding Night Store Costs",
    labels={
        "difference": "Margin Effect per Assigned User (INR)"
    }
)

fig.add_hline(
    y=0,
    line_dash="dash",
    line_color="gray"
)

fig.update_layout(showlegend=False)

st.plotly_chart(
    fig,
    use_container_width=True
)

st.dataframe(
    incremental.round(6),
    use_container_width=True,
    hide_index=True
)

st.caption(
    "This analysis excludes shared fixed night-store "
    "costs to assess customer-level variable contribution. "
    "It does not estimate the full cost of a universal rollout."
)

# 5. Delivery fee verification

st.subheader("Delivery Fee Verification")

fig = px.bar(
    fee_check,
    x="hour_band",
    y="average_delivery_fee",
    color="experiment_group",
    barmode="group",
    text_auto=".2f",
    title="Actual Average Delivery Fees by Group"
)

st.plotly_chart(
    fig,
    use_container_width=True
)

st.dataframe(
    fee_check,
    use_container_width=True,
    hide_index=True
)

st.caption(
    "Delivery fee observations are conditional on "
    "completed orders and do not prove exposure "
    "for every assigned customer."
)
