"""Next-bar backtest with proportional fees and slippage.

A position stored on bar t is decided at that bar's close and earns the close-to-close
return of bar t+1. The signal on the final bar never trades, because there is no
next close. Costs are charged on the change in the held position, in both directions.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from neon_desk.config import CostModel


@dataclass(frozen=True)
class BacktestResult:
    net_returns: np.ndarray
    equity: np.ndarray
    trades: int
    turnover: float
    one_way_rate: float


def run_backtest(
    close: np.ndarray,
    positions: np.ndarray,
    costs: CostModel,
    *,
    multiple: float = 1.0,
    long_only: bool = False,
) -> BacktestResult:
    prices = np.asarray(close, dtype=float).reshape(-1)
    target = np.asarray(positions, dtype=float).reshape(-1)
    if prices.shape != target.shape:
        raise ValueError("价格和仓位必须等长")
    if prices.size < 3:
        raise ValueError("至少需要 3 根 K 线")
    if np.any(~np.isfinite(prices)) or np.any(prices <= 0):
        raise ValueError("价格必须是有限的正数")

    target = np.nan_to_num(target, nan=0.0, posinf=0.0, neginf=0.0)
    floor = 0.0 if long_only else -1.0
    target = np.clip(target, floor, 1.0)
    target[np.abs(target) < 1e-12] = 0.0

    n = int(prices.size)
    asset = np.zeros(n, dtype=float)
    asset[1:] = prices[1:] / prices[:-1] - 1.0

    # held[i] is the position that earns asset[i]. It was chosen at close i-1.
    held = np.zeros(n, dtype=float)
    held[1:] = target[:-1]

    turnover = np.zeros(n, dtype=float)
    turnover[1:] = np.abs(np.diff(held))
    rate = costs.one_way_rate(multiple)
    net = held * asset - turnover * rate

    equity = np.ones(n, dtype=float)
    equity[0] = max(0.0, 1.0 + float(net[0]))
    for i in range(1, n):
        step = equity[i - 1] * (1.0 + float(net[i]))
        if step <= 0.0 or not np.isfinite(step):
            equity[i:] = 0.0
            break
        equity[i] = step

    return BacktestResult(
        net_returns=net,
        equity=equity,
        trades=_count_entries(held),
        turnover=float(turnover.sum()),
        one_way_rate=rate,
    )


def _count_entries(held: np.ndarray) -> int:
    """Count entries from flat, and flips between long and short."""
    trades = 0
    previous = 0.0
    for value in held:
        current = float(value)
        entered = current != 0.0 and (
            previous == 0.0 or (previous > 0.0 and current < 0.0) or (previous < 0.0 and current > 0.0)
        )
        if entered:
            trades += 1
        previous = current
    return trades
