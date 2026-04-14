# metrics.py — Performance analytics for backtest results

import pandas as pd
import numpy as np
from backtest import Trade


def trades_to_df(trades: list[Trade]) -> pd.DataFrame:
    """Convert list of Trade objects to a tidy DataFrame."""
    rows = []
    for t in trades:
        rows.append({
            "symbol":       t.symbol,
            "date":         t.date,
            "entry_time":   t.entry_time,
            "exit_time":    t.exit_time,
            "direction":    t.direction,
            "entry_price":  t.entry_price,
            "exit_price":   t.exit_price,
            "exit_reason":  t.exit_reason,
            "qty":          t.qty,
            "pnl":          round(t.pnl, 2),
            "is_winner":    t.is_winner,
        })
    return pd.DataFrame(rows)


def summary(trades: list[Trade], equity_df: pd.DataFrame, capital: float) -> dict:
    """Compute a full performance summary dictionary."""
    if not trades:
        return {"error": "No trades found"}

    df = trades_to_df(trades)

    total      = len(df)
    winners    = df["is_winner"].sum()
    losers     = total - winners
    win_rate   = winners / total if total else 0

    gross_profit = df.loc[df["pnl"] > 0, "pnl"].sum()
    gross_loss   = df.loc[df["pnl"] < 0, "pnl"].sum()
    net_pnl      = df["pnl"].sum()
    profit_factor = abs(gross_profit / gross_loss) if gross_loss != 0 else np.inf

    avg_win  = df.loc[df["pnl"] > 0, "pnl"].mean() if winners  else 0
    avg_loss = df.loc[df["pnl"] < 0, "pnl"].mean() if losers   else 0
    expectancy = win_rate * avg_win + (1 - win_rate) * avg_loss

    # Max drawdown on equity curve
    eq = equity_df["equity"]
    running_max = eq.cummax()
    dd = (eq - running_max) / running_max
    max_dd = dd.min()

    # Sharpe (annualised, assuming 250 trading days)
    daily_ret = eq.pct_change().dropna()
    sharpe = (daily_ret.mean() / daily_ret.std() * np.sqrt(250)) if daily_ret.std() > 0 else 0

    # Exit reason breakdown
    exit_counts = df["exit_reason"].value_counts().to_dict()

    return {
        "total_trades":    total,
        "winners":         int(winners),
        "losers":          int(losers),
        "win_rate_%":      round(win_rate * 100, 2),
        "net_pnl_inr":     round(net_pnl, 2),
        "gross_profit_inr":round(gross_profit, 2),
        "gross_loss_inr":  round(gross_loss, 2),
        "profit_factor":   round(profit_factor, 2),
        "avg_win_inr":     round(avg_win, 2),
        "avg_loss_inr":    round(avg_loss, 2),
        "expectancy_inr":  round(expectancy, 2),
        "max_drawdown_%":  round(max_dd * 100, 2),
        "sharpe_ratio":    round(sharpe, 2),
        "return_%":        round(net_pnl / capital * 100, 2),
        "exit_breakdown":  exit_counts,
    }


def print_summary(stats: dict):
    """Pretty-print the summary dict."""
    print("\n" + "=" * 50)
    print("  VWAP CONFLUENCE SCALPER — BACKTEST RESULTS")
    print("=" * 50)
    for k, v in stats.items():
        if k == "exit_breakdown":
            print(f"\n  {'Exit breakdown':30}")
            for reason, cnt in v.items():
                print(f"    {reason:20} {cnt}")
        else:
            label = k.replace("_", " ").title()
            print(f"  {label:30} {v}")
    print("=" * 50 + "\n")


def save_trades_csv(trades: list[Trade], path: str = "trades_log.csv"):
    df = trades_to_df(trades)
    df.to_csv(path, index=False)
    print(f"Trade log saved → {path}")


# ── Quick test ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    from data import fetch_intraday, filter_session, fetch_nifty_trend
    from indicators import apply_all, add_nifty_trend
    from signals import generate_signals
    from backtest import run_backtest
    from config import CAPITAL

    sym = "SBIN.NS"
    raw = apply_all(filter_session(fetch_intraday(sym)))
    nifty = add_nifty_trend(filter_session(fetch_nifty_trend(), "09:15", "15:30"))
    sig_df = generate_signals(raw, nifty)
    trades, eq = run_backtest(sym, sig_df, CAPITAL)
    stats = summary(trades, eq, CAPITAL)
    print_summary(stats)
