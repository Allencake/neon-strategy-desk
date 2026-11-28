[中文](README.md) · [English](README.en.md)

# Sample prices

`sample_bars.csv` is a synthetic close series for trying the "bring your own CSV" path. It has 260 business days, a header of `date,close`, from 2018-01-02 through 2018-12-31. Prices come from random shocks with a fixed seed. They are not an exchange history, and they are not something to line up against a real market.

`load_csv` requires at least 252 bars and the two columns date and close. This file sits just above that line, so the tests also use it as a valid sample.

## Run it

From the repository root:

```bash
python -m neon_desk run --csv examples/sample_bars.csv --symbol SAMPLE
python -m neon_desk dashboard
```

The dashboard labels the run local research, because the file came from CSV rather than the built-in `--demo` flag. That label means "you supplied a file". It does not mean the result is live. Survivors depend on this one series and the default grid. Passing nothing is common.

The built-in demo is still:

```bash
python -m neon_desk run --demo
```

Only that path is labeled demo on the dashboard. Both paths are research backtests.
