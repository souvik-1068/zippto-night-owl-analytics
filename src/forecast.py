
from pathlib import Path
import duckdb
import pandas as pd
import numpy as np

from statsmodels.tsa.holtwinters import ExponentialSmoothing
from sklearn.metrics import mean_absolute_error

ROOT = Path(__file__).resolve().parents[1]

DB_PATH = ROOT / "data/processed/zippto.duckdb"
OUTPUTS = ROOT / "outputs/forecast"

OUTPUTS.mkdir(parents=True, exist_ok=True)

FORECAST_DAYS = 28
VALIDATION_DAYS = 7

MODELS = [
    "Seasonal Naive",
    "Moving Average",
    "Holt-Winters"
]


# 1. Load complete daily demand series
def load_daily_demand(con):

    daily = con.execute("""
        SELECT
            city,
            CAST(order_date AS DATE) AS order_date,
            COUNT(*) AS night_orders
        FROM night_orders
        GROUP BY city, order_date
        ORDER BY city, order_date
    """).df()

    daily["order_date"] = pd.to_datetime(
        daily["order_date"]
    )

    dates = pd.date_range(
        "2026-09-28",
        "2026-11-22",
        freq="D"
    )

    cities = sorted(daily["city"].unique())

    index = pd.MultiIndex.from_product(
        [cities, dates],
        names=["city", "order_date"]
    )

    daily = (
        daily.set_index(["city", "order_date"])
        .reindex(index, fill_value=0)
        .reset_index()
    )

    return daily


# 2. Forecasting models
def predict(train, model, horizon):

    values = np.asarray(train, dtype=float)

    if model == "Seasonal Naive":

        forecast = np.resize(
            values[-7:],
            horizon
        )

    elif model == "Moving Average":

        forecast = np.repeat(
            values[-7:].mean(),
            horizon
        )

    elif model == "Holt-Winters":

        fitted = ExponentialSmoothing(
            values,
            trend="add",
            damped_trend=True,
            seasonal="add",
            seasonal_periods=7,
            initialization_method="estimated"
        ).fit(optimized=True)

        forecast = fitted.forecast(horizon)

    else:
        raise ValueError(model)

    return np.maximum(forecast, 0)


# 3. Rolling-origin backtesting
def backtest(series, model):

    records = []

    # First 28 days used for initial training.
    # Four subsequent 7-day validation windows.
    for cutoff in range(
        28,
        len(series) - VALIDATION_DAYS + 1,
        VALIDATION_DAYS
    ):

        train = series.iloc[:cutoff]

        actual = series.iloc[
            cutoff:cutoff + VALIDATION_DAYS
        ]

        predicted = predict(
            train,
            model,
            len(actual)
        )

        for date, observed, forecast in zip(
            actual.index,
            actual.values,
            predicted
        ):

            records.append({
                "order_date": date,
                "actual": observed,
                "predicted": forecast,
                "error": observed - forecast
            })

    result = pd.DataFrame(records)

    mae = mean_absolute_error(
        result["actual"],
        result["predicted"]
    )

    rmse = np.sqrt(
        np.mean(result["error"] ** 2)
    )

    wape = (
        result["error"].abs().sum()
        / result["actual"].sum() * 100
    )

    return result, mae, rmse, wape


# 4. Customer behaviour analysis
def customer_behaviour(con):

    behaviour = con.execute("""
        WITH customer_frequency AS (
            SELECT
                customer_id,
                COUNT(*) AS night_orders,
                SUM(gmv) AS night_gmv,
                SUM(refund_amount) AS refunds
            FROM night_orders
            GROUP BY customer_id
        )

        SELECT
            c.city,
            e.experiment_group,

            COUNT(*) AS night_customers,

            COUNT(*) FILTER (
                WHERE f.night_orders >= 2
            ) AS repeat_customers,

            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE f.night_orders >= 2
                ) / COUNT(*), 2
            ) AS repeat_rate_pct,

            ROUND(AVG(f.night_orders), 2)
                AS orders_per_customer,

            ROUND(
                SUM(f.night_gmv)
                / SUM(f.night_orders), 2
            ) AS night_aov

        FROM customer_frequency f

        JOIN customers c
            ON f.customer_id = c.customer_id

        JOIN experiment_assignment e
            ON f.customer_id = e.customer_id

        GROUP BY c.city, e.experiment_group
        ORDER BY c.city, e.experiment_group
    """).df()

    segments = con.execute("""
        WITH frequency AS (
            SELECT
                customer_id,
                COUNT(*) AS night_orders,
                SUM(gmv) AS gmv
            FROM night_orders
            GROUP BY customer_id
        ),

        segmented AS (
            SELECT
                *,
                CASE
                    WHEN night_orders = 1
                        THEN 'One-time'
                    WHEN night_orders BETWEEN 2 AND 3
                        THEN 'Occasional'
                    ELSE 'Frequent'
                END AS segment
            FROM frequency
        )

        SELECT
            segment,
            COUNT(*) AS customers,
            SUM(night_orders) AS night_orders,
            ROUND(SUM(gmv), 2) AS gmv,
            ROUND(
                100.0 * COUNT(*)
                / SUM(COUNT(*)) OVER (), 2
            ) AS customer_share_pct
        FROM segmented
        GROUP BY segment
    """).df()

    return behaviour, segments


# 5. Main forecasting pipeline
def main():

    con = duckdb.connect(
        str(DB_PATH),
        read_only=True
    )

    try:

        daily = load_daily_demand(con)

        assert len(daily) == 224

        actual_total = con.execute("""
            SELECT COUNT(*) FROM night_orders
        """).fetchone()[0]

        assert daily["night_orders"].sum() == actual_total

        evaluations = []
        forecasts = []
        backtests = []

        for city, city_data in daily.groupby("city"):

            series = (
                city_data
                .set_index("order_date")["night_orders"]
                .sort_index()
                .asfreq("D")
            )

            assert len(series) == 56

            city_results = []

            for model in MODELS:

                result, mae, rmse, wape = backtest(
                    series,
                    model
                )

                result["city"] = city
                result["model"] = model

                backtests.append(result)

                city_results.append({
                    "city": city,
                    "model": model,
                    "mae": mae,
                    "rmse": rmse,
                    "wape_pct": wape
                })

            best = min(
                city_results,
                key=lambda row: row["mae"]
            )

            best_model = best["model"]

            for row in city_results:

                row["selected"] = (
                    row["model"] == best_model
                )

                evaluations.append(row)

            prediction = predict(
                series,
                best_model,
                FORECAST_DAYS
            )

            residuals, _, _, _ = backtest(
                series,
                best_model
            )

            # Empirical error bands from validation
            lower_error, upper_error = np.quantile(
                residuals["error"],
                [0.025, 0.975]
            )

            lower = np.maximum(
                prediction + lower_error,
                0
            )

            upper = np.maximum(
                prediction + upper_error,
                lower
            )

            future_dates = pd.date_range(
                series.index.max() + pd.Timedelta(days=1),
                periods=FORECAST_DAYS,
                freq="D"
            )

            forecast = pd.DataFrame({
                "city": city,
                "order_date": future_dates,
                "model": best_model,
                "forecast_orders": np.round(prediction, 2),
                "lower_bound": np.round(lower, 2),
                "upper_bound": np.round(upper, 2)
            })

            forecasts.append(forecast)

            print(
                f"{city}: {best_model} | "
                f"MAE={best['mae']:.2f}"
            )

        evaluation = pd.DataFrame(evaluations)

        forecast = pd.concat(
            forecasts,
            ignore_index=True
        )

        backtest_results = pd.concat(
            backtests,
            ignore_index=True
        )

        forecast["forecast_week"] = (
            (
                forecast["order_date"]
                - pd.Timestamp("2026-11-23")
            ).dt.days // 7 + 1
        )

        weekly = (
            forecast.groupby(
                ["city", "forecast_week"]
            )
            .agg(
                forecast_orders=(
                    "forecast_orders", "sum"
                )
            )
            .reset_index()
        )

        behaviour, segments = customer_behaviour(con)

        # Validation
        assert len(forecast) == 112
        assert len(weekly) == 16
        assert len(evaluation) == 12
        assert evaluation["selected"].sum() == 4
        assert forecast["forecast_orders"].ge(0).all()

        assert segments["night_orders"].sum() == actual_total

        datasets = {
            "historical_daily": daily,
            "model_evaluation": evaluation,
            "backtest_results": backtest_results,
            "daily_forecast": forecast,
            "weekly_forecast": weekly,
            "customer_behaviour": behaviour,
            "customer_segments": segments
        }

        for name, df in datasets.items():

            df.to_csv(
                OUTPUTS / f"{name}.csv",
                index=False
            )

        print("\nMODEL EVALUATION")
        print(evaluation.round(2).to_string(index=False))

        print("\nFOUR-WEEK FORECAST BY CITY")

        print(
            forecast.groupby("city")["forecast_orders"]
            .sum()
            .round()
            .to_string()
        )

        print("\nCUSTOMER SEGMENTS")
        print(segments.to_string(index=False))

        print("\nCUSTOMER REPEAT BEHAVIOUR")
        print(behaviour.to_string(index=False))

        print("\nAll forecast validations passed.")
        print("Outputs saved:", OUTPUTS)

    finally:
        con.close()


if __name__ == "__main__":
    main()
