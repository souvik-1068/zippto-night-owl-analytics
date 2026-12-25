from bootstrap import initialise_database
from pathlib import Path
import duckdb
import pandas as pd
import streamlit as st
import plotly.express as px

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data/processed/zippto.duckdb"
OUTPUTS = ROOT / "outputs"


@st.cache_resource
def prepare_database():
    return initialise_database()

@st.cache_data
def query(sql, params=None):

    if not DB_PATH.exists():

        with st.spinner("Preparing analytical database..."):
            prepare_database()

    with duckdb.connect(
        str(DB_PATH),
        read_only=True
    ) as con:

        return con.execute(
            sql, params or []
        ).df()


@st.cache_data
def load_csv(path):

    return pd.read_csv(OUTPUTS / path)



def setup(title):

    st.set_page_config(
        page_title=f"Zippto | {title}",
        page_icon="🌙",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # Consistent chart colours

    px.defaults.color_discrete_sequence = [
        "#818CF8",
        "#22D3EE",
        "#F59E0B",
        "#22C55E",
        "#F472B6",
        "#EF4444"
    ]

    px.defaults.color_discrete_map = {
        "Night": "#818CF8",
        "Day": "#22D3EE",
        "control": "#94A3B8",
        "free_delivery": "#818CF8",
        "Continue": "#22C55E",
        "Optimise": "#F59E0B",
        "Review": "#EF4444"
    }

    st.markdown("""
    <style>

    .stMainBlockContainer,
    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1500px;
    }

    [data-testid="stSidebar"] {
        border-right: 1px solid #263347;
    }

    [data-testid="stMetric"] {
        background-color: #151E30;
        border: 1px solid #263347;
        padding: 20px;
        border-radius: 14px;
        min-height: 120px;
    }

    [data-testid="stMetricLabel"] {
        font-weight: 500;
        font-size: 14px;
    }

    [data-testid="stMetricValue"] {
        font-weight: 700;
        letter-spacing: -1px;
    }

    [data-testid="stPlotlyChart"] {
        border: 1px solid #263347;
        border-radius: 14px;
        padding: 6px;
    }

    [data-testid="stDataFrame"] {
        border-radius: 12px;
        overflow: hidden;
    }

    [data-testid="stPageLink"] {
        background: #151E30;
        border: 1px solid #263347;
        border-radius: 10px;
        margin-bottom: 8px;
        padding: 6px 10px;
    }

    [data-testid="stPageLink"]:hover {
        border-color: #818CF8;
    }

    .stButton > button,
    .stDownloadButton > button {
        border-radius: 10px;
        font-weight: 600;
    }

    h1 {
        font-weight: 750;
        letter-spacing: -1.5px;
    }

    h2, h3 {
        letter-spacing: -0.5px;
    }

    @media (max-width: 768px) {

        [data-testid="stMetric"] {
            padding: 12px;
            min-height: 100px;
        }

        [data-testid="stMetricValue"] {
            font-size: 24px;
        }

    }

    /* Premium dashboard cards */

    [data-testid="stMetric"] {
        background: linear-gradient(
            145deg,
            #172238,
            #101827
        );
        box-shadow: 0 4px 18px rgba(0,0,0,0.15);
        transition: transform 0.2s ease,
                    border-color 0.2s ease;
    }

    [data-testid="stMetric"]:hover {
        transform: translateY(-3px);
        border-color: #818CF8;
    }

    /* Smooth chart borders */

    [data-testid="stPlotlyChart"] {
        background: #111B2D;
        border: 1px solid #263347;
        box-shadow: 0 4px 18px rgba(0,0,0,0.12);
    }

    /* Navigation cards */

    [data-testid="stPageLink"] {
        border-radius: 12px;
        padding: 10px;
        transition: background 0.2s ease,
                    border-color 0.2s ease;
    }

    [data-testid="stPageLink"]:hover {
        background: #252B49;
        border-color: #818CF8;
    }

    /* Buttons */

    .stButton > button:hover,
    .stDownloadButton > button:hover {
        border-color: #818CF8;
        color: #A5B4FC;
    }

    /* Chat messages */

    [data-testid="stChatMessage"] {
        background: #111B2D;
        border: 1px solid #263347;
        border-radius: 14px;
        padding: 12px;
    }

    /* Accessibility */

    @media (prefers-reduced-motion: reduce) {

        [data-testid="stMetric"],
        [data-testid="stPageLink"] {
            transition: none;
        }

        [data-testid="stMetric"]:hover {
            transform: none;
        }
    }
    
    </style>
    """, unsafe_allow_html=True)

    st.title(title)

    st.caption(
        "ZIPPTO NIGHT OWL  •  "
        "28 SEP – 22 NOV 2026  •  IST"
    )



def money(value):

    if pd.isna(value):
        return "N/A"

    return f"₹{value:,.2f}"


def filters():

    st.sidebar.header("Analysis Filters")

    cities = query("""
        SELECT DISTINCT city
        FROM orders_clean
        ORDER BY city
    """)["city"].tolist()

    groups = query("""
        SELECT DISTINCT experiment_group
        FROM experiment_assignment
        ORDER BY experiment_group
    """)["experiment_group"].tolist()

    selected_cities = st.sidebar.multiselect(
        "City", cities, default=cities
    )

    selected_bands = st.sidebar.multiselect(
        "Hour band",
        ["Day", "Night"],
        default=["Day", "Night"]
    )

    weeks = st.sidebar.slider(
        "Launch week",
        1, 8, (1, 8)
    )

    selected_groups = st.sidebar.multiselect(
        "Experiment group",
        groups,
        default=groups
    )

    if not all([
        selected_cities,
        selected_bands,
        selected_groups
    ]):

        st.warning(
            "Select at least one option in each filter."
        )

        st.stop()

    return {
        "cities": selected_cities,
        "bands": selected_bands,
        "weeks": weeks,
        "groups": selected_groups,
        "all_groups": set(selected_groups) == set(groups)
    }


def conditions(f, ledger=False):

    groups = list(f["groups"])

    if ledger and f["all_groups"]:
        groups.append("Unallocated")

    def placeholders(values):
        return ",".join(["?"] * len(values))

    where = f"""
        city IN ({placeholders(f['cities'])})
        AND hour_band IN ({placeholders(f['bands'])})
        AND launch_week BETWEEN ? AND ?
        AND experiment_group IN ({placeholders(groups)})
    """

    params = (
        f["cities"]
        + f["bands"]
        + list(f["weeks"])
        + groups
    )

    return where, params


def filtered_orders(f):

    where, params = conditions(f)

    return query(
        f"SELECT * FROM order_economics WHERE {where}",
        params
    )


def filtered_ledger(f):

    where, params = conditions(f, ledger=True)

    return query(
        f"SELECT * FROM economics_ledger WHERE {where}",
        params
    )


def get_data():

    f = filters()

    orders = filtered_orders(f)
    ledger = filtered_ledger(f)

    if orders.empty:
        st.warning("No orders match these filters.")
        st.stop()

    if not f["all_groups"]:

        st.caption(
            "Group-level margins include allocated costs. "
            "Shared zero-order store costs are not "
            "attributed to individual experiment groups."
        )

    return orders, ledger


def show_kpis(orders, ledger):

    n = len(orders)

    night = orders[orders["is_night"]]

    frequency = night.groupby("customer_id").size()

    repeat = (
        frequency.ge(2).mean() * 100
        if len(frequency) else None
    )

    margin = ledger["contribution_margin"].sum()

    a, b, c = st.columns(3)

    a.metric("Delivered Orders", f"{n:,}")

    b.metric(
        "Net GMV",
        money(orders["net_gmv"].sum())
    )

    c.metric(
        "Average Order Value",
        money(orders["gmv"].mean())
    )

    d, e, f = st.columns(3)

    d.metric(
        "Contribution Margin / Order",
        money(margin / n)
    )

    e.metric(
        "Night Repeat Rate",
        f"{repeat:.2f}%" if repeat is not None else "N/A"
    )

    f.metric(
        "On-Time Delivery",
        f"{orders['on_time'].mean() * 100:.2f}%"
    )


def margin_summary(ledger, dimensions):

    result = (
        ledger.groupby(dimensions, as_index=False)
        .agg(
            orders=("orders", "sum"),
            gmv=("gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            night_store_cost=("night_store_cost", "sum"),
            total_margin=("contribution_margin", "sum")
        )
    )

    result["margin_per_order"] = (
        result["total_margin"]
        / result["orders"].replace(0, float("nan"))
    )

    return result
