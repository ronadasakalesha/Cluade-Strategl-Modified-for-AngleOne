# main.py — Full multi-stock backtest runner with equity chart

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path

from config import UNIVERSE, CAPITAL, SESSION_START, SESSION_END
from data import fetch_intraday, filter_session, fetch_nifty_trend
from indicators import apply_all, add_nifty_trend
from signals import generate_signals
from backtest import run_backtest
from metrics import trades_to_df, summary, print_summary, save_trades_csv


OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)


def run_full_backtest(symbols: list[str] = UNIVERSE) -> None:
    print("Fetching Nifty trend filter data...")
    try:
        nifty_raw = fetch_nifty_trend()
        nifty_raw = filter_session(nifty_raw, "09:15", "15:30")
        nifty_df  = add_nifty_trend(nifty_raw)
    except Exception as e:
        print(f"  Warning: Could not load Nifty trend — {e}. Running without trend filter.")
        nifty_df  = None

    all_trades = []
    all_equity = {}

    for sym in symbols:
        print(f"Processing {sym}...", end=" ")
        try:
            raw = fetch_intraday(sym)
            raw = filter_session(raw, SESSION_START, SESSION_END)
            raw = apply_all(raw)
            raw.attrs["symbol"] = sym          # needed for long-only blocklist
            sig = generate_signals(raw, nifty_df)
            trades, eq = run_backtest(sym, sig, CAPITAL)
            print(f"{len(trades)} trades")
            all_trades.extend(trades)
            all_equity[sym] = eq["equity"]
        except Exception as e:
            print(f"SKIP ({e})")

    if not all_trades:
        print("No trades generated. Check data connectivity and symbol list.")
        return

    # ── Combined stats ────────────────────────────────────────────────────────
    # Build a pseudo-aggregate equity by averaging across symbols
    eq_df = pd.DataFrame(all_equity).mean(axis=1).rename("equity").to_frame()
    stats = summary(all_trades, eq_df, CAPITAL)
    print_summary(stats)

    # ── Save trade log ────────────────────────────────────────────────────────
    save_trades_csv(all_trades, str(OUTPUT_DIR / "trades_log.csv"))

    # ── Plots ─────────────────────────────────────────────────────────────────
    _plot_equity(eq_df, OUTPUT_DIR / "equity_curve.png")
    _plot_win_distribution(all_trades, OUTPUT_DIR / "pnl_distribution.png")
    _plot_exit_breakdown(stats["exit_breakdown"], OUTPUT_DIR / "exit_breakdown.png")
    print(f"\nCharts saved in ./{OUTPUT_DIR}/")


def _plot_equity(eq_df: pd.DataFrame, path: Path):
    fig, ax = plt.subplots(figsize=(12, 4))
    ax.plot(eq_df.index, eq_df["equity"], color="#185FA5", linewidth=1.5)
    ax.axhline(CAPITAL, color="#888", linewidth=0.8, linestyle="--", label="Starting capital")
    ax.fill_between(eq_df.index, CAPITAL, eq_df["equity"],
                    where=eq_df["equity"] >= CAPITAL, alpha=0.15, color="#3B6D11")
    ax.fill_between(eq_df.index, CAPITAL, eq_df["equity"],
                    where=eq_df["equity"] <  CAPITAL, alpha=0.15, color="#A32D2D")
    ax.set_title("Average Equity Curve — VWAP Confluence Scalper", fontsize=12)
    ax.set_ylabel("₹ Equity")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(interval=2))
    plt.xticks(rotation=30)
    ax.legend()
    ax.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()


def _plot_win_distribution(trades, path: Path):
    df = trades_to_df(trades)
    fig, ax = plt.subplots(figsize=(9, 4))
    colors = ["#3B6D11" if v > 0 else "#A32D2D" for v in df["pnl"]]
    ax.bar(range(len(df)), df["pnl"].values, color=colors, width=0.8)
    ax.axhline(0, color="#333", linewidth=0.8)
    ax.set_title("Individual Trade P&L (₹)", fontsize=12)
    ax.set_xlabel("Trade #")
    ax.set_ylabel("₹ P&L")
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()


def _plot_exit_breakdown(exit_counts: dict, path: Path):
    labels = list(exit_counts.keys())
    values = list(exit_counts.values())
    color_map = {"T2": "#3B6D11", "T1": "#63991a", "BREAKEVEN": "#185FA5",
                 "SL": "#A32D2D", "EOD": "#854F0B"}
    colors = [color_map.get(l, "#888") for l in labels]
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(labels, values, color=colors)
    ax.set_title("Exit Reason Breakdown", fontsize=12)
    ax.set_ylabel("Number of Trades")
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()


if __name__ == "__main__":
    run_full_backtest()