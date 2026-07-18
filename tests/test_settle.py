from datetime import date

import pytest

from digest_bot.settle import UnsettledDateError, assert_settled


def test_assert_settled_allows_a_past_date():
    assert_settled(date(2026, 7, 17), today=date(2026, 7, 18))


def test_assert_settled_rejects_today():
    with pytest.raises(UnsettledDateError):
        assert_settled(date(2026, 7, 18), today=date(2026, 7, 18))


def test_assert_settled_rejects_a_future_date():
    with pytest.raises(UnsettledDateError):
        assert_settled(date(2026, 7, 19), today=date(2026, 7, 18))


def test_assert_settled_error_message_names_the_date():
    with pytest.raises(UnsettledDateError, match="2026-07-18"):
        assert_settled(date(2026, 7, 18), today=date(2026, 7, 18))
