
from pathlib import Path
import pandas as pd
import numpy as np

# 1. Project configuration
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"

PROCESSED.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

LAUNCH = pd.Timestamp("2026-09-28")

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad"
}

audit = []


def log_issue(issue, affected, before, after, fix):
    audit.append({
        "issue": issue,
        "rows_affected": int(affected),
        "rows_before": int(before),
        "rows_after": int(after),
        "fix": fix
    })


def standardise_city(series):
    result = series.str.strip().str.lower().map(CITY_MAP)
    assert result.notna().all(), "Unknown city detected"
    return result


def main():

    # 2. Load raw datasets
    orders = pd.read_csv(RAW / "orders.csv")
    customers = pd.read_csv(RAW / "customers.csv")
    stores = pd.read_csv(RAW / "stores.csv")
    riders = pd.read_csv(RAW / "riders.csv")
    experiment = pd.read_csv(
        RAW / "experiment_assignment.csv"
    )
    rider_cost = pd.read_csv(
        RAW / "cost_rider_by_hour.csv"
    )

    raw_count = len(orders)

    print("Raw transaction rows:", raw_count)

    # 3. Standardise city names
    corrected_city = standardise_city(orders["city"])

    city_affected = (
        orders["city"] != corrected_city
    ).sum()

    log_issue(
        "Inconsistent city names",
        city_affected,
        len(orders),
        len(orders),
        "Mapped city aliases to four canonical cities"
    )

    orders["city"] = corrected_city

    for df in [customers, stores, riders]:
        df["city"] = standardise_city(df["city"])

    # 4. Convert all timestamps to IST
    utc_mask = orders["created_at"].str.endswith("Z")

    assert (
        utc_mask == orders["source_system"].eq("legacy_pos")
    ).all(), "Unexpected timestamp source mismatch"

    utc_count = int(utc_mask.sum())

    orders["created_at_ist"] = (
        pd.to_datetime(
            orders["created_at"],
            format="mixed",
            utc=True
        ).dt.tz_localize(None)
        + pd.to_timedelta(
            utc_mask.astype(int) * 330,
            unit="m"
        )
    )

    log_issue(
        "Mixed UTC and IST timestamps",
        utc_count,
        len(orders),
        len(orders),
        "Converted UTC timestamps to IST; retained local IST"
    )

    assert orders["created_at_ist"].notna().all()

    # 5. Verify duplicate transactions
    keys = ["order_id", "status"]

    duplicates = orders[
        orders.duplicated(keys, keep=False)
    ]

    business_columns = [
        "customer_id",
        "store_id",
        "rider_id",
        "city",
        "created_at_ist",
        "gmv",
        "discount",
        "delivery_fee",
        "promo_code",
        "promised_minutes",
        "delivered_minutes",
        "is_test"
    ]

    conflicts = (
        duplicates.groupby(keys)[business_columns]
        .nunique(dropna=False)
        .gt(1)
    )

    assert not conflicts.any().any(), (
        "Conflicting duplicate transactions detected"
    )

    before = len(orders)

    orders = orders.drop_duplicates(
        subset=keys,
        keep="first"
    ).copy()

    duplicate_count = before - len(orders)

    log_issue(
        "Duplicate transactions",
        duplicate_count,
        before,
        len(orders),
        "Verified normalised business fields; retained one transaction"
    )

    # 6. Remove test transactions
    before = len(orders)

    orders = orders.loc[
        ~orders["is_test"]
    ].copy()

    log_issue(
        "Test transactions",
        before - len(orders),
        before,
        len(orders),
        "Excluded transactions flagged is_test"
    )

    # 7. Separate delivered, cancelled and refund rows
    delivered = orders[
        orders["status"].eq("DELIVERED")
    ].copy()

    refunds = orders[
        orders["status"].eq("REFUNDED")
    ].copy()

    cancelled = orders[
        orders["status"].eq("CANCELLED")
    ].copy()

    assert len(orders) == (
        len(delivered) + len(refunds) + len(cancelled)
    )

    log_issue(
        "Cancelled transactions",
        len(cancelled),
        len(orders),
        len(orders) - len(cancelled),
        "Excluded cancelled transactions"
    )

    # 8. Reconcile refunds
    assert refunds["gmv"].lt(0).all()
    assert refunds["order_id"].str.endswith("-R").all()

    refunds["original_order_id"] = (
        refunds["order_id"]
        .str.replace(r"-R$", "", regex=True)
    )

    refunds["refund_amount"] = -refunds["gmv"]

    assert refunds["original_order_id"].isin(
        delivered["order_id"]
    ).all(), "Unmatched refund detected"

    refund_summary = (
        refunds.groupby("original_order_id")["refund_amount"]
        .sum()
        .reset_index()
        .rename(columns={"original_order_id": "order_id"})
    )

    delivered = delivered.merge(
        refund_summary,
        on="order_id",
        how="left",
        validate="one_to_one"
    )

    delivered["refund_amount"] = (
        delivered["refund_amount"].fillna(0)
    )

    delivered["net_gmv"] = (
        delivered["gmv"] - delivered["refund_amount"]
    )

    log_issue(
        "Separate negative refund transactions",
        len(refunds),
        len(orders) - len(cancelled),
        len(delivered),
        "Linked refunds to original delivered orders"
    )

    assert np.isclose(
        delivered["refund_amount"].sum(),
        refunds["refund_amount"].sum()
    )

    # 9. Create analytical columns
    delivered["order_date"] = (
        delivered["created_at_ist"].dt.normalize()
    )

    delivered["hour"] = (
        delivered["created_at_ist"].dt.hour
    )

    delivered["hour_band"] = np.where(
        delivered["hour"] < 4,
        "Night",
        "Day"
    )

    delivered["is_night"] = (
        delivered["hour"] < 4
    )

    delivered["since_launch"] = (
        delivered["created_at_ist"] >= LAUNCH
    )

    delivered["week_start"] = (
        delivered["order_date"]
        - pd.to_timedelta(
            delivered["order_date"].dt.weekday,
            unit="D"
        )
    )

    delivered["launch_week"] = (
        (delivered["order_date"] - LAUNCH).dt.days
        // 7 + 1
    )

    delivered["on_time"] = (
        delivered["delivered_minutes"]
        <= delivered["promised_minutes"]
    )

    delivered["has_refund"] = (
        delivered["refund_amount"] > 0
    )

    # 10. Validate dimension relationships
    relationships = [
        ("customer_id", customers),
        ("store_id", stores),
        ("rider_id", riders),
        ("customer_id", experiment)
    ]

    for key, dimension in relationships:
        assert dimension[key].is_unique, (
            f"Duplicate dimension key: {key}"
        )

        assert delivered[key].isin(
            dimension[key]
        ).all(), f"Unmatched key: {key}"

    # 11. Attach experiment assignment
    delivered = delivered.merge(
        experiment[["customer_id", "experiment_group"]],
        on="customer_id",
        how="left",
        validate="many_to_one"
    )

    # 12. Handle missing promo codes
    missing_promos = delivered["promo_code"].isna().sum()

    delivered["promo_code"] = (
        delivered["promo_code"].fillna("NO_PROMO")
    )

    log_issue(
        "Missing promo codes",
        missing_promos,
        len(delivered),
        len(delivered),
        "Labelled missing promo codes as NO_PROMO"
    )

    # 13. Final quality checks
    assert delivered["order_id"].is_unique
    assert delivered["status"].eq("DELIVERED").all()
    assert not delivered["is_test"].any()
    assert delivered["city"].nunique() == 4
    assert delivered["gmv"].gt(0).all()
    assert delivered["delivered_minutes"].notna().all()
    assert delivered["experiment_group"].notna().all()
    assert delivered["refund_amount"].ge(0).all()

    assert raw_count == (
        duplicate_count
        + audit[3]["rows_affected"]
        + len(cancelled)
        + len(refunds)
        + len(delivered)
    )

    # 14. Export cleaned datasets
    datasets = {
        "orders_clean": delivered,
        "refunds_clean": refunds,
        "customers": customers,
        "stores": stores,
        "riders": riders,
        "experiment_assignment": experiment,
        "rider_cost": rider_cost
    }

    for name, df in datasets.items():
        df.to_parquet(
            PROCESSED / f"{name}.parquet",
            index=False
        )

    # 15. Export data quality audit
    audit_df = pd.DataFrame(audit)

    audit_df.to_csv(
        REPORTS / "data_quality_audit.csv",
        index=False
    )

    # 16. Print cleaning summary
    print("\n" + "=" * 50)
    print("ZIPPTO DATA CLEANING SUMMARY")
    print("=" * 50)

    print(f"Raw rows:              {raw_count:,}")
    print(f"UTC rows converted:    {utc_count:,}")
    print(f"City corrections:      {city_affected:,}")
    print(f"Duplicates removed:    {duplicate_count:,}")
    print(f"Test rows removed:     {audit[3]['rows_affected']:,}")
    print(f"Cancelled excluded:    {len(cancelled):,}")
    print(f"Refunds reconciled:    {len(refunds):,}")
    print(f"Clean delivered:       {len(delivered):,}")
    print(f"Total refunds:         Rs. {delivered['refund_amount'].sum():,.2f}")

    print("\nAll validation checks passed.")
    print("Processed datasets saved:", PROCESSED)
    print("Data quality audit saved:", REPORTS)


if __name__ == "__main__":
    main()
