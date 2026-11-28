[中文](../zh/gates.md) · [English](gates.md)

# Seven gates

A rule appears on the survivor list only if it passes all seven. Miss one, and it is not handed to a person. Order and defaults:

| Order | Gate | Default |
| --- | --- | --- |
| 1 | Trade count | At least 20 entries on the full sample. An entry is a move from flat, or a flip from long to short or short to long. A signal on the final bar has no next bar and is not a trade |
| 2 | In-sample Sharpe | Annualized Sharpe on the first 70% at least 0.50 |
| 3 | Out-of-sample Sharpe | Annualized Sharpe on the last 30% at least 0.20. That window is not used to choose parameters |
| 4 | Max drawdown | Full-sample equity drawdown no worse than 0.30 |
| 5 | Walk-forward | Five contiguous windows. At least 60% have positive annualized Sharpe, and the worst is no lower than -0.50. The rule is not refit inside a window |
| 6 | Double costs | After fees and slippage are both doubled, out-of-sample annualized Sharpe is still at least 0 |
| 7 | Deflated Sharpe | Deflated Sharpe probability at least 0.95 |

The command line can change these thresholds. Max drawdown is a fraction: `0.30` means 30 percent. A number greater than 1 is rejected, so a percent and a fraction are not mixed up.

## Annualized Sharpe

Annualization uses 252 periods, which fits daily bars. It describes the volatility-adjusted result of this equity curve inside the sample. It is not a promise about future returns.

Near-zero volatility is handled on its own. If the return is also zero, Sharpe is 0. If the return is a positive constant or a negative constant, Sharpe is a large positive or a large negative number. A series that loses the same amount every bar is then not treated as "Sharpe about 0" just because the divisor was tiny.

## Deflated Sharpe

The deflated Sharpe follows Bailey and López de Prado (2014). Sharpe is computed per period. The standard error is adjusted for sample length, skew, and kurtosis. Then the expected maximum Sharpe from trying N rules by luck is subtracted.

N is the number of distinct parameter sets actually backtested in this cycle. Duplicates are merged and not counted twice. A larger grid, or extra parameters from a model, makes this gate harder. That is intentional.

When only one trial was run, there is no selection bias to charge, and the expected maximum Sharpe is treated as 0. N is the count for this cycle. It is not a trial-volume figure to advertise.

## Funnel

The left side of the dashboard lists how many rules remain after each gate. A rule that fails the first gate does not inflate the later pass counts. A short funnel is normal. The demo data can also leave zero survivors.
