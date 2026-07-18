"""CLI entrypoint: build and send (or preview) one day's digest.

Usage:
    python send_digest.py                      # yesterday, sent to the webhook
    python send_digest.py --date 2026-07-01     # replay/backfill a past day
    python send_digest.py --dry-run             # print the card instead of sending

Today's date is always rejected (see digest_bot/settle.py) - there is no
"today" flag, by design.
"""

import argparse
import json
import logging
import os
import sys
from datetime import date, timedelta

import psycopg
from dotenv import load_dotenv

from digest_bot.card import render_adaptive_card
from digest_bot.digest import build_digest
from digest_bot.settle import UnsettledDateError
from digest_bot.webhook import WebhookDeliveryError, send_card

logger = logging.getLogger("send_digest")

DEFAULT_DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/warehouse"
DEFAULT_WEBHOOK_URL = "http://localhost:8100/webhook"


def _today() -> date:
    return date.today()


def main(argv: list[str] | None = None) -> int:
    load_dotenv()

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, default=None, help="past date to (re)send")
    parser.add_argument("--dry-run", action="store_true", help="print the card instead of sending it")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    today = _today()
    for_date = args.date or (today - timedelta(days=1))

    database_url = os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)
    conn = psycopg.connect(database_url)
    try:
        digest = build_digest(conn, for_date, today=today)
    except UnsettledDateError as exc:
        logger.error("cannot build digest: %s", exc)
        return 1
    finally:
        conn.close()

    card = render_adaptive_card(digest)

    if args.dry_run:
        print(json.dumps(card, indent=2))
        return 0

    webhook_url = os.environ.get("CHAT_WEBHOOK_URL", DEFAULT_WEBHOOK_URL)
    try:
        send_card(webhook_url, card)
    except WebhookDeliveryError as exc:
        logger.error("cannot send digest: %s", exc)
        return 1

    logger.info("sent digest for %s (%d metrics)", for_date.isoformat(), len(digest.metrics))
    return 0


if __name__ == "__main__":
    sys.exit(main())
