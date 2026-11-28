"""Seven-gate filter. A strategy is survivable only when every gate passes."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from neon_desk.backtest import run_backtest
from neon_desk.config import GATE_NAMES, GATE_ORDER, CostModel, GateThresholds
from neon_desk.stats import (
    annualized_sharpe,
    deflated_sharpe_probability,
    max_drawdown,
    walk_forward,
)


@dataclass
class GateCheck:
    id: str
    name: str
    passed: bool
    value: float
    threshold: float
    detail: str


@dataclass
class Evaluation:
    checks: list[GateCheck]
    passed: bool
    failed_gate: str | None
    trades: int
    is_sharpe: float
    oos_sharpe: float
    max_drawdown: float
    walk_forward: float
    worst_fold_sharpe: float
    cost_stress_sharpe: float
    deflated_sharpe: float
    equity: np.ndarray
    net_returns: np.ndarray
    fold_sharpes: list[float] = field(default_factory=list)

    def summary(self) -> str:
        parts = []
        for check in self.checks:
            mark = "pass" if check.passed else "FAIL"
            parts.append(f"{check.id}={mark}({check.value:.4f})")
        return ", ".join(parts)

    def as_flags(self) -> dict[str, bool]:
        return {check.id: check.passed for check in self.checks}


def split_index(n_bars: int, fraction: float) -> int:
    if n_bars < 4:
        raise ValueError("样本太短，无法切分")
    is_end = int(n_bars * fraction)
    return min(max(is_end, 2), n_bars - 2)


def evaluate_strategy(
    close: np.ndarray,
    positions: np.ndarray,
    *,
    warmup: int,
    thresholds: GateThresholds,
    costs: CostModel,
    n_trials: int,
    long_only: bool = False,
) -> Evaluation:
    """Run the base backtest, the doubled-cost backtest, and all seven gates."""
    base = run_backtest(close, positions, costs, multiple=1.0, long_only=long_only)
    stressed = run_backtest(
        close,
        positions,
        costs,
        multiple=thresholds.cost_multiple,
        long_only=long_only,
    )
    n_bars = int(len(close))
    is_end = split_index(n_bars, thresholds.is_fraction)
    warm = min(max(int(warmup), 0), is_end)
    is_returns = base.net_returns[warm:is_end]
    oos_returns = base.net_returns[is_end:]
    oos_stressed = stressed.net_returns[is_end:]
    folded = walk_forward(
        base.net_returns[warm:],
        thresholds.walk_forward_folds,
        thresholds.periods_per_year,
    )
    is_sharpe = annualized_sharpe(is_returns, thresholds.periods_per_year)
    oos_sharpe = annualized_sharpe(oos_returns, thresholds.periods_per_year)
    stress_sharpe = annualized_sharpe(oos_stressed, thresholds.periods_per_year)
    drawdown = max_drawdown(base.equity)
    positive_frac = float(folded["positive_frac"])
    worst = float(folded["worst"])
    dsr = deflated_sharpe_probability(is_returns, n_trials)
    fold_sharpes = [float(value) for value in folded["fold_sharpes"]]  # type: ignore[union-attr]

    checks = [
        GateCheck(
            "min_trades",
            GATE_NAMES["min_trades"],
            base.trades >= thresholds.min_trades,
            float(base.trades),
            float(thresholds.min_trades),
            f"开仓 {base.trades} 次",
        ),
        GateCheck(
            "is_sharpe",
            GATE_NAMES["is_sharpe"],
            is_sharpe >= thresholds.min_is_sharpe,
            is_sharpe,
            thresholds.min_is_sharpe,
            "年化，只含样本内",
        ),
        GateCheck(
            "oos_sharpe",
            GATE_NAMES["oos_sharpe"],
            oos_sharpe >= thresholds.min_oos_sharpe,
            oos_sharpe,
            thresholds.min_oos_sharpe,
            "年化，样本外，未参与定参",
        ),
        GateCheck(
            "max_drawdown",
            GATE_NAMES["max_drawdown"],
            drawdown <= thresholds.max_drawdown,
            drawdown,
            thresholds.max_drawdown,
            "全样本净值",
        ),
        GateCheck(
            "walk_forward",
            GATE_NAMES["walk_forward"],
            positive_frac >= thresholds.min_positive_fold_frac
            and worst >= thresholds.min_worst_fold_sharpe,
            positive_frac,
            thresholds.min_positive_fold_frac,
            f"正夏普窗口占比，最差窗口 {worst:.2f}",
        ),
        GateCheck(
            "cost_stress",
            GATE_NAMES["cost_stress"],
            stress_sharpe >= thresholds.min_cost_stress_sharpe,
            stress_sharpe,
            thresholds.min_cost_stress_sharpe,
            f"成本 x{thresholds.cost_multiple:.0f} 后的样本外年化夏普",
        ),
        GateCheck(
            "deflated_sharpe",
            GATE_NAMES["deflated_sharpe"],
            dsr >= thresholds.min_deflated_sharpe,
            dsr,
            thresholds.min_deflated_sharpe,
            f"N={n_trials} 时，真实夏普仍为正的概率估计",
        ),
    ]
    failed = next((check.id for check in checks if not check.passed), None)
    return Evaluation(
        checks=checks,
        passed=failed is None,
        failed_gate=failed,
        trades=base.trades,
        is_sharpe=is_sharpe,
        oos_sharpe=oos_sharpe,
        max_drawdown=drawdown,
        walk_forward=positive_frac,
        worst_fold_sharpe=worst,
        cost_stress_sharpe=stress_sharpe,
        deflated_sharpe=dsr,
        equity=base.equity,
        net_returns=base.net_returns,
        fold_sharpes=fold_sharpes,
    )
