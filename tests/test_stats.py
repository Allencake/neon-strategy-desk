import math

import numpy as np

from neon_desk.stats import (
    annualized_sharpe,
    deflated_sharpe_probability,
    expected_maximum_sharpe,
    max_drawdown,
    norm_cdf,
    norm_ppf,
    sharpe_moments,
    walk_forward,
)


def test_norm_ppf_matches_known_quantiles():
    assert abs(norm_ppf(0.5)) < 1e-9
    assert abs(norm_ppf(0.975) - 1.95996398454) < 1e-6
    assert abs(norm_ppf(0.95) - 1.64485362695) < 1e-6
    assert abs(norm_cdf(norm_ppf(0.99)) - 0.99) < 1e-6


def test_annualized_sharpe_and_zero_volatility():
    assert annualized_sharpe(np.full(20, 0.01), 252) > 100
    assert annualized_sharpe(np.full(20, -0.01), 252) < 0
    assert annualized_sharpe(np.zeros(20), 252) == 0.0
    noisy = np.array([0.01, -0.01, 0.02, 0.0])
    assert annualized_sharpe(noisy, 252) != 0.0


def test_max_drawdown_is_peak_to_trough():
    equity = np.array([1.0, 1.2, 0.9, 1.1])
    assert math.isclose(max_drawdown(equity), 1 - 0.9 / 1.2)


def test_walk_forward_counts_positive_windows():
    returns = np.concatenate(
        [
            np.full(20, 0.01) + np.linspace(-0.002, 0.002, 20),
            np.full(20, -0.01) + np.linspace(-0.001, 0.001, 20),
            np.full(20, 0.008) + np.linspace(-0.001, 0.001, 20),
        ]
    )
    report = walk_forward(returns, folds=3, periods_per_year=252)
    assert report["positive_frac"] == 2 / 3
    assert report["worst"] < 0


def test_normal_moments_sit_near_a_gaussian():
    returns = np.random.default_rng(2).normal(0.0, 0.01, 8000)
    moments = sharpe_moments(returns)
    assert moments is not None
    assert abs(moments["skew"]) < 0.15
    assert abs(moments["kurt"] - 3.0) < 0.25


def test_more_trials_lower_the_deflated_sharpe():
    returns = np.random.default_rng(4).normal(0.001, 0.01, 600)
    single = deflated_sharpe_probability(returns, 1)
    handful = deflated_sharpe_probability(returns, 30)
    many = deflated_sharpe_probability(returns, 20_000)
    assert single > handful > many
    assert single > 0.95
    assert many < 0.95
    assert expected_maximum_sharpe(0.02, 1) == 0.0


def test_negative_mean_is_not_significant():
    returns = np.random.default_rng(1).normal(-0.001, 0.01, 500)
    assert deflated_sharpe_probability(returns, 1) < 0.5


def test_too_few_returns_cannot_claim_significance():
    assert deflated_sharpe_probability(np.array([0.01, 0.02]), 1) == 0.0
