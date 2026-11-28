[中文](../zh/how-it-works.md) · [English](how-it-works.md)

# How a cycle runs

One research cycle is a local computation. The program reads one or more close series, collects parameters the seven agents already registered, scores every rule with the same backtest, and writes a report that contains only the rules that passed all seven gates. A person sees that report, not the model's raw reply.

## Where the prices come from

Two sources, same accounting:

- `python -m neon_desk run --demo` uses the four synthetic series built into the repo. The dashboard labels them demo.
- `python -m neon_desk run --csv FILE --symbol NAME` uses your CSV. It needs `date` and `close`, and at least 252 bars. The dashboard labels that run local research.

Both labels only say where the file came from. Neither is live performance. Do not treat one file under `runs/` as a historical track record.

The built-in series are given a little structure on purpose: one has drift, one oscillates, one has an exaggerated weekday gap, one is close to noise. The gates then have a chance to pass a rule and a chance to reject it. A different seed can leave fewer survivors, including zero.

## How agents submit rules

Each of the seven agents carries a parameter grid written down in advance. The grid is fixed before the out-of-sample prices are revealed, and the cycle does not edit the grid from those prices.

The evolver is the exception inside that rule: it starts from three rules, mutates for two generations, and keeps the child with the higher in-sample Sharpe. Fitness uses the in-sample window only.

Each agent has its own random stream. Several processes and a single process should match after rounding. The default is `--jobs 7`. The process count will not exceed the number of agents or the machine's CPU count.

## Optional model

With `--model`, every agent except the evolver may ask an OpenAI-compatible endpoint for at most 3 parameter sets. Only allow-listed fields are accepted. Out-of-range values are dropped. Code and position arrays in the reply are not executed.

Those extra parameters are backtested and gated like the built-in grid, and they count toward N for the deflated Sharpe. Connecting a model usually makes the gates stricter, not looser.

Do not pass `--model` when you have no key. The demo command does not touch the network, aside from the one time you install dependencies.

Keys live in a local `.env`, copied from `.env.example`. The repository does not read that file and does not commit it. The endpoint must accept `POST /chat/completions`. Gemini, GPT, Claude, Llama, and a local compatible server differ only by base URL and model id. This repo is not pinned to one commercial model.

If the call fails, the cycle records why and continues with the built-in grid. A failure is not labeled as a model suggestion.

## How the backtest keeps score

- The signal may use prices through the current close. The return starts at the next close. A signal on the last bar has no next bar and is not a trade.
- Positions are -1, 0, or 1. `--long-only` keeps them in {0, 1}.
- Cost equals the absolute position change times `(fee bps + slippage bps) / 10000`. The default is 5 basis points each. A flip from long to short pays two one-way costs.
- Equity starts at 1. There is no notional, and the report does not state an amount of income.
- Slippage is a fixed number of basis points, not an order book. There is no halt, no financing, and no volume cap. Shorting is a research assumption.

The in-sample window is the first 70% of returns. The out-of-sample window is the last 30%. Fitting and evolution look only at the in-sample window. The out-of-sample window is for checking, once.

## Report and dashboard

Passed rules, blocked rules, and how many remain after each gate are written to `runs/latest.json`. The writer uses a temporary file and then replaces the target, so the dashboard does not read a half-written JSON file.

The dashboard is a read-only page on this machine, `http://127.0.0.1:8765` by default. It renders that snapshot: the funnel, agent status, and the survivor table. There is no login. Do not expose it to the public internet.

An empty directory still opens. It does not invent scores. Run the research first, then refresh.

```bash
python -m neon_desk run --demo
python -m neon_desk dashboard
```

One command does both: `python -m neon_desk demo`. `bash scripts/demo.sh` installs and runs the demo. `--serve` leaves the dashboard in the foreground.
