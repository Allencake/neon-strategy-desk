"""Causal position rules.

Every score on bar t uses prices up to close t. The backtest, not these
functions, delays the fill by one bar. Parameter objects coming from a model
are accepted only after ``validate_params`` keeps the known numeric fields.
"""

from __future__ import annotations

from typing import Any

import numpy as np


class ParamError(ValueError):
    """A proposal contained a field the engine will not trade."""


def rolling_mean(values: np.ndarray, window: int) -> np.ndarray:
    series = np.asarray(values, dtype=float)
    out = np.full(series.shape, np.nan)
    window = int(window)
    if window < 1 or window > series.size:
        return out
    cumulative = np.cumsum(series)
    out[window - 1] = cumulative[window - 1] / window
    if window < series.size:
        out[window:] = (cumulative[window:] - cumulative[:-window]) / window
    return out


def rolling_std(values: np.ndarray, window: int) -> np.ndarray:
    series = np.asarray(values, dtype=float)
    mean = rolling_mean(series, window)
    second = rolling_mean(series * series, window)
    var = second - mean * mean
    var = np.where(np.isfinite(var), np.maximum(var, 0.0), np.nan)
    return np.sqrt(var)


def rolling_median(values: np.ndarray, window: int) -> np.ndarray:
    series = np.asarray(values, dtype=float)
    out = np.full(series.shape, np.nan)
    window = int(window)
    if window < 1:
        return out
    for i in range(window - 1, series.size):
        chunk = series[i + 1 - window : i + 1]
        chunk = chunk[np.isfinite(chunk)]
        if chunk.size >= max(1, window // 2):
            out[i] = float(np.median(chunk))
    return out


def price_returns(close: np.ndarray) -> np.ndarray:
    prices = np.asarray(close, dtype=float)
    out = np.zeros(prices.shape, dtype=float)
    out[1:] = prices[1:] / prices[:-1] - 1.0
    return out


def trailing_return(close: np.ndarray, lookback: int) -> np.ndarray:
    prices = np.asarray(close, dtype=float)
    out = np.full(prices.shape, np.nan)
    lookback = int(lookback)
    if lookback <= 0 or lookback >= prices.size:
        return out
    out[lookback:] = prices[lookback:] / prices[:-lookback] - 1.0
    return out


def zscore(close: np.ndarray, window: int) -> np.ndarray:
    prices = np.asarray(close, dtype=float)
    mean = rolling_mean(prices, window)
    scale = rolling_std(prices, window)
    out = np.full(prices.shape, np.nan)
    ok = np.isfinite(mean) & np.isfinite(scale) & (scale > 1e-12)
    out[ok] = (prices[ok] - mean[ok]) / scale[ok]
    return out


def ema(close: np.ndarray, span: int) -> np.ndarray:
    prices = np.asarray(close, dtype=float)
    span = int(span)
    if span < 1:
        raise ParamError("均线长度至少为 1")
    alpha = 2.0 / (span + 1.0)
    out = np.empty(prices.shape, dtype=float)
    out[0] = prices[0]
    for i in range(1, prices.size):
        out[i] = alpha * prices[i] + (1.0 - alpha) * out[i - 1]
    return out


def band_hysteresis(score: np.ndarray, entry: float, exit_level: float, style: str) -> np.ndarray:
    """Stateful long/short/flat rule. ``exit_level`` must sit inside the entry band."""
    values = np.asarray(score, dtype=float)
    out = np.zeros(values.shape, dtype=float)
    state = 0.0
    entry = float(entry)
    exit_level = float(exit_level)
    for i, value in enumerate(values):
        if not np.isfinite(value):
            state = 0.0
            out[i] = 0.0
            continue
        if style == "momentum":
            if value > entry:
                state = 1.0
            elif value < -entry:
                state = -1.0
            elif state > 0.0 and value < exit_level:
                state = 0.0
            elif state < 0.0 and value > -exit_level:
                state = 0.0
        elif style == "reversion":
            if value > entry:
                state = -1.0
            elif value < -entry:
                state = 1.0
            elif abs(value) < exit_level:
                state = 0.0
        else:
            raise ParamError("风格必须是 momentum 或 reversion")
        out[i] = state
    return out


def apply_min_hold(raw: np.ndarray, hold: int) -> np.ndarray:
    """Keep a newly entered position for at least ``hold`` bars, counting the entry bar."""
    target = np.asarray(raw, dtype=float)
    hold = int(hold)
    if hold <= 1:
        return target.copy()
    out = np.zeros(target.shape, dtype=float)
    state = 0.0
    age = 0
    for i, wish in enumerate(target):
        wish = float(wish)
        if state == 0.0:
            state = wish
            age = 1 if state != 0.0 else 0
        elif wish != state and age >= hold:
            state = wish
            age = 1 if state != 0.0 else 0
        else:
            age += 1
        out[i] = state
    return out


def _as_int(name: str, value: Any, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ParamError(f"{name} 必须是整数")
    number = float(value)
    if not number.is_integer():
        raise ParamError(f"{name} 必须是整数")
    number_i = int(number)
    if not low <= number_i <= high:
        raise ParamError(f"{name} 需要在 {low} 到 {high} 之间")
    return number_i


def _as_float(name: str, value: Any, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ParamError(f"{name} 必须是数字")
    number = float(value)
    if not np.isfinite(number) or not low <= number <= high:
        raise ParamError(f"{name} 需要在 {low} 到 {high} 之间")
    return number


def validate_params(family: str, raw: Any) -> dict[str, Any]:
    """Keep only known fields. Unknown keys, including injected positions, are dropped."""
    if not isinstance(raw, dict):
        raise ParamError("参数必须是 JSON 对象")
    if family == "momentum":
        cleaned: dict[str, Any] = {
            "lookback": _as_int("lookback", raw.get("lookback"), 5, 120),
            "threshold": _as_float("threshold", raw.get("threshold"), 0.0, 0.25),
        }
        return cleaned
    if family == "mean_reversion":
        entry = _as_float("entry", raw.get("entry"), 0.5, 3.5)
        exit_level = _as_float("exit", raw.get("exit"), 0.0, 1.5)
        if exit_level >= entry:
            raise ParamError("均值回归的 exit 必须小于 entry")
        return {
            "window": _as_int("window", raw.get("window"), 5, 120),
            "entry": entry,
            "exit": exit_level,
        }
    if family == "volatility_breakout":
        return {
            "window": _as_int("window", raw.get("window"), 5, 120),
            "k": _as_float("k", raw.get("k"), 0.5, 4.0),
        }
    if family == "fair_value":
        entry = _as_float("entry", raw.get("entry"), 0.002, 0.2)
        exit_level = _as_float("exit", raw.get("exit"), 0.0, 0.1)
        if exit_level >= entry:
            raise ParamError("公允价值的 exit 必须小于 entry")
        return {
            "span": _as_int("span", raw.get("span"), 5, 200),
            "entry": entry,
            "exit": exit_level,
        }
    if family == "regime":
        mr_entry = _as_float("mr_entry", raw.get("mr_entry"), 0.5, 3.5)
        mr_exit = _as_float("mr_exit", raw.get("mr_exit"), 0.0, 1.5)
        if mr_exit >= mr_entry:
            raise ParamError("状态切换里的 mr_exit 必须小于 mr_entry")
        return {
            "mom_lookback": _as_int("mom_lookback", raw.get("mom_lookback"), 5, 120),
            "mom_threshold": _as_float("mom_threshold", raw.get("mom_threshold"), 0.0, 0.25),
            "mr_window": _as_int("mr_window", raw.get("mr_window"), 5, 120),
            "mr_entry": mr_entry,
            "mr_exit": mr_exit,
            "vol_window": _as_int("vol_window", raw.get("vol_window"), 5, 60),
            "med_window": _as_int("med_window", raw.get("med_window"), 10, 180),
        }
    if family == "seasonality":
        return {"min_tstat": _as_float("min_tstat", raw.get("min_tstat"), 0.0, 5.0)}
    if family == "evolver":
        style = raw.get("style")
        if style not in ("momentum", "reversion"):
            raise ParamError("evolver.style 必须是 momentum 或 reversion")
        lookback = _as_int("lookback", raw.get("lookback"), 8, 90)
        hold = _as_int("hold", raw.get("hold"), 1, 20)
        if style == "momentum":
            entry = _as_float("entry", raw.get("entry"), 0.0, 0.08)
            exit_level = _as_float("exit", raw.get("exit"), 0.0, 0.08)
            if exit_level > entry:
                raise ParamError("进化规则的 exit 不能大于 entry")
        else:
            entry = _as_float("entry", raw.get("entry"), 0.5, 3.5)
            exit_level = _as_float("exit", raw.get("exit"), 0.0, 1.5)
            if exit_level >= entry:
                raise ParamError("进化规则的 exit 必须小于 entry")
        return {
            "style": style,
            "lookback": lookback,
            "entry": entry,
            "exit": exit_level,
            "hold": hold,
        }
    raise ParamError(f"未知策略族 {family}")


def momentum_positions(close: np.ndarray, lookback: int, threshold: float) -> tuple[np.ndarray, int]:
    score = trailing_return(close, lookback)
    # Exit when the trailing return falls back through zero, after an entry beyond `threshold`.
    return band_hysteresis(score, threshold, 0.0, "momentum"), int(lookback)


def reversion_positions(
    close: np.ndarray,
    window: int,
    entry: float,
    exit_level: float,
) -> tuple[np.ndarray, int]:
    score = zscore(close, window)
    return band_hysteresis(score, entry, exit_level, "reversion"), int(window)


def breakout_positions(close: np.ndarray, window: int, k: float) -> tuple[np.ndarray, int]:
    prices = np.asarray(close, dtype=float)
    mid = rolling_mean(prices, window)
    scale = rolling_std(prices, window)
    out = np.zeros(prices.shape, dtype=float)
    state = 0.0
    for i in range(prices.size):
        if not np.isfinite(mid[i]) or not np.isfinite(scale[i]) or scale[i] <= 1e-12:
            state = 0.0
            out[i] = 0.0
            continue
        upper = mid[i] + k * scale[i]
        lower = mid[i] - k * scale[i]
        if prices[i] > upper:
            state = 1.0
        elif prices[i] < lower:
            state = -1.0
        elif state > 0.0 and prices[i] < mid[i]:
            state = 0.0
        elif state < 0.0 and prices[i] > mid[i]:
            state = 0.0
        out[i] = state
    return out, int(window)


def fair_value_positions(
    close: np.ndarray,
    span: int,
    entry: float,
    exit_level: float,
) -> tuple[np.ndarray, int]:
    prices = np.asarray(close, dtype=float)
    anchor = ema(prices, span)
    score = prices / anchor - 1.0
    # The slow average is a research stand-in for fair value, not a venue price.
    return band_hysteresis(score, entry, exit_level, "reversion"), int(span)


def regime_positions(close: np.ndarray, params: dict[str, Any]) -> tuple[np.ndarray, int]:
    mom, warm_mom = momentum_positions(close, int(params["mom_lookback"]), float(params["mom_threshold"]))
    revert, warm_rev = reversion_positions(
        close,
        int(params["mr_window"]),
        float(params["mr_entry"]),
        float(params["mr_exit"]),
    )
    vol = rolling_std(price_returns(close), int(params["vol_window"]))
    med = rolling_median(vol, int(params["med_window"]))
    out = np.zeros(len(close), dtype=float)
    known = np.isfinite(vol) & np.isfinite(med)
    high = known & (vol > med)
    low = known & ~high
    out[high] = mom[high]
    out[low] = revert[low]
    warmup = max(warm_mom, warm_rev, int(params["vol_window"]) + int(params["med_window"]) - 1)
    return out, warmup


def seasonality_positions(
    close: np.ndarray,
    weekdays: np.ndarray,
    is_end: int,
    min_tstat: float,
) -> tuple[np.ndarray, int]:
    """Fit a weekday map on in-sample returns only, then apply that fixed map.

    The calendar of the next session is known without seeing its price. Prices
    after ``is_end`` do not change the map.
    """
    prices = np.asarray(close, dtype=float)
    days = np.asarray(weekdays, dtype=int)
    if prices.shape != days.shape:
        raise ValueError("星期序列必须和价格等长")
    if not 2 <= int(is_end) <= prices.size - 1:
        raise ValueError("样本内切分点不合法")
    asset = price_returns(prices)
    buckets: dict[int, list[float]] = {day: [] for day in range(5)}
    for i in range(1, int(is_end)):
        day = int(days[i])
        if 0 <= day <= 4:
            buckets[day].append(float(asset[i]))
    sign = {day: 0.0 for day in range(7)}
    for day, samples in buckets.items():
        if len(samples) < 8:
            continue
        arr = np.asarray(samples, dtype=float)
        mean = float(arr.mean())
        sd = float(arr.std(ddof=1))
        tstat = 0.0 if sd == 0.0 else mean / (sd / np.sqrt(arr.size))
        if abs(tstat) >= float(min_tstat) and mean != 0.0:
            sign[day] = 1.0 if mean > 0.0 else -1.0
    out = np.zeros(prices.shape, dtype=float)
    for i in range(prices.size - 1):
        out[i] = sign.get(int(days[i + 1]), 0.0)
    return out, 1


def evolver_positions(close: np.ndarray, params: dict[str, Any]) -> tuple[np.ndarray, int]:
    style = str(params["style"])
    lookback = int(params["lookback"])
    if style == "momentum":
        score = trailing_return(close, lookback)
    else:
        score = zscore(close, lookback)
    raw = band_hysteresis(score, float(params["entry"]), float(params["exit"]), style)
    return apply_min_hold(raw, int(params["hold"])), lookback


def build_positions(
    family: str,
    close: np.ndarray,
    params: dict[str, Any],
    *,
    weekdays: np.ndarray | None = None,
    is_end: int | None = None,
) -> tuple[np.ndarray, int]:
    """Build a causal position series from a validated parameter dict."""
    cleaned = validate_params(family, params)
    if family == "momentum":
        return momentum_positions(close, cleaned["lookback"], cleaned["threshold"])
    if family == "mean_reversion":
        return reversion_positions(close, cleaned["window"], cleaned["entry"], cleaned["exit"])
    if family == "volatility_breakout":
        return breakout_positions(close, cleaned["window"], cleaned["k"])
    if family == "fair_value":
        return fair_value_positions(close, cleaned["span"], cleaned["entry"], cleaned["exit"])
    if family == "regime":
        return regime_positions(close, cleaned)
    if family == "seasonality":
        if weekdays is None or is_end is None:
            raise ValueError("季节性规则需要星期序列和样本内切分点")
        return seasonality_positions(close, weekdays, is_end, cleaned["min_tstat"])
    if family == "evolver":
        return evolver_positions(close, cleaned)
    raise ParamError(f"未知策略族 {family}")
