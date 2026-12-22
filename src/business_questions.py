
from pathlib import Path
import duckdb
import pandas as pd
import json

ROOT = Path(__file__).resolve().parents[1]

DB_PATH = ROOT / "data/processed/zippto.duckdb"
SQL_PATH = ROOT / "sql/business_questions.sql"
REPORTS = ROOT / "reports"
OUTPUTS = ROOT / "outputs/business_questions"

REPORTS.mkdir(parents=True, exist_ok=True)
OUTPUTS.mkdir(parents=True, exist_ok=True)

QUESTIONS = [
    "Delivered orders after cleaning (all 16 weeks)",
    "Net GMV by city since launch, ranked",
    "Night order share since launch (%)",
    "Night vs day average order value",
    "Night vs day on-time delivery percentage",
    "Night vs day contribution margin per order",
    "City with most negative night margin per order",
    "Night customer repeat rate",
    "Night vs day refund rate as percentage of GMV",
    "Duplicate order rows removed",
    "Raw rows with UTC timestamps",
    "Night orders per assigned user and experiment lift"
]


def main():

    con = duckdb.connect(
        str(DB_PATH),
        read_only=True
    )

    answers = []

    try:

        statements = con.extract_statements(
            SQL_PATH.read_text(encoding="utf-8")
        )

        assert len(statements) == 12, (
            "Expected exactly 12 SQL queries"
        )

        for i, statement in enumerate(statements, start=1):

            query = statement.query

            result = con.execute(query).df()

            assert not result.empty, f"Q{i} returned no rows"

            assert not result.isna().any().any(), (
                f"Q{i} returned missing values"
            )

            result.to_csv(
                OUTPUTS / f"q{i:02d}.csv",
                index=False
            )

            answer = json.loads(
                result.to_json(orient="records")
            )

            answers.append({
                "question_id": f"Q{i}",
                "question": QUESTIONS[i - 1],
                "answer": json.dumps(
                    answer,
                    ensure_ascii=False
                ),
                "sql_query": query.strip()
            })

            print("\n" + "=" * 65)
            print(f"Q{i}: {QUESTIONS[i - 1]}")
            print("=" * 65)
            print(result.to_string(index=False))

        answer_table = pd.DataFrame(answers)

        answer_table.to_csv(
            REPORTS / "answer_table.csv",
            index=False,
            encoding="utf-8-sig"
        )

        assert len(answer_table) == 12

        # Validate key known audit answers
        assert pd.read_csv(
            OUTPUTS / "q01.csv"
        ).iloc[0, 0] == 316981

        assert pd.read_csv(
            OUTPUTS / "q10.csv"
        ).iloc[0, 0] == 3702

        assert pd.read_csv(
            OUTPUTS / "q11.csv"
        ).iloc[0, 0] == 102224

        # Validate experiment denominator
        experiment = pd.read_csv(
            OUTPUTS / "q12.csv"
        )

        assert len(experiment) == 2

        assert experiment["assigned_users"].sum() == 42000

        assert experiment["night_orders"].sum() == (
            con.execute(
                "SELECT COUNT(*) FROM night_orders"
            ).fetchone()[0]
        )

        print("\n" + "=" * 65)
        print("All 12 business questions answered.")
        print("All answer validations passed.")
        print("Answer table:", REPORTS / "answer_table.csv")

    finally:
        con.close()


if __name__ == "__main__":
    main()
