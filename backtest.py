# backtest.py — Event-driven backtesting engine for VWAP Confluence Scalper

import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from typing import Optional
from config import (
    CAPITAL, RISK_PER_TRADE,
    RR_TARGET1, RR_TARGET2, PARTIAL_EXIT,
    SL_MAX_PCT, MAX_TRADES_DAY, MAX_CONSEC_LOSS, MAX_DAILY_DD,
)


@dataclass
class Trade:
    symbol:      str
    date:        object
    entry_time:  object
    direction:   str          # 'LONG' or 'SHORT'
    entry_price: float
    sl_price:    float
    t1_price:    float
    t2_price:    float
    qty:         int

    exit_time:   Optional[object] = None
    exit_price:  Optional[float]  = None
    exit_reason: str = ""         # 'T1', 'T2', 'SL', 'EOD', 'BREAKEVEN'
    pnl:         float = 0.0
    is_winner:   bool = False

    # Partial fill tracking
    partial_done: bool = False
    pnl_partial:  float = 0.0


def _sl_distance(direction, entry, bar_low, bar_high, max_pct):
    """Raw SL distance, capped at max_pct of entry price."""
    if direction == "LONG":
        raw = entry - bar_low
    else:
        raw = bar_high - entry
    cap = entry * max_pct
    return min(raw, cap)


def _position_size(capital, risk_pct, sl_dist):
    """Number of shares to buy given capital, risk %, and SL distance."""
    if sl_dist <= 0:
        return 0
    risk_amount = capital * risk_pct
    qty = int(risk_amount / sl_dist)
    return max(qty, 1)


def run_backtest(
    symbol: str,
    df_signals: pd.DataFrame,
    capital: float = CAPITAL,
) -> tuple[list[Trade], pd.DataFrame]:
    """
    Walk through each trading day bar by bar, simulate entries/exits.

    Returns:
        trades      — list of Trade objects
        equity_df   — daily equity curve DataFrame
    """
    trades: list[Trade] = []
    equity = capital
    equity_curve = []

    df_signals = df_signals.copy()
    df_signals["date"] = df_signals.index.date
    daily_groups = df_signals.groupby("date")

    for day, day_df in daily_groups:
        day_df = day_df.sort_index()
        day_open_equity = equity
        trades_today = 0
        consec_losses = 0
        active: Optional[Trade] = None

        for ts, bar in day_df.iterrows():

            # ── Manage open trade ─────────────────────────────────────────
            if active is not None:

                # Partial exit at T1
                if not active.partial_done:
                    if (active.direction == "LONG"  and bar["high"] >= active.t1_price) or \
                       (active.direction == "SHORT" and bar["low"]  <= active.t1_price):
                        partial_qty = int(active.qty * PARTIAL_EXIT)
                        if active.direction == "LONG":
                            active.pnl_partial = partial_qty * (active.t1_price - active.entry_price)
                        else:
                            active.pnl_partial = partial_qty * (active.entry_price - active.t1_price)
                        # Move SL to breakeven
                        active.sl_price = active.entry_price
                        active.partial_done = True

                # Check SL (after partial-to-breakeven move)
                if (active.direction == "LONG"  and bar["low"]  <= active.sl_price) or \
                   (active.direction == "SHORT" and bar["high"] >= active.sl_price):
                    rem_qty = active.qty - int(active.qty * PARTIAL_EXIT) if active.partial_done else active.qty
                    if active.direction == "LONG":
                        active.pnl = active.pnl_partial + rem_qty * (active.sl_price - active.entry_price)
                    else:
                        active.pnl = active.pnl_partial + rem_qty * (active.entry_price - active.sl_price)
                    active.exit_time   = ts
                    active.exit_price  = active.sl_price
                    active.exit_reason = "BREAKEVEN" if active.partial_done else "SL"
                    active.is_winner   = active.pnl > 0
                    equity += active.pnl
                    if not active.is_winner:
                        consec_losses += 1
                    else:
                        consec_losses = 0
                    trades.append(active)
                    active = None
                    continue

                # Check T2 (full target)
                if (active.direction == "LONG"  and bar["high"] >= active.t2_price) or \
                   (active.direction == "SHORT" and bar["low"]  <= active.t2_price):
                    rem_qty = active.qty - int(active.qty * PARTIAL_EXIT) if active.partial_done else active.qty
                    if active.direction == "LONG":
                        active.pnl = active.pnl_partial + rem_qty * (active.t2_price - active.entry_price)
                    else:
                        active.pnl = active.pnl_partial + rem_qty * (active.entry_price - active.t2_price)
                    active.exit_time   = ts
                    active.exit_price  = active.t2_price
                    active.exit_reason = "T2"
                    active.is_winner   = True
                    equity += active.pnl
                    consec_losses = 0
                    trades.append(active)
                    active = None
                    continue

            # ── EOD forced exit ───────────────────────────────────────────────
            if active is not None and ts == day_df.index[-1]:
                rem_qty = active.qty - int(active.qty * PARTIAL_EXIT) if active.partial_done else active.qty
                if active.direction == "LONG":
                    active.pnl = active.pnl_partial + rem_qty * (bar["close"] - active.entry_price)
                else:
                    active.pnl = active.pnl_partial + rem_qty * (active.entry_price - bar["close"])
                active.exit_time   = ts
                active.exit_price  = bar["close"]
                active.exit_reason = "EOD"
                active.is_winner   = active.pnl > 0
                equity += active.pnl
                trades.append(active)
                active = None
                continue

            # ── Circuit breakers ──────────────────────────────────────────────
            daily_dd = (day_open_equity - equity) / day_open_equity
            if consec_losses >= MAX_CONSEC_LOSS or daily_dd >= MAX_DAILY_DD:
                continue   # sit out remaining bars today

            # ── New entry ─────────────────────────────────────────────────────
            if active is None and trades_today < MAX_TRADES_DAY:
                sig = bar.get("signal", "FLAT")
                if sig in ("LONG", "SHORT"):
                    entry_price = bar["open"]   # enter on next-bar open
                    sl_dist = _sl_distance(
                        sig, entry_price, bar["low"], bar["high"], SL_MAX_PCT
                    )
                    if sl_dist <= 0:
                        continue
                    qty = _position_size(equity, RISK_PER_TRADE, sl_dist)
                    if qty == 0:
                        continue

                    if sig == "LONG":
                        sl    = entry_price - sl_dist
                        t1    = entry_price + sl_dist * RR_TARGET1
                        t2    = entry_price + sl_dist * RR_TARGET2
                    else:
                        sl    = entry_price + sl_dist
                        t1    = entry_price - sl_dist * RR_TARGET1
                        t2    = entry_price - sl_dist * RR_TARGET2

                    active = Trade(
                        symbol=symbol, date=day,
                        entry_time=ts, direction=sig,
                        entry_price=entry_price,
                        sl_price=sl, t1_price=t1, t2_price=t2,
                        qty=qty,
                    )
                    trades_today += 1

        equity_curve.append({"date": day, "equity": equity})

    equity_df = pd.DataFrame(equity_curve).set_index("date")
    return trades, equity_df


# ── Quick test ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    from data import fetch_intraday, filter_session, fetch_nifty_trend
    from indicators import apply_all, add_nifty_trend
    from signals import generate_signals

    sym = "HDFCBANK.NS"
    raw = fetch_intraday(sym)
    raw = filter_session(raw)
    raw = apply_all(raw)

    nifty = add_nifty_trend(filter_session(fetch_nifty_trend(), "09:15", "15:30"))
    sig_df = generate_signals(raw, nifty)

    trades, eq = run_backtest(sym, sig_df)
    print(f"Total trades: {len(trades)}")
    print(f"Final equity: ₹{eq['equity'].iloc[-1]:,.0f}")
