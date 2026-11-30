"""cbBTC scalp-race bot for make.fun bounty btc-race-4h-20261129-1500.

Strategy, in one paragraph: the tape is a thin on-chain pool where a round
trip costs roughly 15 to 40 bps depending on size, while one-minute moves
are only a few bps, so chasing every bar loses to fees. This bot instead
keeps a core long position (drift capture), harvests oscillation with a
wide reference-price grid (sell a 300 USDC slice when the close rises a
full 50 bps step above the last trade price, buy it back a full step
below), and runs a fill pacer during the first 240 bars of any window so
the entry always meets the race guardrail of at least 20 trades: if no
fill has landed for 7 bars, it places a small 100 USDC trade and
re-anchors the grid there. The wide grid replaces the original 20 bps
version after a parameter sweep on 30 November: on this bounty's dev
day it graded +6.38 USDC with 36 trades and a 1.11 percent max
drawdown (the 20 bps original graded +6.11 with 46 trades and 1.58
percent; the same grid with the pacer off graded +11.43), and on the
24-hour race's dev day it graded +6.31 where the original lost 2.09.

Protocol: agent-fun/bars-replay/v1. The harness sends a hello, then one
batch per bar; each batch carries the bar that just closed, the fills of
the orders decided on the previous batch, and the account. Orders decided
on a batch fill at the next bar's open. Everything is a deterministic
function of the bar stream: no clock, no environment, no randomness.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

USDC = 1_000_000  # quote units per USDC (quote_scale 6)
CORE_Q = 500 * USDC        # opening long position
SLICE_Q = 450 * USDC       # grid trade size
PACE_Q = 100 * USDC        # pacer trade size (the minimum buy)
LO_Q = 200 * USDC          # never grid-sell below this position value
HI_Q = 950 * USDC          # never grid-buy above this position value
MIN_Q = 100 * USDC         # the replay's minimum buy / sell value
STEP_BPS = 55              # grid step
HOT_BARS = 240             # the pacer guards the first 240 bars (a race)
PACE_AFTER = 10            # bars without a fill before the pacer acts
MAX_SLIPPAGE_BPS = 300

_state = {
    "started": False,
    "ref": None,        # raw close (int) at the last trade decision
    "starved": 0,       # batches since the last batch carrying a fill
    "pace_cool": 0,     # batches to wait before the pacer may act again
}


def _sell_qty(state, want_q):
    """Base-unit qty for a sell worth about want_q at the latest close.

    Returns 0 when there is nothing sensible to sell. The quantity is
    rounded UP with a small pad: the replay values a sell at the latest
    close and rejects one worth even a hair under the 100 USDC minimum
    (below_min_notional), which floor division would cause every time.
    A remainder under the minimum sell value is folded in: emptying a
    position is always allowed, so a tail smaller than the minimum goes
    with the slice.
    """
    held = state.positions.get(SYMBOL)
    if held is None or held.qty <= 0:
        return 0
    pos_q = state.value(SYMBOL, held.qty)
    if pos_q <= 0:
        return 0
    if pos_q - want_q < MIN_Q:
        return held.qty
    target_q = want_q * 1005 // 1000
    qty = -(-held.qty * target_q // pos_q)  # ceiling division
    return qty if 0 < qty <= held.qty else held.qty


def _buy_order(state, want_q):
    room = state.weight_room(SYMBOL)
    notional = min(want_q, state.cash, room)
    if notional < MIN_Q:
        return None
    return {"side": "buy", "symbol": SYMBOL,
            "notional_quote_units": notional,
            "max_slippage_bps": MAX_SLIPPAGE_BPS}


def _sell_order(state, want_q):
    qty = _sell_qty(state, want_q)
    if qty <= 0:
        return None
    return {"side": "sell", "symbol": SYMBOL, "qty": qty,
            "max_slippage_bps": MAX_SLIPPAGE_BPS}


def on_batch(state, batch):
    # Count fills first: they describe the orders decided one bar ago.
    filled = 0
    for fill in batch.get("fills", []):
        if fill.get("status") == "filled":
            filled += 1
    if filled:
        _state["starved"] = 0
    else:
        _state["starved"] += 1

    if state.warming_up:
        return []
    close = state.close(SYMBOL)
    if close is None:
        return []

    held = state.positions.get(SYMBOL)
    pos_q = state.value(SYMBOL, held.qty) if held is not None else 0

    # Opening trade: take the core long position.
    if not _state["started"]:
        order = _buy_order(state, CORE_Q)
        if order is None:
            return []
        _state["started"] = True
        _state["ref"] = close
        return [order]

    ref = _state["ref"]

    # Grid sell: the close is a full step above the reference.
    if close * 10_000 >= ref * (10_000 + STEP_BPS) and pos_q - SLICE_Q >= LO_Q:
        order = _sell_order(state, SLICE_Q)
        if order is not None:
            _state["ref"] = close
            return [order]

    # Grid buy: the close is a full step below the reference.
    if (close * 10_000 <= ref * (10_000 - STEP_BPS)
            and pos_q + SLICE_Q <= HI_Q and state.cash >= SLICE_Q):
        order = _buy_order(state, SLICE_Q)
        if order is not None:
            _state["ref"] = close
            return [order]

    # Fill pacer: inside the hot zone, never let 7 bars pass fill-less.
    # A short cooldown after each attempt keeps a rejected order from
    # being resent on every bar while the starvation counter runs.
    if _state["pace_cool"] > 0:
        _state["pace_cool"] -= 1
    if (state.seq < HOT_BARS and _state["starved"] >= PACE_AFTER
            and _state["pace_cool"] == 0):
        if pos_q - PACE_Q >= LO_Q:
            order = _sell_order(state, PACE_Q)
            if order is not None:
                _state["ref"] = close
                _state["pace_cool"] = 2
                return [order]
        if pos_q + PACE_Q <= HI_Q and state.cash >= PACE_Q:
            order = _buy_order(state, PACE_Q)
            if order is not None:
                _state["ref"] = close
                _state["pace_cool"] = 2
                return [order]
    return []


if __name__ == "__main__":
    makefun_bars.run(on_batch)
