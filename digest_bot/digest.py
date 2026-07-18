"""Builds a Digest for a settled day: every metric carries the shipment_ids
that back it, so any number in the resulting card can be traced back to the
exact records that produced it.
"""

from dataclasses import dataclass
from datetime import date, datetime, timezone

import psycopg
from psycopg.rows import dict_row

from digest_bot.settle import assert_settled


@dataclass
class Metric:
    name: str
    label: str
    value: float | int | None
    record_ids: list[str]


@dataclass
class Digest:
    date: date
    metrics: list[Metric]


def _fetch(conn: psycopg.Connection, query: str, params: tuple) -> list[dict]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(query, params)
        return cur.fetchall()


def build_digest(conn: psycopg.Connection, for_date: date, today: date | None = None) -> Digest:
    today = today or datetime.now(timezone.utc).date()
    assert_settled(for_date, today)

    shipped = _fetch(
        conn,
        "SELECT shipment_id, created_at, shipped_at FROM shipments WHERE ship_date = %s",
        (for_date,),
    )
    delivered = _fetch(
        conn, "SELECT shipment_id FROM shipments WHERE delivered_date = %s", (for_date,)
    )
    exceptions = _fetch(
        conn,
        "SELECT shipment_id FROM shipments WHERE status = 'exception' AND updated_at::date = %s",
        (for_date,),
    )

    fulfilled = [row for row in shipped if row["shipped_at"] is not None]
    fulfillment_hours = [
        (row["shipped_at"] - row["created_at"]).total_seconds() / 3600 for row in fulfilled
    ]
    avg_hours = round(sum(fulfillment_hours) / len(fulfillment_hours), 2) if fulfillment_hours else None

    metrics = [
        Metric("shipped_count", "Shipments shipped", len(shipped), [r["shipment_id"] for r in shipped]),
        Metric(
            "delivered_count",
            "Shipments delivered",
            len(delivered),
            [r["shipment_id"] for r in delivered],
        ),
        Metric(
            "exception_count",
            "Exceptions raised",
            len(exceptions),
            [r["shipment_id"] for r in exceptions],
        ),
        Metric(
            "avg_fulfillment_hours",
            "Avg. fulfillment time (hrs)",
            avg_hours,
            [r["shipment_id"] for r in fulfilled],
        ),
    ]
    return Digest(date=for_date, metrics=metrics)
