from datetime import date, datetime, timezone

import pytest

from digest_bot.digest import build_digest
from digest_bot.settle import UnsettledDateError

TODAY = date(2026, 7, 18)
YESTERDAY = date(2026, 7, 17)


def _insert(conn, **row):
    defaults = {
        "carrier": "UPS",
        "status": "shipped",
        "ship_date": None,
        "delivered_date": None,
        "created_at": datetime(2026, 7, 17, 8, 0, tzinfo=timezone.utc),
        "shipped_at": None,
        "updated_at": datetime(2026, 7, 17, 8, 0, tzinfo=timezone.utc),
    }
    defaults.update(row)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO shipments (
                shipment_id, carrier, status, ship_date, delivered_date,
                created_at, shipped_at, updated_at
            ) VALUES (%(shipment_id)s, %(carrier)s, %(status)s, %(ship_date)s,
                %(delivered_date)s, %(created_at)s, %(shipped_at)s, %(updated_at)s)
            """,
            defaults,
        )
    conn.commit()


def _metric(digest, name):
    return next(m for m in digest.metrics if m.name == name)


def test_build_digest_rejects_unsettled_date(pg_conn):
    with pytest.raises(UnsettledDateError):
        build_digest(pg_conn, TODAY, today=TODAY)


def test_build_digest_counts_shipped_and_traces_record_ids(pg_conn):
    _insert(
        pg_conn,
        shipment_id="SHP-000001",
        ship_date=YESTERDAY,
        created_at=datetime(2026, 7, 17, 8, 0, tzinfo=timezone.utc),
        shipped_at=datetime(2026, 7, 17, 14, 0, tzinfo=timezone.utc),
    )
    _insert(
        pg_conn,
        shipment_id="SHP-000002",
        ship_date=YESTERDAY,
        created_at=datetime(2026, 7, 17, 9, 0, tzinfo=timezone.utc),
        shipped_at=datetime(2026, 7, 17, 15, 0, tzinfo=timezone.utc),
    )
    _insert(pg_conn, shipment_id="SHP-000003", ship_date=date(2026, 7, 16))

    digest = build_digest(pg_conn, YESTERDAY, today=TODAY)

    shipped = _metric(digest, "shipped_count")
    assert shipped.value == 2
    assert sorted(shipped.record_ids) == ["SHP-000001", "SHP-000002"]


def test_build_digest_counts_delivered(pg_conn):
    _insert(pg_conn, shipment_id="SHP-000001", status="delivered", delivered_date=YESTERDAY)
    _insert(pg_conn, shipment_id="SHP-000002", status="shipped", delivered_date=None)

    digest = build_digest(pg_conn, YESTERDAY, today=TODAY)

    delivered = _metric(digest, "delivered_count")
    assert delivered.value == 1
    assert delivered.record_ids == ["SHP-000001"]


def test_build_digest_counts_exceptions_raised_that_day(pg_conn):
    _insert(
        pg_conn,
        shipment_id="SHP-000001",
        status="exception",
        updated_at=datetime(2026, 7, 17, 20, 0, tzinfo=timezone.utc),
    )
    _insert(
        pg_conn,
        shipment_id="SHP-000002",
        status="exception",
        updated_at=datetime(2026, 7, 16, 20, 0, tzinfo=timezone.utc),
    )

    digest = build_digest(pg_conn, YESTERDAY, today=TODAY)

    exceptions = _metric(digest, "exception_count")
    assert exceptions.value == 1
    assert exceptions.record_ids == ["SHP-000001"]


def test_build_digest_computes_avg_fulfillment_hours(pg_conn):
    _insert(
        pg_conn,
        shipment_id="SHP-000001",
        ship_date=YESTERDAY,
        created_at=datetime(2026, 7, 17, 8, 0, tzinfo=timezone.utc),
        shipped_at=datetime(2026, 7, 17, 12, 0, tzinfo=timezone.utc),  # 4h
    )
    _insert(
        pg_conn,
        shipment_id="SHP-000002",
        ship_date=YESTERDAY,
        created_at=datetime(2026, 7, 17, 8, 0, tzinfo=timezone.utc),
        shipped_at=datetime(2026, 7, 17, 16, 0, tzinfo=timezone.utc),  # 8h
    )

    digest = build_digest(pg_conn, YESTERDAY, today=TODAY)

    avg = _metric(digest, "avg_fulfillment_hours")
    assert avg.value == 6.0
    assert sorted(avg.record_ids) == ["SHP-000001", "SHP-000002"]


def test_build_digest_avg_fulfillment_excludes_shipments_not_yet_shipped(pg_conn):
    _insert(
        pg_conn,
        shipment_id="SHP-000001",
        ship_date=YESTERDAY,
        created_at=datetime(2026, 7, 17, 8, 0, tzinfo=timezone.utc),
        shipped_at=datetime(2026, 7, 17, 12, 0, tzinfo=timezone.utc),  # 4h
    )
    _insert(
        pg_conn,
        shipment_id="SHP-000002",
        status="created",
        ship_date=None,
        created_at=datetime(2026, 7, 17, 8, 0, tzinfo=timezone.utc),
        shipped_at=None,
    )

    digest = build_digest(pg_conn, YESTERDAY, today=TODAY)

    avg = _metric(digest, "avg_fulfillment_hours")
    assert avg.value == 4.0
    assert avg.record_ids == ["SHP-000001"]


def test_build_digest_avg_fulfillment_is_none_when_nothing_shipped(pg_conn):
    digest = build_digest(pg_conn, YESTERDAY, today=TODAY)

    avg = _metric(digest, "avg_fulfillment_hours")
    assert avg.value is None
    assert avg.record_ids == []


def test_build_digest_zero_activity_day_reports_zeros_not_errors(pg_conn):
    digest = build_digest(pg_conn, YESTERDAY, today=TODAY)

    assert _metric(digest, "shipped_count").value == 0
    assert _metric(digest, "delivered_count").value == 0
    assert _metric(digest, "exception_count").value == 0
