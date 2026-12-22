from bootstrap import initialise_database
from pathlib import Path
import duckdb
import pandas as pd
import streamlit as st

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
        layout="wide"
    )

    st.title(title)

    st.caption(
        "Zippto Night Owl | "
        "28 Sep – 22 Nov 2026 | IST"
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
