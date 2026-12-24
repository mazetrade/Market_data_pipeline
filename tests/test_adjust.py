"""Tests for market_data.adjust, on the hand-checked examples of step 1."""
import pandas as pd
import pytest

from market_data.adjust import add_adjusted_close


def make_clean(closes: list[float], dividends: list[float]) -> pd.DataFrame:
    """Build a small clean table: only the columns the adjustment needs."""
    return pd.DataFrame(
        {"close": closes, "dividend": dividends, "capital_gain": 0.0},
        index=pd.date_range("2024-06-17", periods=len(closes), freq="B"),
    )


def test_single_dividend_matches_step_1_example():
    # Action 1.3: close of 100 the day before, dividend of 1 -> factor 0.99 before the ex-date
    data = add_adjusted_close(make_clean([99.0, 99.8, 100.0, 99.5, 100.0], [0, 0, 0, 1.0, 0]))
    assert data["adj_factor"].tolist() == pytest.approx([0.99, 0.99, 0.99, 1.0, 1.0])


def test_factors_stack_up():
    data = add_adjusted_close(make_clean([100.0, 100, 98, 100, 100, 95], [0, 0, 2, 0, 0, 5]))
    assert data["adj_factor"].iloc[0] == pytest.approx(0.98 * 0.95)  # before both dividends
    assert data["adj_factor"].iloc[3] == pytest.approx(0.95)         # between the two
    assert data["adj_factor"].iloc[-1] == 1.0                        # after both


def test_no_dividend_means_no_adjustment():
    data = add_adjusted_close(make_clean([10.0, 11.0, 12.0], [0, 0, 0]))
    assert (data["close_adj"] == data["close"]).all()


def test_input_table_is_not_modified():
    original = make_clean([100.0, 99.0], [0, 1.0])
    add_adjusted_close(original)
    assert "close_adj" not in original.columns