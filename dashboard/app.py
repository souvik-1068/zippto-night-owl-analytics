
import streamlit as st
import plotly.express as px

from utils import setup, query, money, ROOT

setup("Zippto Night Owl Analytics")


st.markdown("""
<style>

.hero-banner {
    position: relative;
    overflow: hidden;
    background:
        radial-gradient(
            ellipse at 90% 10%,
            rgba(129,140,248,0.30),
            transparent 50%
        ),
        linear-gradient(
            120deg,
            #111827 0%,
            #24204F 100%
        );
    padding: 38px;
    border-radius: 22px;
    border: 1px solid #373D65;
    margin-bottom: 25px;
}

.hero-banner h1 {
    color: #F8FAFC;
    font-size: clamp(26px, 4vw, 38px);
    line-height: 1.2;
    font-weight: 800;
    margin: 0;
}

.hero-banner p {
    color: #CBD5E1;
    font-size: 15px;
    line-height: 1.7;
    max-width: 650px;
    margin-top: 14px;
}

.hero-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    margin-top: 22px;
    color: #A5B4FC;
    font-size: 13px;
}

</style>

<div class="hero-banner">
    <h1>Is the night worth the cost?</h1>
    <p>
        Explore late-night delivery profitability,
        customer retention and promotional effectiveness
        through data-driven business intelligence.
    </p>
    <div class="hero-meta">
        <span>4 Cities</span>
        <span>16 Night-Enabled Stores</span>
        <span>42,000 Assigned Customers</span>
        <span>8 Launch Weeks</span>
    </div>
</div>

""", unsafe_allow_html=True)


# 1. Load verified results

summary = query("""
    SELECT *
    FROM margin_by_band
""")

night = summary[
    summary["hour_band"] == "Night"
].iloc[0]

day = summary[
    summary["hour_band"] == "Day"
].iloc[0]

total_orders = (
    night["orders"] + day["orders"]
)

night_share = (
    night["orders"] / total_orders * 100
)

# 2. Executive KPIs

a, b, c, d = st.columns(4)

a.metric(
    "Night Orders",
    f"{int(night['orders']):,}"
)

b.metric(
    "Night Order Share",
    f"{night_share:.2f}%"
)

c.metric(
    "Night Margin / Order",
    money(night["margin_per_order"])
)

d.metric(
    "Total Night Margin",
    money(night["total_contribution_margin"])
)

# 3. Executive insight

if night["total_contribution_margin"] < 0:

    st.warning(
        f"Night operations are contribution-margin "
        f"negative at "
        f"{money(night['margin_per_order'])} per order, "
        f"compared with "
        f"{money(day['margin_per_order'])} during the day."
    )

else:

    st.success(
        "Night operations generated positive "
        "contribution margin."
    )

# 4. Main financial and demand charts

left, right = st.columns(2)

with left:

    fig = px.bar(
        summary,
        x="hour_band",
        y="margin_per_order",
        color="hour_band",
        text_auto=".2f",
        title="Contribution Margin per Order",
        labels={
            "hour_band": "",
            "margin_per_order": "INR per Order"
        },
        color_discrete_map={
            "Night": "#EF4444",
            "Day": "#22C55E"
        }
    )

    fig.update_layout(
        showlegend=False,
        height=350
    )

    fig.add_hline(
        y=0,
        line_dash="dash",
        line_color="gray"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

with right:

    city_data = query("""
        SELECT
            city,
            margin_per_order
        FROM margin_by_city_band
        WHERE hour_band = 'Night'
        ORDER BY margin_per_order
    """)

    city_data["status"] = (
        city_data["margin_per_order"].apply(
            lambda x: "Profit" if x >= 0 else "Loss"
        )
    )

    fig = px.bar(
        city_data,
        x="margin_per_order",
        y="city",
        orientation="h",
        color="status",
        text_auto=".2f",
        title="Night Profitability by City",
        color_discrete_map={
            "Loss": "#EF4444",
            "Profit": "#22C55E"
        },
        labels={
            "margin_per_order": "INR per Order",
            "city": ""
        }
    )

    fig.update_layout(
        showlegend=False,
        height=350
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

# 5. Grouped navigation

st.divider()

st.subheader("Explore the Analysis")

a, b, c = st.columns(3)

with a:

    st.markdown("#### Business Performance")

    st.page_link(
        "pages/1_Executive_Overview.py",
        label="Executive Overview",
        icon="📊"
    )

    st.page_link(
        "pages/2_Unit_Economics.py",
        label="Unit Economics",
        icon="💰"
    )

    st.page_link(
        "pages/3_City_Analysis.py",
        label="City Analysis",
        icon="🏙️"
    )

    st.page_link(
        "pages/9_Store_Recommendations.py",
        label="Store Recommendations",
        icon="🏪"
    )

with b:

    st.markdown("#### Customer & Growth")

    st.page_link(
        "pages/4_AB_Experiment.py",
        label="A/B Experiment",
        icon="🧪"
    )

    st.page_link(
        "pages/5_Customer_Behaviour.py",
        label="Customer Behaviour",
        icon="👥"
    )

    st.page_link(
        "pages/10_Retention_Cohorts.py",
        label="Retention Cohorts",
        icon="📈"
    )

with c:

    st.markdown("#### Decision Intelligence")

    st.page_link(
        "pages/6_Demand_Forecast.py",
        label="Demand Forecast",
        icon="📅"
    )

    st.page_link(
        "pages/8_Profitability_Simulator.py",
        label="Profitability Simulator",
        icon="🎛️"
    )

    st.page_link(
        "pages/7_Ask_the_Data.py",
        label="Ask the Data",
        icon="🤖"
    )

# 6. Report downloads

st.divider()

st.subheader("Project Resources")

a, b, c = st.columns(3)

report = ROOT / "reports/final_report.pdf"
memo = ROOT / "reports/cfo_memo.pdf"
answers = ROOT / "reports/answer_table.csv"

with a:

    if report.exists():

        st.download_button(
            "Download Business Report",
            report.read_bytes(),
            file_name="final_report.pdf",
            mime="application/pdf"
        )

with b:

    if memo.exists():

        st.download_button(
            "Download CFO Memo",
            memo.read_bytes(),
            file_name="cfo_memo.pdf",
            mime="application/pdf"
        )

with c:

    if answers.exists():

        st.download_button(
            "Download SQL Answer Table",
            answers.read_bytes(),
            file_name="answer_table.csv",
            mime="text/csv"
        )

st.markdown(
    "[View Source Code on GitHub]"
    "(https://github.com/souvik-1068/"
    "zippto-night-owl-analytics)"
)

st.divider()


st.markdown(
    """
<div style="border-top:1px solid #263347; padding:25px 10px; text-align:center; margin-top:30px;">
<p style="color:#A5B4FC; font-size:16px; font-weight:700; margin:0;">
ZIPPTO NIGHT OWL ANALYTICS
</p>
<p style="color:#94A3B8; font-size:13px; margin:8px 0;">
Developed by Souvik Ghosh | India AI Open
</p>
<p style="color:#64748B; font-size:12px; margin:0;">
Python · DuckDB · Streamlit · Plotly · Groq
</p>
</div>
""",
    unsafe_allow_html=True
)

