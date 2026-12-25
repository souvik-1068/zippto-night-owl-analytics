
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from utils import setup, query

setup("Customer Retention Cohorts")

st.caption(
    "Track whether night customers return "
    "in subsequent weeks after their first night order."
)

# 1. Load customer cohort data

data = query("""

    WITH customer_weeks AS (
        SELECT DISTINCT
            customer_id,
            launch_week
        FROM night_orders
    ),

    first_order AS (
        SELECT
            customer_id,
            MIN(launch_week) AS cohort_week
        FROM customer_weeks
        GROUP BY customer_id
    )

    SELECT
        f.cohort_week,
        w.launch_week - f.cohort_week
            AS retention_week,
        c.city,
        e.experiment_group,
        COUNT(DISTINCT w.customer_id)
            AS active_customers

    FROM customer_weeks w

    JOIN first_order f
        ON w.customer_id = f.customer_id

    JOIN customers c
        ON w.customer_id = c.customer_id

    JOIN experiment_assignment e
        ON w.customer_id = e.customer_id

    GROUP BY
        f.cohort_week,
        retention_week,
        c.city,
        e.experiment_group

    ORDER BY
        f.cohort_week,
        retention_week

""")

# 2. Sidebar filters

st.sidebar.header("Cohort Filters")

cities = sorted(data["city"].unique())

groups = sorted(
    data["experiment_group"].unique()
)

selected_cities = st.sidebar.multiselect(
    "Customer home city",
    cities,
    default=cities
)

selected_groups = st.sidebar.multiselect(
    "Experiment group",
    groups,
    default=groups
)

filtered = data[
    data["city"].isin(selected_cities)
    &
    data["experiment_group"].isin(selected_groups)
]

if filtered.empty:

    st.warning("No customers match the filters.")
    st.stop()

# 3. Cohort matrix

counts = filtered.pivot_table(
    index="cohort_week",
    columns="retention_week",
    values="active_customers",
    aggfunc="sum",
    fill_value=0
)

counts = counts.reindex(
    columns=range(8),
    fill_value=0
).sort_index().astype(float)

cohort_sizes = counts[0].copy()

# Future weeks have not been observed.
# Keep them missing instead of showing 0%.

for cohort in counts.index:

    for week in counts.columns:

        if cohort + week > 8:

            counts.loc[cohort, week] = np.nan

retention = counts.div(
    cohort_sizes.replace(0, np.nan),
    axis=0
) * 100

# 4. Weighted retention by cohort age

overall_rows = []

for week in retention.columns:

    observed = counts[week].notna()

    eligible = cohort_sizes[observed].sum()

    returning = counts.loc[
        observed, week
    ].sum()

    overall_rows.append({
        "retention_week": week,
        "eligible_customers": eligible,
        "returning_customers": returning,
        "retention_pct": (
            returning / eligible * 100
            if eligible > 0
            else np.nan
        )
    })

overall = pd.DataFrame(overall_rows)

# 5. KPIs

week_one = overall[
    overall["retention_week"] == 1
].iloc[0]

week_four = overall[
    overall["retention_week"] == 4
].iloc[0]

a, b, c = st.columns(3)

a.metric(
    "Night Customers",
    f"{cohort_sizes.sum():,.0f}"
)

b.metric(
    "Week 1 Retention",
    f"{week_one['retention_pct']:.2f}%"
    if pd.notna(week_one["retention_pct"])
    else "N/A"
)

c.metric(
    "Week 4 Retention",
    f"{week_four['retention_pct']:.2f}%"
    if pd.notna(week_four["retention_pct"])
    else "N/A"
)

# 6. Retention heatmap

st.subheader("Weekly Customer Retention Heatmap")

labels = [
    f"Launch W{int(w)} ({int(cohort_sizes.loc[w]):,})"
    for w in retention.index
]

annotations = [

    [
        f"{value:.1f}%"
        if pd.notna(value)
        else ""
        for value in row
    ]

    for row in retention.to_numpy()

]

fig = go.Figure(go.Heatmap(
    z=retention.to_numpy(),

    x=[
        f"W{week}"
        for week in retention.columns
    ],

    y=labels,

    text=annotations,
    texttemplate="%{text}",

    customdata=counts.to_numpy(),

    colorscale=[
        [0.0, "#172554"],
        [0.25, "#1e40af"],
        [0.50, "#2563eb"],
        [0.75, "#0d9488"],
        [1.0, "#16a34a"]
    ],

    zmin=0,
    zmax=100,

    hoverongaps=False,

    hovertemplate=(
        "%{y}<br>"
        "Retention week: %{x}<br>"
        "Retention: %{z:.2f}%<br>"
        "Active customers: %{customdata:.0f}"
        "<extra></extra>"
    ),

    colorbar=dict(
        title="Retention %"
    ),

    xgap=3,
    ygap=3
))

fig.update_layout(
    height=500,
    xaxis_title="Weeks Since First Night Order",
    yaxis_title="First Night Order Cohort"
)

fig.update_xaxes(side="top")
fig.update_yaxes(autorange="reversed")

st.plotly_chart(
    fig,
    use_container_width=True
)

st.caption(
    "W0 is 100% by definition. Blank cells indicate "
    "future weeks outside the observation period, "
    "not zero retention."
)

# 7. Retention curve

st.subheader("Weighted Retention Curve")

fig = px.line(
    overall,
    x="retention_week",
    y="retention_pct",
    markers=True,
    hover_data=[
        "eligible_customers",
        "returning_customers"
    ],
    title="Night Customer Retention by Cohort Age",
    labels={
        "retention_week": "Weeks Since First Night Order",
        "retention_pct": "Customer Retention (%)"
    }
)

fig.update_layout(
    yaxis_range=[0, 105]
)

fig.update_xaxes(dtick=1)

st.plotly_chart(
    fig,
    use_container_width=True
)

# 8. New customer acquisition by launch week

acquisition = (
    cohort_sizes
    .rename("new_night_customers")
    .reset_index()
)

st.subheader("New Night Customer Acquisition")

fig = px.bar(
    acquisition,
    x="cohort_week",
    y="new_night_customers",
    text_auto=True,
    title="First Night Orders by Launch Week",
    labels={
        "cohort_week": "Launch Week",
        "new_night_customers": "New Night Customers"
    }
)

fig.update_traces(
    marker_color="#6366f1"
)

fig.update_xaxes(dtick=1)

st.plotly_chart(
    fig,
    use_container_width=True
)

# 9. Compare experiment groups

st.subheader("Retention by Experiment Group")

group_results = []

for group in selected_groups:

    group_data = filtered[
        filtered["experiment_group"] == group
    ]

    group_counts = group_data.pivot_table(
        index="cohort_week",
        columns="retention_week",
        values="active_customers",
        aggfunc="sum",
        fill_value=0
    )

    group_counts = group_counts.reindex(
        columns=range(8),
        fill_value=0
    ).astype(float)

    for cohort in group_counts.index:

        for week in group_counts.columns:

            if cohort + week > 8:

                group_counts.loc[
                    cohort, week
                ] = np.nan

    for week in group_counts.columns:

        observed = group_counts[week].notna()

        eligible = group_counts.loc[
            observed, 0
        ].sum()

        returning = group_counts.loc[
            observed, week
        ].sum()

        group_results.append({
            "experiment_group": group,
            "retention_week": week,
            "eligible_customers": eligible,
            "retention_pct": (
                returning / eligible * 100
                if eligible > 0
                else np.nan
            )
        })

group_retention = pd.DataFrame(group_results)

fig = px.line(
    group_retention,
    x="retention_week",
    y="retention_pct",
    color="experiment_group",
    markers=True,
    hover_data=["eligible_customers"],
    title="Descriptive Retention by Experiment Group"
)

fig.update_xaxes(dtick=1)
fig.update_yaxes(range=[0, 105])

st.plotly_chart(
    fig,
    use_container_width=True
)

st.warning(
    "Retention among night adopters is descriptive. "
    "Comparing active adopters between experiment "
    "groups is not an intention-to-treat causal test."
)

# 10. Export results

st.subheader("Detailed Retention Data")

st.dataframe(
    overall.round(2),
    use_container_width=True,
    hide_index=True
)

st.download_button(
    "Download Cohort Matrix",
    retention.round(2).to_csv(),
    file_name="customer_retention_cohorts.csv",
    mime="text/csv"
)

st.download_button(
    "Download Retention Summary",
    overall.round(2).to_csv(index=False),
    file_name="retention_summary.csv",
    mime="text/csv"
)

# 11. Methodology

with st.expander("Methodology and Limitations"):

    st.markdown("""
    **Cohort definition**

    Customers are assigned to a cohort based
    on their first observed post-launch night order.

    **Weekly retention**

    Customers placing at least one night order in
    a particular subsequent week divided by the
    original cohort size.

    **Observation window**

    Unobserved future weeks are excluded rather
    than treated as zero retention.

    **Weighted retention**

    Returning customers divided by eligible
    customers across observed cohorts.

    **Limitations**

    - Retention measures weekly activity,
      not permanent customer survival.
    - Customers can skip a week and return later.
    - Customer home city is used for city filtering.
    - Repeat behaviour does not establish causation.
    - Long-term retention beyond eight weeks
      cannot be measured.
    """)
