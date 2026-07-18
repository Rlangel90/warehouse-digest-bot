"""Seed a synthetic shipment history into the warehouse for local demos and
manual testing. Deterministic for a given --seed. All data is invented: no
real shipment ever existed with these identifiers.

Usage:
    python scripts/seed_warehouse.py --seed 42 --days 30
"""

import argparse
import os
import random
from datetime import date, datetime, time, timedelta, timezone

import psycopg

STATUSES = ["created", "picked", "packed", "shipped", "in_transit", "delivered", "exception"]
STATUS_WEIGHTS = [0.05, 0.05, 0.05, 0.1, 0.15, 0.55, 0.05]
SHIPPED_STATUSES = {"shipped", "in_transit", "delivered"}
CARRIERS = ["UPS", "FedEx", "USPS", "DHL"]

DEFAULT_DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/warehouse"

SCHEMA = """
CREATE TABLE IF NOT EXISTS shipments (
    shipment_id TEXT PRIMARY KEY,
    carrier TEXT NOT NULL,
    status TEXT NOT NULL,
    ship_date DATE,
    delivered_date DATE,
    created_at TIMESTAMPTZ NOT NULL,
    shipped_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL
)
"""


def generate(seed: int, days: int, reference_today: date) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    counter = 1

    for day_offset in range(days, 0, -1):
        day = reference_today - timedelta(days=day_offset)
        for _ in range(rng.randint(5, 15)):
            shipment_id = f"SHP-{counter:06d}"
            counter += 1
            status = rng.choices(STATUSES, weights=STATUS_WEIGHTS, k=1)[0]
            created_at = datetime.combine(day, time(8, 0), tzinfo=timezone.utc) + timedelta(
                minutes=rng.randint(0, 300)
            )

            shipped_at = None
            if status in SHIPPED_STATUSES:
                shipped_at = created_at + timedelta(hours=rng.randint(1, 30))

            ship_date = shipped_at.date() if shipped_at else None
            delivered_date = ship_date if status == "delivered" else None
            updated_at = shipped_at if shipped_at else created_at + timedelta(hours=rng.randint(1, 20))

            rows.append(
                {
                    "shipment_id": shipment_id,
                    "carrier": rng.choice(CARRIERS),
                    "status": status,
                    "ship_date": ship_date,
                    "delivered_date": delivered_date,
                    "created_at": created_at,
                    "shipped_at": shipped_at,
                    "updated_at": updated_at,
                }
            )

    return rows


def seed(conn: psycopg.Connection, rows: list[dict]) -> int:
    with conn.cursor() as cur:
        cur.execute(SCHEMA)
        for row in rows:
            cur.execute(
                """
                INSERT INTO shipments (
                    shipment_id, carrier, status, ship_date, delivered_date,
                    created_at, shipped_at, updated_at
                ) VALUES (%(shipment_id)s, %(carrier)s, %(status)s, %(ship_date)s,
                    %(delivered_date)s, %(created_at)s, %(shipped_at)s, %(updated_at)s)
                ON CONFLICT (shipment_id) DO NOTHING
                """,
                row,
            )
    conn.commit()
    return len(rows)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--database-url", default=None)
    args = parser.parse_args(argv)

    database_url = args.database_url or os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)
    rows = generate(args.seed, args.days, reference_today=date.today())

    conn = psycopg.connect(database_url)
    try:
        inserted = seed(conn, rows)
    finally:
        conn.close()

    print(f"seeded {inserted} shipments into {database_url}")


if __name__ == "__main__":
    main()
