from decimal import Decimal
from pathlib import Path
import duckdb
import numpy as np
import json

ROOT = Path(__file__).resolve().parents[1]

DB_PATH = ROOT / "data" / "processed" / "zippto.duckdb"
SQL_PATH = ROOT / "sql" / "unit_economics.sql"
OUTPUTS = ROOT / "outputs"

OUTPUTS.mkdir(parents=True, exist_ok=True)


def main():

    with open(ROOT / "data/raw/cost_sheet.json") as f:
        costs = json.load(f)

    # Verify SQL constants match official cost sheet
    assert costs["gross_margin_on_goods"] == 0.22
    assert costs["packaging_cost_per_order"] == 7.0
    assert costs[
        "night_store_cost_per_store_per_night_inr"
    ] == 2300.0

    con = duckdb.connect(str(DB_PATH))

    try:
        # Execute SQL model
        con.execute(SQL_PATH.read_text(encoding="utf-8"))

        def scalar(query):
            value = con.execute(query).fetchone()[0]

            if isinstance(value, Decimal):
                return float(value)

            return value

        # Validate order count
        source_orders = scalar("""
            SELECT COUNT(*)
            FROM orders_since_launch
        """)

        model_orders = scalar("""
            SELECT COUNT(*)
            FROM order_economics
        """)

        assert source_orders == model_orders

        assert model_orders == scalar("""
            SELECT COUNT(DISTINCT order_id)
            FROM order_economics
        """)

        # Validate rider cost joins
        assert scalar("""
            SELECT COUNT(*)
            FROM order_economics
            WHERE rider_cost IS NULL
        """) == 0

        # Validate night store eligibility
        assert scalar("""
            SELECT COUNT(*)
            FROM order_economics o
            LEFT JOIN store_night_costs s
                ON o.store_id = s.store_id
                AND CAST(o.order_date AS DATE) = s.night_date
            WHERE o.is_night
                AND s.store_id IS NULL
        """) == 0

        # Validate store-night calendar
        store_nights = scalar("""
            SELECT COUNT(*)
            FROM store_night_costs
        """)

        assert store_nights == 896

        expected_cost = scalar("""
            SELECT SUM(total_store_cost)
            FROM store_night_costs
        """)

        allocated_cost = scalar("""
            SELECT SUM(night_store_cost)
            FROM order_economics
        """)

        unallocated_cost = scalar("""
            SELECT SUM(unallocated_store_cost)
            FROM store_night_costs
        """)

        assert np.isclose(
            expected_cost,
            allocated_cost + unallocated_cost
        )

        assert np.isclose(expected_cost, 2060800)

        # Validate margin reconciliation
        difference = scalar("""
            SELECT
                SUM(net_revenue)
                - SUM(rider_cost)
                - SUM(packaging_cost)
                - SUM(night_store_cost)
                - SUM(contribution_margin)
            FROM economics_ledger
        """)

        assert abs(difference) < 0.01

        assert scalar("""
            SELECT SUM(orders)
            FROM economics_ledger
        """) == source_orders

        # Day orders should not incur night store costs
        assert scalar("""
            SELECT COUNT(*)
            FROM order_economics
            WHERE NOT is_night
              AND night_store_cost <> 0
        """) == 0

        # Export analytical outputs
        queries = {
            "margin_by_band":
                "SELECT * FROM margin_by_band ORDER BY hour_band",

            "margin_by_city_band":
                "SELECT * FROM margin_by_city_band "
                "ORDER BY hour_band, margin_per_order",

            "margin_by_hour":
                "SELECT * FROM margin_by_hour ORDER BY hour",

            "margin_by_week":
                "SELECT * FROM margin_by_week "
                "ORDER BY launch_week, hour_band",

            "store_night_costs":
                "SELECT * FROM store_night_costs "
                "ORDER BY night_date, store_id"
        }

        for name, query in queries.items():

            df = con.execute(query).df()

            df.to_csv(
                OUTPUTS / f"{name}.csv",
                index=False
            )

            print(f"Exported: {name}.csv")

        print("\nSTORE COST RECONCILIATION")

        print(f"Store-nights: {store_nights:,}")

        print("Zero-order store-nights:", scalar("""
            SELECT COUNT(*)
            FROM store_night_costs
            WHERE night_orders = 0
        """))

        print(f"Expected cost: Rs. {expected_cost:,.2f}")
        print(f"Allocated cost: Rs. {allocated_cost:,.2f}")
        print(f"Unallocated cost: Rs. {unallocated_cost:,.2f}")

        print("\nNIGHT VS DAY PROFITABILITY")

        print(con.execute("""
            SELECT *
            FROM margin_by_band
        """).df().to_string(index=False))

        print("\nNIGHT PROFITABILITY BY CITY")

        print(con.execute("""
            SELECT
                city,
                orders,
                night_store_cost,
                total_contribution_margin,
                margin_per_order
            FROM margin_by_city_band
            WHERE hour_band = 'Night'
            ORDER BY margin_per_order
        """).df().to_string(index=False))

        print("\nAll unit economics validations passed.")

    finally:
        con.close()


if __name__ == "__main__":
    main()
