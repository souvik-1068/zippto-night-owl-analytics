
from pathlib import Path
import duckdb
import pandas as pd
import numpy as np

from experiment import welch_test
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parents[1]

DB_PATH = ROOT / "data/processed/zippto.duckdb"
OUTPUTS = ROOT / "outputs/experiment_validation"

OUTPUTS.mkdir(parents=True, exist_ok=True)


# 1. Standardised mean difference

def smd(treatment, control):

    t = np.asarray(treatment, dtype=float)
    c = np.asarray(control, dtype=float)

    pooled_sd = np.sqrt(
        (t.var(ddof=1) + c.var(ddof=1)) / 2
    )

    if pooled_sd == 0:
        return (
            0.0 if t.mean() == c.mean()
            else np.inf
        )

    return (t.mean() - c.mean()) / pooled_sd


def main():

    con = duckdb.connect(
        str(DB_PATH),
        read_only=True
    )

    try:

        # 2. Pre-launch customer characteristics

        users = con.execute("""
            SELECT
                e.customer_id,
                e.experiment_group,
                c.city,

                COUNT(o.order_id)
                    AS pre_orders,

                COALESCE(SUM(o.gmv), 0)
                    AS pre_gmv,

                COUNT(o.order_id) FILTER (
                    WHERE NOT o.is_night
                ) AS pre_day_orders

            FROM experiment_assignment e

            LEFT JOIN customers c
                ON e.customer_id = c.customer_id

            LEFT JOIN orders_clean o
                ON e.customer_id = o.customer_id
                AND NOT o.since_launch

            GROUP BY
                e.customer_id,
                e.experiment_group,
                c.city

        """).df()

        assert len(users) == 42000
        assert users["customer_id"].is_unique
        assert users["experiment_group"].nunique() == 2

        users["pre_active"] = (
            users["pre_orders"] > 0
        ).astype(int)

        city_columns = []

        for city in sorted(users["city"].dropna().unique()):

            col = f"city_{city}"

            users[col] = (
                users["city"] == city
            ).astype(int)

            city_columns.append(col)

        control_mask = (
            users["experiment_group"]
            .str.strip().str.lower().eq("control")
        )

        assert control_mask.any()
        assert (~control_mask).any()

        control = users[control_mask]
        treatment = users[~control_mask]

        balance_rows = []

        metrics = [
            "pre_orders",
            "pre_gmv",
            "pre_day_orders",
            "pre_active"
        ] + city_columns

        for metric in metrics:

            difference = smd(
                treatment[metric],
                control[metric]
            )

            balance_rows.append({
                "metric": metric,
                "control_mean": control[metric].mean(),
                "treatment_mean": treatment[metric].mean(),
                "smd": difference,
                "absolute_smd": abs(difference),
                "balance_flag": abs(difference) >= 0.10
            })

        balance = pd.DataFrame(balance_rows)

        # 3. Weekly customer-level night orders

        weekly_orders = con.execute("""
            SELECT
                customer_id,
                launch_week,
                COUNT(*) AS night_orders
            FROM night_orders
            GROUP BY customer_id, launch_week
        """).df()

        assert weekly_orders[
            "launch_week"
        ].between(1, 8).all()

        weekly = weekly_orders.pivot_table(
            index="customer_id",
            columns="launch_week",
            values="night_orders",
            aggfunc="sum",
            fill_value=0
        )

        # Include users with zero night orders
        weekly = weekly.reindex(
            index=users["customer_id"],
            columns=range(1, 9),
            fill_value=0
        ).fillna(0)

        assert len(weekly) == 42000

        assert weekly.to_numpy().sum() == (
            weekly_orders["night_orders"].sum()
        )

        treatment_weekly = weekly.loc[
            treatment["customer_id"]
        ]

        control_weekly = weekly.loc[
            control["customer_id"]
        ]

        # 4. Weekly treatment effects and CIs

        weekly_effects = []

        for week in range(1, 9):

            result = welch_test(
                treatment_weekly[week],
                control_weekly[week],
                f"Week {week}"
            )

            result["launch_week"] = week

            result["relative_lift_pct"] = (
                (
                    result["treatment"]
                    / result["control"] - 1
                ) * 100

                if result["control"] > 0
                else np.nan
            )

            weekly_effects.append(result)

        weekly_effects = pd.DataFrame(
            weekly_effects
        )

        weekly_effects["p_value_holm"] = (
            multipletests(
                weekly_effects["p_value"],
                method="holm"
            )[1]
        )

        weekly_effects["significant_holm"] = (
            weekly_effects["p_value_holm"] < 0.05
        )

        # 5. Formal early-vs-late novelty test

        treatment_early = (
            treatment_weekly[[1, 2]].mean(axis=1)
        )

        treatment_late = (
            treatment_weekly[[7, 8]].mean(axis=1)
        )

        control_early = (
            control_weekly[[1, 2]].mean(axis=1)
        )

        control_late = (
            control_weekly[[7, 8]].mean(axis=1)
        )

        novelty = pd.DataFrame([

            welch_test(
                treatment_early,
                control_early,
                "Early effect: weeks 1-2"
            ),

            welch_test(
                treatment_late,
                control_late,
                "Late effect: weeks 7-8"
            ),

            welch_test(
                treatment_late - treatment_early,
                control_late - control_early,
                "Change in effect: late minus early"
            )

        ])

        # 6. Margin excluding shared fixed store costs

        financials = con.execute("""
            SELECT
                e.customer_id,
                e.experiment_group,

                COALESCE(
                    SUM(o.margin_before_store_cost)
                    FILTER (WHERE o.is_night),
                    0
                ) AS night_variable_margin,

                COALESCE(
                    SUM(o.margin_before_store_cost)
                    FILTER (WHERE NOT o.is_night),
                    0
                ) AS day_variable_margin,

                COALESCE(
                    SUM(o.margin_before_store_cost),
                    0
                ) AS total_variable_margin

            FROM experiment_assignment e

            LEFT JOIN order_economics o
                ON e.customer_id = o.customer_id

            GROUP BY
                e.customer_id,
                e.experiment_group

        """).df()

        assert len(financials) == 42000

        f_control = financials[
            financials["experiment_group"]
            .str.strip().str.lower().eq("control")
        ]

        f_treatment = financials[
            ~financials["experiment_group"]
            .str.strip().str.lower().eq("control")
        ]

        margin_tests = []

        for metric in [
            "night_variable_margin",
            "day_variable_margin",
            "total_variable_margin"
        ]:

            result = welch_test(
                f_treatment[metric],
                f_control[metric],
                metric
            )

            margin_tests.append(result)

        margin_tests = pd.DataFrame(margin_tests)

        # 7. Verify actual delivery fee exposure

        fee_check = con.execute("""
            SELECT
                experiment_group,
                hour_band,
                COUNT(*) AS orders,
                ROUND(AVG(delivery_fee), 2)
                    AS average_delivery_fee,

                ROUND(
                    100.0 * AVG(
                        CAST(delivery_fee = 0 AS INTEGER)
                    ),
                    2
                ) AS zero_fee_order_pct

            FROM order_economics

            GROUP BY experiment_group, hour_band
            ORDER BY hour_band, experiment_group

        """).df()

        # 8. Export results

        datasets = {
            "pre_launch_balance": balance,
            "weekly_treatment_effects": weekly_effects,
            "novelty_test": novelty,
            "incremental_margin_tests": margin_tests,
            "delivery_fee_check": fee_check
        }

        for name, df in datasets.items():

            df.to_csv(
                OUTPUTS / f"{name}.csv",
                index=False
            )

            print("\n" + "=" * 65)
            print(name.upper())
            print("=" * 65)

            print(
                df.round(6).to_string(index=False)
            )

        print("\nAdvanced experiment validation completed.")

    finally:
        con.close()


if __name__ == "__main__":
    main()
