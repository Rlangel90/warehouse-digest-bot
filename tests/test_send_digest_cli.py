import json
from datetime import date

import send_digest
from digest_bot.digest import Digest, Metric
from digest_bot.settle import UnsettledDateError
from digest_bot.webhook import WebhookDeliveryError

SAMPLE_DIGEST = Digest(date=date(2026, 7, 17), metrics=[Metric("shipped_count", "Shipments shipped", 5, [])])
SAMPLE_CARD = {"type": "AdaptiveCard", "body": []}


class _FakeConn:
    def close(self):
        pass


def _patch_common(monkeypatch, captured, build_digest_impl=None, send_card_impl=None):
    monkeypatch.setattr(send_digest.psycopg, "connect", lambda database_url: _FakeConn())
    monkeypatch.setattr(send_digest, "_today", lambda: date(2026, 7, 18))

    def default_build_digest(conn, for_date, today):
        captured["for_date"] = for_date
        return SAMPLE_DIGEST

    monkeypatch.setattr(send_digest, "build_digest", build_digest_impl or default_build_digest)
    monkeypatch.setattr(send_digest, "render_adaptive_card", lambda digest: SAMPLE_CARD)

    def default_send_card(webhook_url, card):
        captured["sent"] = (webhook_url, card)

    monkeypatch.setattr(send_digest, "send_card", send_card_impl or default_send_card)


def test_main_defaults_to_yesterday(monkeypatch):
    captured = {}
    _patch_common(monkeypatch, captured)

    exit_code = send_digest.main([])

    assert exit_code == 0
    assert captured["for_date"] == date(2026, 7, 17)
    assert captured["sent"][1] == SAMPLE_CARD


def test_main_honors_explicit_date_override_for_backfill(monkeypatch):
    captured = {}
    _patch_common(monkeypatch, captured)

    send_digest.main(["--date", "2026-07-01"])

    assert captured["for_date"] == date(2026, 7, 1)


def test_main_dry_run_prints_card_and_skips_webhook(monkeypatch, capsys):
    captured = {}
    _patch_common(monkeypatch, captured)

    exit_code = send_digest.main(["--dry-run"])

    assert exit_code == 0
    assert "sent" not in captured
    printed = json.loads(capsys.readouterr().out)
    assert printed == SAMPLE_CARD


def test_main_returns_one_when_date_is_unsettled(monkeypatch):
    captured = {}

    def broken_build_digest(conn, for_date, today):
        raise UnsettledDateError("not settled")

    _patch_common(monkeypatch, captured, build_digest_impl=broken_build_digest)

    exit_code = send_digest.main(["--date", "2026-07-18"])

    assert exit_code == 1
    assert "sent" not in captured


def test_main_returns_one_on_webhook_delivery_failure(monkeypatch):
    captured = {}

    def broken_send_card(webhook_url, card):
        raise WebhookDeliveryError("down")

    _patch_common(monkeypatch, captured, send_card_impl=broken_send_card)

    exit_code = send_digest.main([])

    assert exit_code == 1
