
from pathlib import Path
import duckdb
import pandas as pd
import numpy as np
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data/processed/zippto.duckdb"
OUTPUTS = ROOT / "outputs/experiment"

OUTPUTS.mkdir(parents=True, exist_ok=True)

ALPHA = 0.05
BOOTSTRAPS = 2000
rng = np.random.default_rng(42)


# 1. Load customer-level experiment data
def load_data(con):

    return con.execute("""
        SELECT
            e.customer_id,
            e.experiment_group,
            c.city,

            COUNT(o.order_id) FILTER (
                WHERE o.is_night
            ) AS night_orders,

            COUNT(o.order_id) FILTER (
                WHERE NOT o.is_night
            ) AS day_orders,

            COALESCE(SUM(o.gmv) FILTER (
                WHERE o.is_night
            ), 0) AS night_gmv,

            COALESCE(SUM(o.contribution_margin) FILTER (
                WHERE o.is_night
            ), 0) AS night_margin,

            COALESCE(SUM(o.contribution_margin) FILTER (
                WHERE NOT o.is_night
            ), 0) AS day_margin

        FROM experiment_assignment e

        LEFT JOIN customers c
            ON e.customer_id = c.customer_id

        LEFT JOIN order_economics o
            ON e.customer_id = o.customer_id

        GROUP BY
            e.customer_id,
            e.experiment_group,
            c.city
    """).df()


# 2. Welch's t-test with confidence interval
def welch_test(treatment, control, metric):

    t = np.asarray(treatment, dtype=float)
    c = np.asarray(control, dtype=float)

    difference = t.mean() - c.mean()

    vt = t.var(ddof=1) / len(t)
    vc = c.var(ddof=1) / len(c)

    se = np.sqrt(vt + vc)

    df = (vt + vc) ** 2 / (
        vt ** 2 / (len(t) - 1)
        + vc ** 2 / (len(c) - 1)
    )

    critical = stats.t.ppf(0.975, df)

    _, p_value = stats.ttest_ind(
        t, c, equal_var=False
    )

    return {
        "metric": metric,
        "control": c.mean(),
        "treatment": t.mean(),
        "difference": difference,
        "ci_lower": difference - critical * se,
        "ci_upper": difference + critical * se,
        "p_value": p_value,
        "significant": p_value < ALPHA,
        "method": "Welch t-test"
    }


# 3. Conversion significance test
def conversion_test(treatment, control):

    t = treatment["night_orders"].gt(0)
    c = control["night_orders"].gt(0)

    pt = t.mean()
    pc = c.mean()

    difference = pt - pc

    _, p_value = proportions_ztest(
        [t.sum(), c.sum()],
        [len(t), len(c)]
    )

    se = np.sqrt(
        pt * (1 - pt) / len(t)
        + pc * (1 - pc) / len(c)
    )

    return {
        "metric": "Night conversion (%)",
        "control": pc * 100,
        "treatment": pt * 100,
        "difference": difference * 100,
        "ci_lower": (difference - 1.96 * se) * 100,
        "ci_upper": (difference + 1.96 * se) * 100,
        "p_value": p_value,
        "significant": p_value < ALPHA,
        "method": "Two-proportion Z-test"
    }


# 4. Customer-level bootstrap for ratio metrics
def bootstrap_ratio(treatment, control, numerator, metric):

    t = treatment[
        [numerator, "night_orders"]
    ].to_numpy(dtype=float)

    c = control[
        [numerator, "night_orders"]
    ].to_numpy(dtype=float)

    t_ratio = t[:, 0].sum() / t[:, 1].sum()
    c_ratio = c[:, 0].sum() / c[:, 1].sum()

    differences = []

    for _ in range(BOOTSTRAPS):

        ti = rng.integers(0, len(t), len(t))
        ci = rng.integers(0, len(c), len(c))

        ts = t[ti].sum(axis=0)
        cs = c[ci].sum(axis=0)

        if ts[1] > 0 and cs[1] > 0:

            differences.append(
                ts[0] / ts[1] - cs[0] / cs[1]
            )

    differences = np.asarray(differences)

    lower, upper = np.percentile(
        differences, [2.5, 97.5]
    )

    # Approximate two-sided bootstrap tail probability
    p_value = min(
        1.0,
        2 * min(
            (np.sum(differences <= 0) + 1)
            / (len(differences) + 1),

            (np.sum(differences >= 0) + 1)
            / (len(differences) + 1)
        )
    )

    return {
        "metric": metric,
        "control": c_ratio,
        "treatment": t_ratio,
        "difference": t_ratio - c_ratio,
        "ci_lower": lower,
        "ci_upper": upper,
        "p_value": p_value,
        "significant": bool(lower > 0 or upper < 0),
        "method": "Customer bootstrap (2000 resamples)"
    }


# 5. Experiment group summary
def group_summary(users):

    rows = []

    for group, df in users.groupby("experiment_group"):

        n = len(df)
        night_orders = df["night_orders"].sum()

        rows.append({
            "experiment_group": group,
            "assigned_users": n,

            "night_customers":
                df["night_orders"].gt(0).sum(),

            "night_conversion_pct":
                df["night_orders"].gt(0).mean() * 100,

            "night_orders": night_orders,

            "night_orders_per_user":
                night_orders / n,

            "night_aov":
                df["night_gmv"].sum() / night_orders,

            "night_total_margin":
                df["night_margin"].sum(),

            "night_margin_per_order":
                df["night_margin"].sum() / night_orders,

            "night_margin_per_user":
                df["night_margin"].mean(),

            "day_orders_per_user":
                df["day_orders"].mean(),

            "day_margin_per_user":
                df["day_margin"].mean()
        })

    return pd.DataFrame(rows)


# 6. Randomisation checks
def randomisation_checks(users):

    counts = users["experiment_group"].value_counts()

    chi2, srm_p = stats.chisquare(
        counts.values
    )

    city_table = pd.crosstab(
        users["city"],
        users["experiment_group"]
    )

    city_chi2, city_p, _, _ = (
        stats.chi2_contingency(city_table)
    )

    result = pd.DataFrame([
        {
            "test": "Sample ratio mismatch (50:50)",
            "statistic": chi2,
            "p_value": srm_p,
            "balance_flag": srm_p < ALPHA
        },
        {
            "test": "City distribution balance",
            "statistic": city_chi2,
            "p_value": city_p,
            "balance_flag": city_p < ALPHA
        }
    ])

    city_table.to_csv(
        OUTPUTS / "city_balance.csv"
    )

    return result


# 7. Weekly novelty analysis
def weekly_analysis(con, users, control_label, treatment_label):

    weekly = con.execute("""
        SELECT
            launch_week,
            experiment_group,
            COUNT(*) AS night_orders,
            COUNT(DISTINCT customer_id)
                AS night_customers,
            SUM(contribution_margin) AS night_margin
        FROM order_economics
        WHERE is_night
        GROUP BY launch_week, experiment_group
        ORDER BY launch_week, experiment_group
    """).df()

    denominators = (
        users["experiment_group"]
        .value_counts()
    )

    index = pd.MultiIndex.from_product(
        [
            range(1, 9),
            denominators.index
        ],
        names=["launch_week", "experiment_group"]
    )

    weekly = (
        weekly.set_index(
            ["launch_week", "experiment_group"]
        )
        .reindex(index, fill_value=0)
        .reset_index()
    )

    weekly["assigned_users"] = (
        weekly["experiment_group"]
        .map(denominators)
    )

    weekly["orders_per_user"] = (
        weekly["night_orders"]
        / weekly["assigned_users"]
    )

    weekly["conversion_pct"] = (
        weekly["night_customers"]
        / weekly["assigned_users"] * 100
    )

    weekly["margin_per_user"] = (
        weekly["night_margin"]
        / weekly["assigned_users"]
    )

    pivot = weekly.pivot(
        index="launch_week",
        columns="experiment_group",
        values="orders_per_user"
    )

    lift = pd.DataFrame({
        "launch_week": pivot.index,
        "control_orders_per_user":
            pivot[control_label].values,
        "treatment_orders_per_user":
            pivot[treatment_label].values,
        "lift_pct": (
            (
                pivot[treatment_label]
                / pivot[control_label].replace(0, np.nan)
            ) - 1
        ).values * 100
    })

    return weekly, lift


def main():

    con = duckdb.connect(
        str(DB_PATH),
        read_only=True
    )

    try:

        users = load_data(con)

        assert len(users) == 42000
        assert users["customer_id"].is_unique
        assert users["experiment_group"].nunique() == 2

        labels = users["experiment_group"].unique()

        control_label = next(
            label for label in labels
            if label.strip().lower() == "control"
        )

        treatment_label = next(
            label for label in labels
            if label != control_label
        )

        control = users[
            users["experiment_group"] == control_label
        ]

        treatment = users[
            users["experiment_group"] == treatment_label
        ]

        assert users["night_orders"].sum() == (
            con.execute("""
                SELECT COUNT(*)
                FROM order_economics
                WHERE is_night
            """).fetchone()[0]
        )

        print("Control group:", control_label)
        print("Treatment group:", treatment_label)

        summary = group_summary(users)
        balance = randomisation_checks(users)

        print("\nRunning statistical tests...")

        tests = [
            conversion_test(treatment, control),

            welch_test(
                treatment["night_orders"],
                control["night_orders"],
                "Night orders per assigned user"
            ),

            bootstrap_ratio(
                treatment, control,
                "night_gmv",
                "Night AOV (INR)"
            ),

            bootstrap_ratio(
                treatment, control,
                "night_margin",
                "Night margin per order (INR)"
            ),

            welch_test(
                treatment["night_margin"],
                control["night_margin"],
                "Night margin per assigned user (INR)"
            ),

            welch_test(
                treatment["day_orders"],
                control["day_orders"],
                "Day orders per assigned user"
            ),

            welch_test(
                treatment["day_margin"],
                control["day_margin"],
                "Day margin per assigned user (INR)"
            ),

            welch_test(
                treatment["night_margin"]
                + treatment["day_margin"],
                control["night_margin"]
                + control["day_margin"],
                "Total margin per assigned user (INR)"
            )
        ]

        results = pd.DataFrame(tests)

        # Adjust secondary tests for multiple comparisons
        from statsmodels.stats.multitest import multipletests

        results["p_value_holm"] = multipletests(
            results["p_value"],
            method="holm"
        )[1]

        results["significant_holm"] = (
            results["p_value_holm"] < ALPHA
        )

        # Relative lift is meaningful for positive baselines
        results["relative_lift_pct"] = np.where(
            results["control"] > 0,
            results["difference"]
            / results["control"].replace(0, np.nan) * 100,
            np.nan
        )

        weekly, lift = weekly_analysis(
            con, users, control_label, treatment_label
        )

        # Track fixed costs without an attributable order
        unallocated_cost = con.execute("""
            SELECT SUM(unallocated_store_cost)
            FROM store_night_costs
        """).fetchone()[0]

        cost_check = pd.DataFrame([{
            "unallocated_store_cost": unallocated_cost,
            "note": "Shared fixed cost; not assigned to either arm"
        }])

        datasets = {
            "group_summary": summary,
            "randomisation_checks": balance,
            "statistical_tests": results,
            "weekly_experiment": weekly,
            "weekly_lift": lift,
            "unallocated_cost": cost_check
        }

        for name, df in datasets.items():

            df.to_csv(
                OUTPUTS / f"{name}.csv",
                index=False
            )

        print("\nRANDOMISATION CHECKS")
        print(balance.to_string(index=False))

        print("\nGROUP SUMMARY")
        print(summary.round(4).to_string(index=False))

        print("\nSTATISTICAL TESTS")
        print(results.round(6).to_string(index=False))

        print("\nWEEKLY LIFT")
        print(lift.round(4).to_string(index=False))

        print("\nUnallocated fixed cost:", unallocated_cost)

        print("\nAll experiment outputs saved.")
        print("Experiment analysis completed.")

    finally:
        con.close()


if __name__ == "__main__":
    main()
