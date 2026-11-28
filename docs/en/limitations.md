[中文](../zh/limitations.md) · [English](limitations.md)

# Limits

This is a local quantitative research tool. It is not financial advice, it does not place orders, and it does not promise returns.

## What it will not do

- It does not connect to an exchange, read an account, send an order, or cancel or replace one.
- It does not store keys. The three fields in the example env file are empty. A real key stays in the ignored `.env` on your machine.
- It does not turn one run into a track record for the project. `runs/` is gitignored. A clone does not include your results, and that JSON is not a reusable performance history.
- It does not report an amount of income. Equity starts at 1. There is no notional.
- It does not prefill the dashboard. Before a run, the page is empty.

## Limits of the research itself

The rule families are narrow: a position rule on one symbol. There is no portfolio optimizer, no tick-level matching, and no order book. Slippage is a fixed number of basis points. Shorting is a research assumption. It does not mean any venue will fill that price.

Walk-forward asks whether one frozen rule still stands across contiguous windows. It does not search for new parameters inside each window. The out-of-sample window is used once, to check, not to pick parameters.

A pass on synthetic data only says what the program and the gates computed on that made-up series. The four built-in series exist so a demo can finish. They are not a market, and they are not a reconstruction of one. Change the seed, the costs, or the CSV, and the survivor list can become empty. Zero is a normal result.

## After a survivor

The next step is different data, a longer sample, and a cost that matches your own market impact. Then you decide whether to keep studying the rule. This program will not make that decision, and it will not send an order.

The dashboard listens on localhost by default. It has no login. Do not expose it to the public internet.
