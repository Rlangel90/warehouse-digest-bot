"""Renders a Digest as a Microsoft Adaptive Card (adaptivecards.io schema) -
the same JSON format Teams and other Bot Framework channels render natively.
"""

from digest_bot.digest import Digest


def _format_value(value: float | int | None) -> str:
    if value is None:
        return "n/a"
    return str(value)


def render_adaptive_card(digest: Digest) -> dict:
    return {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.5",
        "body": [
            {
                "type": "TextBlock",
                "text": f"Daily Warehouse Digest — {digest.date.isoformat()}",
                "weight": "Bolder",
                "size": "Medium",
            },
            {
                "type": "FactSet",
                "facts": [
                    {"title": metric.label, "value": _format_value(metric.value)}
                    for metric in digest.metrics
                ],
            },
        ],
    }
