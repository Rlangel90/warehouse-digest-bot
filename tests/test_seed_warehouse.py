from datetime import date

from scripts.seed_warehouse import generate, seed

REFERENCE_TODAY = date(2026, 7, 18)


def test_generate_is_deterministic_for_a_given_seed():
    rows_a = generate(seed=42, days=10, reference_today=REFERENCE_TODAY)
    rows_b = generate(seed=42, days=10, reference_today=REFERENCE_TODAY)

    assert rows_a == rows_b


def test_generate_never_includes_reference_today_itself():
    rows = generate(seed=1, days=10, reference_today=REFERENCE_TODAY)

    assert all(row["created_at"].date() < REFERENCE_TODAY for row in rows)


def test_generate_shipment_ids_are_unique_across_the_window():
    rows = generate(seed=7, days=30, reference_today=REFERENCE_TODAY)

    ids = [row["shipment_id"] for row in rows]
    assert len(ids) == len(set(ids))


def test_different_seeds_produce_different_data():
    rows_a = generate(seed=1, days=10, reference_today=REFERENCE_TODAY)
    rows_b = generate(seed=2, days=10, reference_today=REFERENCE_TODAY)

    assert rows_a != rows_b


def test_generate_produces_a_mix_of_shipped_and_unshipped_rows():
    rows = generate(seed=7, days=30, reference_today=REFERENCE_TODAY)

    assert any(row["shipped_at"] is not None for row in rows)
    assert any(row["shipped_at"] is None for row in rows)


def test_seed_inserts_all_rows_into_the_shipments_table(pg_conn):
    rows = generate(seed=7, days=5, reference_today=REFERENCE_TODAY)

    inserted = seed(pg_conn, rows)

    assert inserted == len(rows)
    with pg_conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM shipments")
        assert cur.fetchone()[0] == len(rows)
