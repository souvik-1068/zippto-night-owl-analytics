
from pathlib import Path
import duckdb
import pandas as pd
import json

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"

DB_PATH = PROCESSED / "zippto.duckdb"

TABLES = [
    "orders_clean",
    "refunds_clean",
    "customers",
    "stores",
    "riders",
    "experiment_assignment",
    "rider_cost"
]


def main():

    # 1. Verify processed files exist
    for table in TABLES:
        path = PROCESSED / f"{table}.parquet"

        if not path.exists():
            raise FileNotFoundError(path)

    # 2. Connect to DuckDB
    con = duckdb.connect(str(DB_PATH))

    try:

        # 3. Import processed tables
        for table in TABLES:

            path = PROCESSED / f"{table}.parquet"

            df = pd.read_parquet(path)

            con.register("temp_df", df)

            con.execute(f"""
                CREATE OR REPLACE TABLE {table} AS
                SELECT * FROM temp_df
            """)

            con.unregister("temp_df")

            print(f"{table}: {len(df):,} rows imported")

        # 4. Import cleaning audit
        audit = pd.read_csv(
            REPORTS / "data_quality_audit.csv"
        )

        con.register("audit_df", audit)

        con.execute("""
            CREATE OR REPLACE TABLE data_quality_audit AS
            SELECT * FROM audit_df
        """)

        con.unregister("audit_df")

        # 5. Import cost sheet
        with open(RAW / "cost_sheet.json") as f:
            cost_sheet = json.load(f)

        cost_df = pd.DataFrame([
            {
                "parameter": key,
                "value": json.dumps(value)
            }
            for key, value in cost_sheet.items()
        ])

        con.register("cost_df", cost_df)

        con.execute("""
            CREATE OR REPLACE TABLE cost_parameters AS
            SELECT * FROM cost_df
        """)

        con.unregister("cost_df")

        # 6. Create analytical views
        con.execute("""
            CREATE OR REPLACE VIEW orders_since_launch AS
            SELECT *
            FROM orders_clean
            WHERE since_launch = TRUE
        """)

        con.execute("""
            CREATE OR REPLACE VIEW night_orders AS
            SELECT *
            FROM orders_since_launch
            WHERE is_night = TRUE
        """)

        con.execute("""
            CREATE OR REPLACE VIEW day_orders AS
            SELECT *
            FROM orders_since_launch
            WHERE is_night = FALSE
        """)

        # 7. Validate row counts
        clean_count = con.execute("""
            SELECT COUNT(*) FROM orders_clean
        """).fetchone()[0]

        unique_count = con.execute("""
            SELECT COUNT(DISTINCT order_id)
            FROM orders_clean
        """).fetchone()[0]

        assert clean_count == unique_count

        assert clean_count == len(
            pd.read_parquet(
                PROCESSED / "orders_clean.parquet"
            )
        )

        launch_count = con.execute("""
            SELECT COUNT(*) FROM orders_since_launch
        """).fetchone()[0]

        night_count = con.execute("""
            SELECT COUNT(*) FROM night_orders
        """).fetchone()[0]

        day_count = con.execute("""
            SELECT COUNT(*) FROM day_orders
        """).fetchone()[0]

        assert launch_count == night_count + day_count

        # 8. Display database summary
        print("\nDATABASE TABLES AND VIEWS")

        print(
            con.execute("SHOW TABLES").df()
            .to_string(index=False)
        )

        print("\nDATABASE SUMMARY")

        print(f"Clean delivered orders: {clean_count:,}")
        print(f"Orders since launch:    {launch_count:,}")
        print(f"Night orders:           {night_count:,}")
        print(f"Day orders:             {day_count:,}")

        print("\nAll database checks passed.")

    finally:
        con.close()

    print(f"\nDatabase saved to: {DB_PATH}")


if __name__ == "__main__":
    main()
