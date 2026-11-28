import numpy as np

from neon_desk.config import GATE_ORDER, CostModel, GateThresholds
from neon_desk.gates import evaluate_strategy
from neon_desk.signals import build_positions


def _regime_prices(n=2200, regime=30, drift=0.0035, vol=0.0025, seed=3):
    rng = np.random.default_rng(seed)
    close = np.empty(n)
    close[0] = 100.0
    sign = 1.0
    for i in range(1, n):
        if i % regime == 0:
            sign *= -1.0
        shock = float(np.clip(rng.normal(sign * drift, vol), -0.2, 0.2))
        close[i] = close[i - 1] * (1.0 + shock)
    return close


def test_clean_regime_passes_every_gate_when_nothing_else_was_tried():
    close = _regime_prices()
    positions, warmup = build_positions("momentum", close, {"lookback": 8, "threshold": 0.0})
    evaluation = evaluate_strategy(
        close,
        positions,
        warmup=warmup,
        thresholds=GateThresholds(),
        costs=CostModel(),
        n_trials=1,
    )
    assert evaluation.passed, evaluation.summary()
    assert evaluation.failed_gate is None
    assert [check.id for check in evaluation.checks] == list(GATE_ORDER)


def test_too_few_trades_fails_its_own_gate():
    close = np.linspace(100.0, 140.0, 400)
    positions = np.ones_like(close)
    evaluation = evaluate_strategy(
        close,
        positions,
        warmup=1,
        thresholds=GateThresholds(),
        costs=CostModel(),
        n_trials=1,
    )
    check = next(item for item in evaluation.checks if item.id == "min_trades")
    assert evaluation.trades == 1
    assert check.passed is False


def test_deep_drawdown_is_flagged():
    close = np.linspace(100.0, 40.0, 500)
    positions = np.ones_like(close)
    evaluation = evaluate_strategy(
        close,
        positions,
        warmup=1,
        thresholds=GateThresholds(),
        costs=CostModel(0, 0),
        n_trials=1,
    )
    check = next(item for item in evaluation.checks if item.id == "max_drawdown")
    assert check.value > 0.30
    assert check.passed is False


def test_out_of_sample_reversal_fails_the_oos_gate():
    close = np.empty(1000)
    close[0] = 100.0
    for i in range(1, 1000):
        drift = 0.002 if i < 700 else -0.004
        close[i] = close[i - 1] * (1.0 + drift)
    positions = np.ones_like(close)
    evaluation = evaluate_strategy(
        close,
        positions,
        warmup=1,
        thresholds=GateThresholds(),
        costs=CostModel(0, 0),
        n_trials=1,
    )
    check = next(item for item in evaluation.checks if item.id == "oos_sharpe")
    assert check.value < 0
    assert check.passed is False


def test_round_trip_that_cannot_pay_double_costs():
    n_bars = 2400
    gap = 10
    close = np.full(n_bars, 100.0)
    price = 100.0
    positions = np.zeros(n_bars)
    for i in range(1, n_bars):
        if i % gap == 0:
            price *= 1.003
            positions[i - 1] = 1.0
        close[i] = price
    evaluation = evaluate_strategy(
        close,
        positions,
        warmup=0,
        thresholds=GateThresholds(),
        costs=CostModel(5, 5),
        n_trials=1,
    )
    oos = next(item for item in evaluation.checks if item.id == "oos_sharpe")
    stress = next(item for item in evaluation.checks if item.id == "cost_stress")
    assert oos.value > 0
    assert stress.value < 0
    assert stress.passed is False
    assert evaluation.trades >= 20


def test_large_trial_count_fails_the_deflated_sharpe_gate():
    rng = np.random.default_rng(9)
    shocks = rng.normal(0.0008, 0.01, 900)
    close = 100.0 * np.cumprod(np.r_[1.0, 1.0 + shocks])
    positions = np.ones_like(close)
    single = evaluate_strategy(
        close,
        positions,
        warmup=1,
        thresholds=GateThresholds(),
        costs=CostModel(0, 0),
        n_trials=1,
    )
    crowded = evaluate_strategy(
        close,
        positions,
        warmup=1,
        thresholds=GateThresholds(),
        costs=CostModel(0, 0),
        n_trials=100_000,
    )
    assert crowded.deflated_sharpe < single.deflated_sharpe
    check = next(item for item in crowded.checks if item.id == "deflated_sharpe")
    assert check.value < 0.95
    assert check.passed is False
