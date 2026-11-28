[中文](../zh/agents.md) · [English](agents.md)

# Seven agents

The seven agents are seven rule families, not seven accounts that send orders. Each one hands over parameter sets. The backtest and the gates treat those sets the same way. The grids below are the defaults in the code. They are fixed before the out-of-sample window is revealed.

| Name | id | Family | Default grid |
| --- | --- | --- | --- |
| Momentum hunter | momentum_hunter | momentum | 15 and 30 bars, threshold 0 |
| Mean reversion sniper | mean_reversion_sniper | mean_reversion | 20 bars (enter 1.2 / exit 0.3), 40 bars (enter 1.5 / exit 0.4) |
| Volatility breakout | volatility_breakout | volatility_breakout | 20 bars at 1.5, 40 bars at 2 |
| Fair value arb | fair_value_arb | fair_value | Slow averages of 40 and 80 bars |
| Regime switcher | regime_switcher | regime | One set of momentum, reversion, and volatility windows |
| Seasonality miner | seasonality_miner | seasonality | In-sample t-statistic of at least 1 |
| Evolver | evolver | evolver | Three starting rules, two generations, no fixed grid |

## Momentum hunter

Once the return over a lookback crosses a threshold, it holds in that direction. The default threshold is 0, so the rule reads the sign of that return. The only windows are 15 and 30 bars.

## Mean reversion sniper

When price is far from its rolling mean, the rule holds the other way and exits as price comes back. Entry and exit are multiples of the standard deviation, not a price forecast.

## Volatility breakout

A close that leaves the volatility channel is held in the breakout direction. A return to the midline exits. Channel width is the window's volatility times a multiplier.

## Fair value arb

"Fair value" here is a slow moving average used as a research anchor. A large gap away from that anchor is faded. The agent does not connect to an exchange and does not move inventory between venues. The word arb names the fade-the-gap hypothesis only.

## Regime switcher

It first asks whether volatility is high relative to its own median. If it is, the rule uses momentum. Otherwise it uses mean reversion. The default is a single parameter set, so this agent adds few trials.

## Seasonality miner

Weekday effects from Monday through Friday are estimated on the in-sample window only. That same map is applied, unchanged, out of sample. The out-of-sample window is not re-estimated. When the weekday effect is weak, this gate fails easily. That is expected.

## Evolver

It starts from three rules: one fixed momentum rule, one fixed reversion rule, and one random rule. It then mutates for two generations: style, window, threshold, and minimum hold. The next generation is chosen by in-sample Sharpe only.

Duplicate parameters are merged and are not counted again as trials. The evolver does not ask the model for rules. Even with `--model`, it still mutates locally.

On the default demo it searches the two structured synthetic series. If you supply a single CSV, it evolves on that one symbol.
