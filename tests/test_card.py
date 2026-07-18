from datetime import date

from digest_bot.card import render_adaptive_card
from digest_bot.digest import Digest, Metric

SAMPLE_DIGEST = Digest(
    date=date(2026, 7, 17),
    metrics=[
        Metric("shipped_count", "Shipments shipped", 42, ["SHP-000001", "SHP-000002"]),
        Metric("delivered_count", "Shipments delivered", 30, ["SHP-000001"]),
        Metric("exception_count", "Exceptions raised", 0, []),
        Metric("avg_fulfillment_hours", "Avg. fulfillment time (hrs)", 6.5, ["SHP-000001"]),
    ],
)


def test_render_adaptive_card_has_the_expected_envelope():
    card = render_adaptive_card(SAMPLE_DIGEST)

    assert card["type"] == "AdaptiveCard"
    assert card["version"]
    assert "$schema" in card


def test_render_adaptive_card_header_names_the_date():
    card = render_adaptive_card(SAMPLE_DIGEST)

    header = card["body"][0]
    assert header["type"] == "TextBlock"
    assert "2026-07-17" in header["text"]


def test_render_adaptive_card_fact_set_matches_every_metric():
    card = render_adaptive_card(SAMPLE_DIGEST)

    fact_set = next(block for block in card["body"] if block["type"] == "FactSet")
    facts = {fact["title"]: fact["value"] for fact in fact_set["facts"]}

    assert facts["Shipments shipped"] == "42"
    assert facts["Shipments delivered"] == "30"
    assert facts["Exceptions raised"] == "0"
    assert facts["Avg. fulfillment time (hrs)"] == "6.5"


def test_render_adaptive_card_renders_none_value_as_not_available():
    digest = Digest(
        date=date(2026, 7, 17),
        metrics=[Metric("avg_fulfillment_hours", "Avg. fulfillment time (hrs)", None, [])],
    )

    card = render_adaptive_card(digest)

    fact_set = next(block for block in card["body"] if block["type"] == "FactSet")
    assert fact_set["facts"][0]["value"] == "n/a"
