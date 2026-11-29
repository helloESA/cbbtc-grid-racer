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

- **Holds a core long position** (700 USDC) to capture drift.
- **Harvests oscillation with a reference-price grid**: sell a 200 USDC
  slice when the close rises 0.20% above the last trade price, buy it
  back 0.20% below, keeping the position between 200 and 950 USDC.
- **Runs a fill pacer** over the first 240 bars of a window: if no fill
  has landed for 11 bars it places a small 100 USDC trade and re-anchors
  the grid, so the entry reliably meets the race guardrail of at least
  20 trades while keeping drawdown small.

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

Dev-window result of the submitted version: net PnL +6.11 USDC, 46 trades,
max drawdown 1.58%, guardrails met.
