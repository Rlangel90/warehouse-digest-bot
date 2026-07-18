import pytest
import requests

from digest_bot.webhook import WebhookDeliveryError, send_card

WEBHOOK_URL = "http://mock-chat.test/webhook"
CARD = {"type": "AdaptiveCard", "body": []}


def test_send_card_posts_the_teams_incoming_webhook_envelope(requests_mock):
    requests_mock.post(WEBHOOK_URL, json={"ok": True})

    send_card(WEBHOOK_URL, CARD)

    sent = requests_mock.last_request.json()
    assert sent["type"] == "message"
    assert sent["attachments"][0]["contentType"] == "application/vnd.microsoft.card.adaptive"
    assert sent["attachments"][0]["content"] == CARD


def test_send_card_raises_on_http_error(requests_mock):
    requests_mock.post(WEBHOOK_URL, status_code=500)

    with pytest.raises(WebhookDeliveryError):
        send_card(WEBHOOK_URL, CARD)


def test_send_card_raises_on_connection_error(requests_mock):
    requests_mock.post(WEBHOOK_URL, exc=requests.exceptions.ConnectionError)

    with pytest.raises(WebhookDeliveryError):
        send_card(WEBHOOK_URL, CARD)
