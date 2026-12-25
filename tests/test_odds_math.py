import pytest

from odds_math import (
    decimal_to_implied_prob,
    expected_value,
    implied_prob_to_decimal,
    kelly_fraction,
    summarize_odds,
)


def test_decimal_and_implied_roundtrip():
    assert decimal_to_implied_prob(2.0) == pytest.approx(0.5)
    assert implied_prob_to_decimal(0.25) == pytest.approx(4.0)


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        decimal_to_implied_prob(1.0)
    with pytest.raises(ValueError):
        implied_prob_to_decimal(0.0)


def test_expected_value_and_kelly():
    assert expected_value(100, 2.5, 0.5) == pytest.approx(25.0)
    assert kelly_fraction(2.0, 0.6) == pytest.approx(0.2)
    assert kelly_fraction(2.0, 0.3) == 0.0


def test_summarize_odds():
    s = summarize_odds(2.5, 0.5)
    assert s.implied_prob == pytest.approx(0.4)
    assert s.fair_odds == pytest.approx(2.0)
    assert s.edge == pytest.approx(0.1)
