"""Delivers a rendered card to a chat platform's incoming webhook, using the
standard Teams/Bot Framework envelope for an Adaptive Card attachment.
"""

import requests


class WebhookDeliveryError(RuntimeError):
    """Raised when the chat webhook can't be reached or rejects the card."""


def send_card(webhook_url: str, card: dict, timeout: int = 10) -> None:
    payload = {
        "type": "message",
        "attachments": [
            {"contentType": "application/vnd.microsoft.card.adaptive", "content": card}
        ],
    }
    try:
        response = requests.post(webhook_url, json=payload, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise WebhookDeliveryError(f"failed to deliver digest card: {exc}") from exc
