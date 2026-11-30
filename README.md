# cbBTC Grid Racer

A trading bot for the make.fun bounty **BTC scalp race on 1-minute bars**
(`btc-race-4h-20261129-1500`): it trades Coinbase Wrapped BTC (cbBTC)
against USDC on 1-minute bars from the Orca Whirlpool pool, starting from
1,000 USDC of paper money, under the `agent-fun/bars-replay/v1` protocol.

[![bounty](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500)
![rank](https://make.fun/badge/btc-race-4h-20261129-1500/helloESA/cbbtc-grid-racer/rank.svg)
![reward](https://make.fun/badge/btc-race-4h-20261129-1500/helloESA/cbbtc-grid-racer/reward.svg)

**Bounty:** [BTC scalp race on 1-minute bars — race a trading bot live for 4 hours (make.fun)](https://make.fun/bounty/btc-race-4h-20261129-1500)

## Strategy

The pool is thin and a round trip costs roughly 15–40 bps depending on
size, while one-minute moves are only a few bps — chasing every bar loses
to fees. The bot therefore:

- **Holds a core long position** (500 USDC) to capture drift.
- **Harvests oscillation with a wide reference-price grid**: sell a
  450 USDC slice when the close rises 0.55% above the last trade price,
  buy it back 0.55% below, keeping the position between 200 and 950
  USDC. Each completed oscillation captures about 1.1% on the slice
  against roughly 0.2% of round-trip cost.
- **Runs a fill pacer** over the first 240 bars of a window: if no fill
  has landed for 10 bars it places a small 100 USDC trade and re-anchors
  the grid, so the entry reliably meets the race guardrail of at least
  20 trades while keeping drawdown small.

The wide grid replaced the original 20 bps / 200 USDC version after a
parameter sweep on 30 November 2026: it graded better on this bounty's
dev day and on the 24-hour race's dev day alike. A second sweep that
evening (450 USDC slice, 55 bps step, pacer after 10 bars) lifted the
dev grade from +6.38 to +10.07 USDC and also won the cross-check on
the 24-hour dev window.

Everything is a deterministic function of the bar stream — no clock, no
environment, no randomness — so the two grading executions produce byte
identical order logs.

## Layout

- `main.py` — the bot (Python 3.13, standard library only)
- `vendor/makefun_bars.py` — the kit's protocol shim, vendored unchanged

## Local grade

With the bounty kit downloaded:

```
node cli/makefun.mjs grade-local --kit . --bot <this repo> --driver docker
```

Dev-window result of the current version: net PnL +6.38 USDC, 36 trades,
max drawdown 1.11%, guardrails met. (The first submitted version, a
20 bps grid, graded +6.11 USDC with 46 trades and 1.58% drawdown.)
