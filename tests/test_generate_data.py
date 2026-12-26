from collections import Counter

import psycopg
import pytest

from data_generator.generate_data import END, load, make_data


@pytest.fixture(scope="module")
def generated():
    return make_data(seed=1, customers=200, merchants=20, payments=5000)


def test_same_seed_gives_same_data(generated):
    assert make_data(seed=1, customers=200, merchants=20, payments=5000) == generated


def test_failure_rate_is_realistic(generated):
    payments = generated[0]["payments"]
    failed = sum(p["status"].strip().upper() == "FAILED" for p in payments)
    assert 0.03 < failed / len(payments) < 0.15


def test_problem_counts_match_the_data(generated):
    tables, problems = generated
    payments = tables["payments"]
    assert problems["payments: negative amount"] == sum(p["amount"] < 0 for p in payments)
    assert problems["payments: missing customer"] == sum(p["customer_id"] is None for p in payments)
    assert problems["payments: unknown merchant"] == sum(p["merchant_id"] == "M99999" for p in payments)
    assert problems["payments: future date"] == sum(p["initiated_at"] > END for p in payments)
    assert problems["payments: untidy status"] == sum(p["status"] != p["status"].strip() for p in payments)

    extra_rows = sum(n - 1 for n in Counter(p["payment_id"] for p in payments).values())
    assert extra_rows == problems["payments: exact duplicate"] + problems["payments: newer version"]


def test_load_into_postgres(generated):
    tables, _ = generated
    with psycopg.connect() as conn:
        # Work in a temporary schema and undo it, so your real tables are not touched.
        conn.execute("CREATE SCHEMA load_test")
        conn.execute("SET LOCAL search_path TO load_test")
        load(conn, tables)
        for table, rows in tables.items():
            assert conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == len(rows)
        conn.rollback()
