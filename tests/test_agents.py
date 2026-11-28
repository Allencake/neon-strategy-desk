from dataclasses import replace

import numpy as np

from neon_desk.agents import (
    AGENTS,
    _fitness,
    breed,
    mutate_genome,
    random_genome,
)
from neon_desk.config import GATE_ORDER, CostModel, GateThresholds
from neon_desk.data import business_calendar, demo_universe
from neon_desk.gates import split_index
from neon_desk.signals import build_positions, seasonality_positions, validate_params


def test_catalog_is_the_seven_named_agents():
    assert [agent.id for agent in AGENTS] == [
        "momentum_hunter",
        "mean_reversion_sniper",
        "volatility_breakout",
        "fair_value_arb",
        "regime_switcher",
        "seasonality_miner",
        "evolver",
    ]
    assert [agent.name for agent in AGENTS] == [
        "动量猎手",
        "均值回归狙击",
        "波动率突破",
        "公允价值套利",
        "状态切换",
        "季节性挖掘",
        "自我进化",
    ]
    assert [agent.english for agent in AGENTS] == [
        "momentum hunter",
        "mean reversion sniper",
        "volatility breakout",
        "fair value arb",
        "regime switcher",
        "seasonality miner",
        "evolver",
    ]


def test_model_payload_cannot_inject_a_position_series():
    cleaned = validate_params(
        "momentum",
        {"lookback": 20, "threshold": 0.01, "positions": [1, 1, 1], "code": "drop-me"},
    )
    assert cleaned == {"lookback": 20, "threshold": 0.01}


def test_mutation_stays_inside_bounds_and_can_change_the_rule():
    rng = np.random.default_rng(4)
    parent = validate_params(
        "evolver",
        {"style": "momentum", "lookback": 20, "entry": 0.01, "exit": 0.0, "hold": 2},
    )
    saw_style_flip = False
    saw_other_change = False
    for _ in range(80):
        child = mutate_genome(parent, rng)
        validate_params("evolver", child)
        if child["style"] != parent["style"]:
            saw_style_flip = True
        if child != parent:
            saw_other_change = True
    assert saw_style_flip
    assert saw_other_change
    validate_params("evolver", random_genome(np.random.default_rng(8)))


def test_breeding_keeps_the_in_sample_winner():
    population = [
        validate_params("evolver", {"style": "momentum", "lookback": 20, "entry": 0.0, "exit": 0.0, "hold": 1}),
        validate_params("evolver", {"style": "reversion", "lookback": 16, "entry": 1.4, "exit": 0.3, "hold": 2}),
        validate_params("evolver", {"style": "momentum", "lookback": 30, "entry": 0.02, "exit": 0.0, "hold": 4}),
    ]
    from neon_desk.agents import _key

    scores = {_key(population[0]): 0.2, _key(population[1]): 1.4, _key(population[2]): 0.5}
    children = breed(population, scores, np.random.default_rng(1))
    assert children[0] == population[1]
    assert len(children) == 3


def test_evolver_fitness_ignores_prices_after_the_split():
    market = demo_universe(seed=3, n_bars=480)[0]
    is_end = split_index(len(market.close), 0.7)
    genome = {"style": "momentum", "lookback": 20, "entry": 0.0, "exit": 0.0, "hold": 1}
    costs = CostModel()
    before = _fitness(market, genome, is_end, costs, 252)
    shocked = market.close.copy()
    shocked[is_end:] = shocked[is_end:] * np.linspace(1.0, 0.35, shocked.size - is_end)
    after = _fitness(replace(market, close=shocked), genome, is_end, costs, 252)
    assert before == after


def test_seasonality_map_is_fit_on_the_in_sample_only():
    _, weekdays = business_calendar(800)
    is_end = 560
    returns = np.zeros(800)
    for i in range(1, 800):
        if int(weekdays[i]) == 0 and i >= is_end:
            returns[i] = 0.03
    close = 100.0 * np.cumprod(1.0 + returns)
    positions, _ = seasonality_positions(close, weekdays, is_end, min_tstat=1.0)
    monday_holds = [positions[i - 1] for i in range(1, 800) if int(weekdays[i]) == 0]
    assert monday_holds
    assert set(monday_holds) == {0.0}

    planted = np.zeros(800)
    for i in range(1, 800):
        if int(weekdays[i]) == 0:
            planted[i] = -0.01 if i < is_end else 0.04
    planted_close = 100.0 * np.cumprod(1.0 + planted)
    planted_pos, _ = seasonality_positions(planted_close, weekdays, is_end, min_tstat=1.0)
    assert all(planted_pos[i - 1] == -1.0 for i in range(1, 799) if int(weekdays[i]) == 0)

    scrambled = planted_close.copy()
    scrambled[is_end:] *= np.linspace(1.0, 0.5, scrambled.size - is_end)
    unchanged, _ = build_positions(
        "seasonality",
        scrambled,
        {"min_tstat": 1.0},
        weekdays=weekdays,
        is_end=is_end,
    )
    original, _ = build_positions(
        "seasonality",
        planted_close,
        {"min_tstat": 1.0},
        weekdays=weekdays,
        is_end=is_end,
    )
    assert np.array_equal(original, unchanged)


def test_default_thresholds_are_the_seven_documented_gates():
    thresholds = GateThresholds()
    assert thresholds.min_trades == 20
    assert thresholds.cost_multiple == 2.0
    assert thresholds.min_deflated_sharpe == 0.95
    assert list(GATE_ORDER) == [
        "min_trades",
        "is_sharpe",
        "oos_sharpe",
        "max_drawdown",
        "walk_forward",
        "cost_stress",
        "deflated_sharpe",
    ]
