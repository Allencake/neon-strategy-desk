[中文](README.md) · [English](README.en.md)

# Neon Strategy Desk + Gemini 4 Neon

[![CI](https://github.com/Allencake/neon-strategy-desk/actions/workflows/ci.yml/badge.svg)](https://github.com/Allencake/neon-strategy-desk/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-355c7d)](https://www.python.org/downloads/)
[![MIT](https://img.shields.io/badge/license-MIT-2f6f4e)](LICENSE)
[![Gemini](https://img.shields.io/badge/model-Gemini-8a5a28)](docs/en/how-it-works.md)
[![GPT](https://img.shields.io/badge/model-GPT-8a5a28)](docs/en/how-it-works.md)
[![Claude](https://img.shields.io/badge/model-Claude-8a5a28)](docs/en/how-it-works.md)
[![Llama](https://img.shields.io/badge/model-Llama-8a5a28)](docs/en/how-it-works.md)

Seven research agents propose rules in parallel. One backtest charges fees and slippage. A rule is shown to you only after it clears every robustness gate. The model can be Gemini 4 Neon, or GPT, Claude, Llama, or any service that speaks the OpenAI chat API.

You can finish a cycle with no API key. The bundled prices are synthetic. Figures on the dashboard belong to the run on your machine and are labeled demo. This is a local research tool: not financial advice, it does not place orders, and it does not promise returns.

![Neon Strategy Desk demo dashboard](docs/images/desk-desktop.png)

The picture above is this repository's own dashboard after one built-in demo. The prices are synthetic. The figures are not live performance, and they are not a track record for the project. Before any run the page is empty: [empty desk](docs/images/desk-empty.png). The narrow layout is here: [phone width](docs/images/desk-mobile.png).

## What it is

Give it a close series, or use the built-in synthetic demo. Seven research agents propose rules from grids that were written down in advance. The evolver mutates its own rule, and it keeps the next generation by in-sample Sharpe only. Every proposal goes through the same backtest: the signal is formed on the current close, the return starts at the next close, and turnover pays fees and slippage.

Then come seven gates. Fail one, and the rule stays in the research log. It does not appear on the table handed to a person. You only need to read the survivors. The log remains, so you can see why something was stopped.

A model is optional. Gemini, GPT, Claude, Llama, or any other model can suggest extra parameters if it exposes an OpenAI-compatible Chat Completions endpoint. The model may submit parameters only. It may not submit a position series, and it never sees the out-of-sample window. With no key, the demo cycle still runs.

## What it is not

- Not an auto-trading program. It does not connect to an exchange, it does not contain exchange keys, and it does not send orders.
- Not financial advice, and it does not forecast prices.
- Not a performance report. Nothing in this repository is a claim of live income.
- The bundled `DEMO-*` series are synthetic processes. Trend, mean reversion, or an exaggerated weekday gap is planted on purpose so the gates have something to accept or reject. They are not historical prices.

Zero survivors is a normal result. The gates are there to stop rules often.

## Requirements

Python 3.10 or newer. The runtime dependency is NumPy. Tests use pytest.

## Install

```bash
git clone https://github.com/Allencake/neon-strategy-desk.git
cd neon-strategy-desk
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

On Windows, activate with `.venv\Scripts\activate`.

Check the tests:

```bash
pytest
```

## Run a demo

No model key, and no network call from the demo itself. After the package is installed:

```bash
python -m neon_desk run --demo
```

If you do not have a virtualenv yet, `bash scripts/demo.sh` creates `.venv`, installs this repo, and runs the same demo. Add `--serve` to leave the dashboard in the foreground after the report is written.

The default seed is 7. The seven agents use up to 7 processes (`--jobs 7`). For a single process and easier logs:

```bash
python -m neon_desk run --demo --seed 7 --jobs 1
```

The two runs screen the same rules. Output goes to `runs/latest.json`, with a copy at `runs/<cycle_id>/report.json`. `runs/` is in `.gitignore`. Do not commit a demo result and treat it as the repository's historical performance.

The terminal prints a funnel: how many candidates remain after each gate. The count handed to a person is whatever that run printed. It can be zero.

Useful flags:

```bash
python -m neon_desk run --demo --fee-bps 5 --slippage-bps 5 --long-only
```

`--long-only` turns shorts into flat. Fees and slippage are in basis points, 5 and 5 by default. Thresholds such as `--max-drawdown 0.30` are fractions: `0.30` means 30 percent.

## Open the dashboard

```bash
python -m neon_desk dashboard
```

Open <http://127.0.0.1:8765> in a browser.

The page only reads `runs/latest.json` on this machine. Before any research it shows the seven agents and the gate rules, with no prefilled scores. After a demo, refresh: the numbers are from that run and are marked demo.

One command runs the cycle and then opens the page:

```bash
python -m neon_desk demo
```

There is no login. The server binds to `127.0.0.1` by default. Do not expose it to the public internet.

## Configure a model

Copy the example env file and fill in your own key. Keep the key on this machine. Do not commit it.

```bash
cp .env.example .env
```

Three fields:

```text
NEON_MODEL_API_KEY=your key
NEON_MODEL_BASE_URL=https://api.openai.com/v1
NEON_MODEL_NAME=a model id that exists on your account
```

The endpoint must accept `POST /chat/completions`. Gemini, GPT, Claude, and Llama all work when the base URL and model id are the ones your provider actually serves. This repo is not tied to one commercial model id. Addresses in the example file only show the shape of the settings.

Then:

```bash
python -m neon_desk run --demo --model
```

Each agent may receive at most 3 extra parameter sets from the model. Out-of-range fields are dropped. Code and position arrays in the reply are not executed. Extra parameters are backtested and gated like the built-in grid, and they count toward N in the deflated Sharpe, so turning the model on usually makes the last gate stricter. The evolver does not ask the model for rules. It mutates locally.

If the model call fails, the cycle records the reason and continues with the built-in grid. A failure is not presented as a model suggestion.

For a local server, set `NEON_MODEL_BASE_URL` to `http://127.0.0.1:11434/v1` and `NEON_MODEL_NAME` to a model you have already pulled.

## Use your own CSV

The header needs at least `date` and `close`. Dates are `YYYY-MM-DD`. Optional columns `open,high,low,volume` are ignored by the current backtest. At least 252 bars, sorted by date, no duplicate dates.

The repo includes a synthetic sample, 260 bars, date and close only. The walkthrough is in [examples/README.en.md](examples/README.en.md) (Chinese: [examples/README.md](examples/README.md)).

```bash
python -m neon_desk run --csv examples/sample_bars.csv --symbol SAMPLE
```

Or your own file:

```bash
python -m neon_desk run --csv path/to/bars.csv --symbol SAMPLE
```

This is still a research backtest. The dashboard labels it local research rather than demo, and it still does not call the result live performance. Whether anything passes depends on the file. No survivors is common.

## Seven agents

| Name | id | What it does |
| --- | --- | --- |
| Momentum hunter | momentum_hunter | Holds in the direction of a past move once that move crosses a threshold |
| Mean reversion sniper | mean_reversion_sniper | Fades a large departure from a rolling mean and exits as price returns |
| Volatility breakout | volatility_breakout | Holds a close that leaves a volatility channel, and exits at the midline |
| Fair value arb | fair_value_arb | Treats a slow moving average as a research anchor and fades large gaps. No cross-venue transfer, and no exchange connection |
| Regime switcher | regime_switcher | Uses momentum when volatility is above its own median, otherwise mean reversion |
| Seasonality miner | seasonality_miner | Estimates a weekday map on the in-sample window and carries that same map out of sample |
| Evolver | evolver | Mutates style (momentum or reversion), window, threshold, and minimum hold. Keeps the next generation by in-sample Sharpe only |

The default grids are fixed before anyone looks at the out-of-sample window. On the built-in demo, the evolver searches the structured synthetic series. If you pass a single CSV, it evolves on that symbol.

Details and the default grids: [docs/en/agents.md](docs/en/agents.md).

## Seven gates

A rule must pass all seven. Defaults:

| Gate | Default |
| --- | --- |
| Trade count | At least 20 entries on the full sample. An entry is a move from flat, or a flip from long to short or short to long. A signal on the final bar has no next bar and is not a trade |
| In-sample Sharpe | Annualized Sharpe on the first 70% at least 0.50 |
| Out-of-sample Sharpe | Annualized Sharpe on the last 30% at least 0.20. That window is not used to choose parameters |
| Max drawdown | Full-sample equity drawdown no worse than 30% |
| Walk-forward | Five contiguous windows. At least 60% have positive annualized Sharpe, and the worst is no lower than -0.50. The rule is not refit inside a window |
| Double costs | After fees and slippage are both doubled, out-of-sample annualized Sharpe is still at least 0 |
| Deflated Sharpe | Deflated Sharpe probability at least 95% |

The deflated Sharpe follows Bailey and López de Prado (2014). Sharpe is computed per period, the standard error is adjusted for sample length, skew, and kurtosis, and then the expected maximum Sharpe from trying N rules by luck is subtracted. N is the number of distinct parameter sets actually backtested in this cycle. Duplicates are merged and not counted twice. A larger grid makes this gate harder. That is intentional.

Annualized Sharpe uses 252 periods, which fits daily bars. It is not a promise of return. It is the volatility-adjusted result of this equity curve inside the sample.

The gate write-up, including the zero-volatility case, is in [docs/en/gates.md](docs/en/gates.md).

## Backtest accounting

- Positions are -1, 0, or 1. The signal may use prices up through the current close. The return starts at the next close.
- Cost equals the absolute position change times `(fee bps + slippage bps) / 10000`. Flipping from long to short pays two one-way costs.
- Slippage is a fixed number of basis points. There is no order book, no price-limit halt, no financing, and no volume cap.
- Shorting is a research assumption. It does not mean any venue will fill you there.
- Equity starts at 1. There is no notional, and the report does not state an amount of income.

## Tests

```bash
pytest
```

GitHub Actions runs the same suite on Python 3.10 and 3.12. Coverage includes fill timing, costs, the seven gates, the rule that out-of-sample prices are not used to fit, and the dashboard keeping an empty snapshot separate from a demo snapshot.

## Docs

- [How a cycle runs](docs/en/how-it-works.md)
- [Seven agents](docs/en/agents.md)
- [Seven gates](docs/en/gates.md)
- [Limits](docs/en/limitations.md)

The same notes in Chinese are in [docs/zh](docs/zh/README.md). The Chinese homepage is [README.md](README.md).

## Layout

```text
docs/zh/           Chinese notes: desk, agents, gates, limits
docs/en/           The same notes in English
docs/images/       Screenshots of this repo's own dashboard
examples/          One synthetic CSV of at least 252 bars, with notes in both languages
scripts/demo.sh    Create a virtualenv, install, run one demo
README.md          Full Chinese homepage
src/neon_desk/
  agents.py        Seven agents and the evolver
  backtest.py      Next-bar fills, fees, slippage
  gates.py         Seven gates
  stats.py         Sharpe, drawdown, deflated Sharpe
  signals.py       Rules that use only current and past prices
  data.py          Synthetic demo series and CSV loading
  research.py      One research cycle
  llm.py           Optional OpenAI-compatible client
  dashboard/       Local dashboard
tests/             Tests for the core logic
.env.example       Empty template for a model key
```

## Limits

The rule families are narrow: one symbol, a position in {-1, 0, 1}. There is no portfolio optimizer and no tick-level matching. Walk-forward asks whether one frozen rule still stands in successive windows. It does not search for new parameters inside each window. A pass on synthetic data only says what the program and the gates computed on that made-up series.

After you see a survivor, the next step is different data, a longer sample, and a cost model that matches your own impact. Then you decide whether to keep studying it. This program will not make that decision, and it will not send an order.

The longer boundary note is [docs/en/limitations.md](docs/en/limitations.md).

## License

MIT. See `LICENSE`.
