
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

FILES = [
    "reports/data_quality_audit.csv",
    "reports/answer_table.csv",
    "outputs/margin_by_band.csv",
    "outputs/margin_by_city_band.csv",
    "outputs/experiment/group_summary.csv",
    "outputs/experiment/randomisation_checks.csv",
    "outputs/experiment/statistical_tests.csv",
    "outputs/experiment/weekly_lift.csv",
    "outputs/forecast/model_evaluation.csv",
    "outputs/forecast/weekly_forecast.csv",
    "outputs/forecast/customer_segments.csv",
    "outputs/forecast/customer_behaviour.csv"
]

sections = []

for file in FILES:

    path = ROOT / file

    heading = (
        "\n" + "=" * 80
        + "\n" + file
        + "\n" + "=" * 80
    )

    if not path.exists():

        sections.append(
            heading + "\nFILE NOT FOUND"
        )

        continue

    df = pd.read_csv(path)

    if file == "reports/answer_table.csv":

        df = df.drop(
            columns=["sql_query"],
            errors="ignore"
        )

    sections.append(
        heading + "\n"
        + df.round(6).to_string(index=False)
    )

report = "\n\n".join(sections)

output = ROOT / "reports/report_summary.txt"

output.write_text(
    report,
    encoding="utf-8"
)

print(report)

print("\nReport summary generated successfully.")
print("Saved to:", output)
