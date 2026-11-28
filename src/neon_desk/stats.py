"""Sharpe, drawdown, and the deflated Sharpe probability.

The deflated Sharpe follows Bailey and López de Prado, "The Deflated Sharpe
Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality"
(Journal of Portfolio Management, 2014). Sharpe ratios inside that formula are
per period, not annualized. N is the number of configurations actually tested.
"""

from __future__ import annotations

import math

import numpy as np

# Euler-Mascheroni. Hard-coded so the formula does not depend on Python 3.11+.
_EULER = 0.5772156649015329

# Acklam's rational approximation for the inverse standard normal CDF.
_PPF_A = (
    -3.969683028665376e01,
    2.209460984245205e02,
    -2.759285104469687e02,
    1.383577518672690e02,
    -3.066479806614716e01,
    2.506628277459239e00,
)
_PPF_B = (
    -5.447609879822406e01,
    1.615858368580409e02,
    -1.556989798598866e02,
    6.680131188771972e01,
    -1.328068155288572e01,
)
_PPF_C = (
    -7.784894002430293e-03,
    -3.223964580411365e-01,
    -2.400758277161838e00,
    -2.549732539343734e00,
    4.374664141464968e00,
    2.938163982698783e00,
)
_PPF_D = (
    7.784695709041462e-03,
    3.224671290700398e-01,
    2.445134137142996e00,
    3.754408661907416e00,
)


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_ppf(p: float) -> float:
    """Inverse CDF of the standard normal, Acklam's approximation."""
    if not 0.0 < p < 1.0:
        raise ValueError("概率必须在 (0, 1) 内")
    plow = 0.02425
    phigh = 1.0 - plow
    if p < plow:
        q = math.sqrt(-2.0 * math.log(p))
        return (
            (((((_PPF_C[0] * q + _PPF_C[1]) * q + _PPF_C[2]) * q + _PPF_C[3]) * q + _PPF_C[4]) * q + _PPF_C[5])
            / ((((_PPF_D[0] * q + _PPF_D[1]) * q + _PPF_D[2]) * q + _PPF_D[3]) * q + 1.0)
        )
    if p > phigh:
        q = math.sqrt(-2.0 * math.log(1.0 - p))
        return -(
            (((((_PPF_C[0] * q + _PPF_C[1]) * q + _PPF_C[2]) * q + _PPF_C[3]) * q + _PPF_C[4]) * q + _PPF_C[5])
            / ((((_PPF_D[0] * q + _PPF_D[1]) * q + _PPF_D[2]) * q + _PPF_D[3]) * q + 1.0)
        )
    q = p - 0.5
    r = q * q
    return (
        (((((_PPF_A[0] * r + _PPF_A[1]) * r + _PPF_A[2]) * r + _PPF_A[3]) * r + _PPF_A[4]) * r + _PPF_A[5])
        * q
        / (((((_PPF_B[0] * r + _PPF_B[1]) * r + _PPF_B[2]) * r + _PPF_B[3]) * r + _PPF_B[4]) * r + 1.0)
    )


def _finite(returns: np.ndarray) -> np.ndarray:
    values = np.asarray(returns, dtype=float).reshape(-1)
    return values[np.isfinite(values)]


def annualized_sharpe(returns: np.ndarray, periods_per_year: int) -> float:
    values = _finite(returns)
    if values.size < 2 or periods_per_year < 1:
        return 0.0
    sd = float(values.std(ddof=1))
    mean = float(values.mean())
    # A constant series has an undefined Sharpe. A sure loss must not look like zero.
    if not math.isfinite(sd) or sd <= 1e-12:
        if abs(mean) <= 1e-15:
            return 0.0
        return math.copysign(1_000_000.0, mean)
    return float(mean / sd * math.sqrt(periods_per_year))


def sharpe_moments(returns: np.ndarray) -> dict[str, float] | None:
    """Per-period Sharpe plus skew and raw kurtosis (normal kurtosis is 3)."""
    values = _finite(returns)
    n = int(values.size)
    if n < 3:
        return None
    mean = float(values.mean())
    sd = float(values.std(ddof=1))
    if not math.isfinite(sd) or sd <= 1e-12:
        return None
    centered = values - mean
    skew = float(np.mean(centered**3) / sd**3)
    kurt = float(np.mean(centered**4) / sd**4)
    return {"n": float(n), "sr": mean / sd, "skew": skew, "kurt": kurt}


def expected_maximum_sharpe(sigma_sr: float, n_trials: int) -> float:
    """Expected maximum Sharpe under a null of no skill, given N trials."""
    if n_trials <= 1:
        return 0.0
    if sigma_sr < 0:
        raise ValueError("夏普标准误不能为负")
    z1 = norm_ppf(1.0 - 1.0 / n_trials)
    z2 = norm_ppf(1.0 - 1.0 / (n_trials * math.e))
    return sigma_sr * ((1.0 - _EULER) * z1 + _EULER * z2)


def deflated_sharpe_probability(returns: np.ndarray, n_trials: int) -> float:
    """Probability that the true per-period Sharpe clears the multiple-testing hurdle.

    Returns 0 when the sample cannot support the estimate. ``n_trials`` is N,
    the number of configurations tried in the same research cycle. N = 1 means
    there is no selection-bias adjustment.
    """
    if n_trials < 1:
        raise ValueError("试验次数 N 至少为 1")
    moments = sharpe_moments(returns)
    if moments is None:
        return 0.0
    n = int(moments["n"])
    sr = moments["sr"]
    numer = 1.0 - moments["skew"] * sr + ((moments["kurt"] - 1.0) / 4.0) * sr * sr
    if numer <= 1e-12:
        numer = 1e-12
    sigma = math.sqrt(numer / (n - 1))
    if sigma == 0.0:
        return 0.0
    sr_star = expected_maximum_sharpe(sigma, n_trials)
    return float(norm_cdf((sr - sr_star) / sigma))


def max_drawdown(equity: np.ndarray) -> float:
    """Peak-to-trough drawdown as a positive fraction. 0.2 means 20%."""
    curve = np.asarray(equity, dtype=float).reshape(-1)
    if curve.size == 0:
        return 0.0
    peak = np.maximum.accumulate(np.where(np.isfinite(curve), curve, 0.0))
    dd = np.zeros(curve.shape, dtype=float)
    alive = peak > 0
    dd[alive] = 1.0 - curve[alive] / peak[alive]
    dd[~alive] = 1.0
    dd[~np.isfinite(dd)] = 1.0
    return float(np.max(dd))


def walk_forward(
    returns: np.ndarray,
    folds: int,
    periods_per_year: int,
) -> dict[str, float | list[float]]:
    """Stability of one fixed rule across contiguous windows. The rule is not refit."""
    values = _finite(returns)
    if folds < 2 or values.size < folds * 2:
        return {"positive_frac": 0.0, "worst": 0.0, "fold_sharpes": []}
    parts = np.array_split(values, folds)
    sharpes = [annualized_sharpe(part, periods_per_year) for part in parts]
    positive = sum(1 for value in sharpes if value > 0.0)
    return {
        "positive_frac": positive / folds,
        "worst": float(min(sharpes)),
        "fold_sharpes": [float(value) for value in sharpes],
    }


def downsample(values: np.ndarray, points: int) -> list[float]:
    series = np.asarray(values, dtype=float).reshape(-1)
    if series.size == 0 or points < 2:
        return []
    if series.size <= points:
        index = np.arange(series.size)
    else:
        index = np.linspace(0, series.size - 1, points).astype(int)
    out: list[float] = []
    for i in index:
        value = float(series[int(i)])
        out.append(round(value, 6) if math.isfinite(value) else 0.0)
    return out
