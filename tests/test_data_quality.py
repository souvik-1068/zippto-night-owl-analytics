
from pathlib import Path
import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "zippto.duckdb"


@pytest.fixture(scope="module")
def db():
    con = duckdb.connect(
        str(DB_PATH),
        read_only=True
    )
    yield con
    con.close()


def scalar(db, query):
    return db.execute(query).fetchone()[0]


def test_cleaned_order_count(db):
    assert scalar(db, """
        SELECT COUNT(*) FROM orders_clean
    """) == 316981


def test_unique_order_ids(db):
    assert scalar(db, """
        SELECT COUNT(*) - COUNT(DISTINCT order_id)
        FROM orders_clean
    """) == 0


def test_no_test_orders(db):
    assert scalar(db, """
        SELECT COUNT(*)
        FROM orders_clean
        WHERE is_test = TRUE
    """) == 0


def test_delivered_only(db):
    assert scalar(db, """
        SELECT COUNT(*)
        FROM orders_clean
        WHERE status <> 'DELIVERED'
    """) == 0


def test_four_cities(db):
    assert scalar(db, """
        SELECT COUNT(DISTINCT city)
        FROM orders_clean
    """) == 4


def test_refund_reconciliation(db):
    difference = scalar(db, """
        SELECT
            (SELECT SUM(refund_amount)
             FROM refunds_clean)
            -
            (SELECT SUM(refund_amount)
             FROM orders_clean)
    """)

    assert abs(difference) < 0.01


def test_net_gmv(db):
    assert scalar(db, """
        SELECT COUNT(*)
        FROM orders_clean
        WHERE ABS(
            net_gmv - (gmv - refund_amount)
        ) > 0.01
    """) == 0


def test_night_classification(db):
    assert scalar(db, """
        SELECT COUNT(*)
        FROM orders_clean
        WHERE is_night IS DISTINCT FROM (
            EXTRACT(HOUR FROM created_at_ist) < 4
        )
    """) == 0


def test_launch_classification(db):
    assert scalar(db, """
        SELECT COUNT(*)
        FROM orders_clean
        WHERE since_launch IS DISTINCT FROM (
            created_at_ist >=
            TIMESTAMP '2026-09-28 00:00:00'
        )
    """) == 0


def test_experiment_assignments(db):
    assert scalar(db, """
        SELECT COUNT(*)
        FROM experiment_assignment
    """) == 42000

    assert scalar(db, """
        SELECT COUNT(DISTINCT customer_id)
        FROM experiment_assignment
    """) == 42000


def test_no_missing_assignments(db):
    assert scalar(db, """
        SELECT COUNT(*)
        FROM orders_clean
        WHERE experiment_group IS NULL
    """) == 0


def test_referential_integrity(db):
    assert scalar(db, """
        SELECT COUNT(*)
        FROM orders_clean o
        LEFT JOIN customers c
            ON o.customer_id = c.customer_id
        LEFT JOIN stores s
            ON o.store_id = s.store_id
        LEFT JOIN riders r
            ON o.rider_id = r.rider_id
        LEFT JOIN experiment_assignment e
            ON o.customer_id = e.customer_id
        WHERE c.customer_id IS NULL
           OR s.store_id IS NULL
           OR r.rider_id IS NULL
           OR e.customer_id IS NULL
    """) == 0
