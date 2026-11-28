import numpy as np

from neon_desk.backtest import run_backtest
from neon_desk.config import CostModel
from neon_desk.signals import build_positions


def test_fill_is_the_next_bar_and_costs_hit_both_sides():
    close = np.array([100.0, 110.0, 121.0])
    positions = np.array([1.0, 0.0, 0.0])
    free = run_backtest(close, positions, CostModel(0, 0))
    assert np.isclose(free.net_returns[1], 0.10)
    assert np.isclose(free.net_returns[2], 0.0)
    assert free.trades == 1
    paid = run_backtest(close, positions, CostModel(5, 5))
    assert np.isclose(paid.net_returns[1], 0.099)
    assert np.isclose(paid.net_returns[2], -0.001)
    assert paid.equity[-1] < free.equity[-1]


def test_flat_book_is_immune_to_fees():
    close = np.linspace(100, 130, 30)
    positions = np.zeros_like(close)
    free = run_backtest(close, positions, CostModel(0, 0))
    costly = run_backtest(close, positions, CostModel(50, 50))
    assert np.allclose(free.equity, costly.equity)
    assert costly.trades == 0


def test_last_bar_signal_never_trades():
    close = np.array([100.0, 101.0, 102.0, 103.0])
    positions = np.array([0.0, 0.0, 0.0, 1.0])
    result = run_backtest(close, positions, CostModel(10, 10))
    assert result.trades == 0
    assert np.allclose(result.net_returns, 0.0)


def test_long_only_removes_shorts():
    close = np.array([100.0, 90.0, 80.0, 70.0, 60.0])
    positions = np.full(close.shape, -1.0)
    short = run_backtest(close, positions, CostModel(0, 0))
    capped = run_backtest(close, positions, CostModel(0, 0), long_only=True)
    assert short.equity[-1] > 1.0
    assert capped.trades == 0
    assert np.allclose(capped.net_returns, 0.0)


def test_signal_does_not_read_the_future_close():
    rng = np.random.default_rng(5)
    shocks = np.clip(rng.normal(0.0004, 0.01, 280), -0.2, 0.2)
    close = 100.0 * np.cumprod(np.r_[1.0, 1.0 + shocks])
    positions, _ = build_positions("momentum", close, {"lookback": 12, "threshold": 0.0})
    later = close.copy()
    later[-1] *= 1.7
    moved, _ = build_positions("momentum", later, {"lookback": 12, "threshold": 0.0})
    assert np.array_equal(positions[:-1], moved[:-1])
    base = run_backtest(close, positions, CostModel())
    changed = run_backtest(later, moved, CostModel())
    assert np.allclose(base.net_returns[:-1], changed.net_returns[:-1])
