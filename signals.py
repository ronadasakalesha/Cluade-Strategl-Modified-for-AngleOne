# signals.py — Entry signal logic for VWAP Confluence Scalper

import pandas as pd
from config import (
    EMA_FAST, EMA_SLOW,
    RSI_LONG_LOW, RSI_LONG_HIGH,
    RSI_SHORT_LOW, RSI_SHORT_HIGH,
)


def generate_signals(df: pd.DataFrame, nifty_df: pd.DataFrame | None = None) -> pd.DataFrame:
    """
    Evaluate all entry conditions on every bar and emit LONG / SHORT / FLAT.

    Conditions for LONG (all 6 must be True):
      1. close > vwap
      2. ema9  > ema21
      3. RSI(14) in [52, 68]
      4. vol_surge == True
      5. Nifty 15-min close > Nifty ema21  (+ Monday blocked)
      6. body_ok — |close-open| >= 50% of bar range  ← v4: candle quality gate

    Conditions for SHORT (all 6 must be True):
      1. close < vwap
      2. ema9  < ema21
      3. RSI(14) in [32, 48]
      4. vol_surge == True
      5. Nifty 15-min close < Nifty ema21  (+ Monday blocked)
      6. body_ok — |close-open| >= 50% of bar range  ← v4: candle quality gate

    Post-signal filters:
      - LONG_ONLY_SYMBOLS: SHORT flipped to FLAT for specific stocks

    ADX note (v3 post-mortem): ADX gate removed — anti-predictive on BAJFINANCE,
    SUNPHARMA, POWERGRID, RELIANCE at 5-min granularity. ADX column still computed
    in indicators.py for analysis but NOT used as a gate here.

    Returns the input df with diagnostic columns and a 'signal' column.
    """
    df = df.copy()

    ema_f = f"ema{EMA_FAST}"
    ema_s = f"ema{EMA_SLOW}"

    # ── Individual condition flags ────────────────────────────────────────────
    df["c1_long"]  = df["close"] > df["vwap"]
    df["c1_short"] = df["close"] < df["vwap"]

    df["c2_long"]  = df[ema_f] > df[ema_s]
    df["c2_short"] = df[ema_f] < df[ema_s]

    df["c3_long"]  = df["rsi"].between(RSI_LONG_LOW,  RSI_LONG_HIGH)
    df["c3_short"] = df["rsi"].between(RSI_SHORT_LOW, RSI_SHORT_HIGH)

    df["c4"] = df["vol_surge"]

    # ── Condition 6 — candle body quality gate (v4) ───────────────────────────
    # body_ok pre-computed by add_candle_body_filter() inside apply_all().
    # Eliminates doji/spinning-top bars. Uniform across all stocks — no
    # per-symbol inversion risk (unlike ADX which failed on 5-min NSE data).
    df["c5_body"] = df["body_ok"]

    # ── Nifty trend filter ────────────────────────────────────────────────────
    if nifty_df is not None and not nifty_df.empty:
        nifty_aligned = (
            nifty_df[["close", "ema21"]]
            .resample("1min").ffill()
            .reindex(df.index, method="ffill")
        )
        df["nifty_bull"] = nifty_aligned["close"] > nifty_aligned["ema21"]
        df["nifty_bear"] = nifty_aligned["close"] < nifty_aligned["ema21"]
    else:
        df["nifty_bull"] = True
        df["nifty_bear"] = True

    # ── Step 2: Monday filter (v2) ────────────────────────────────────────────
    from config import SKIP_MONDAY
    if SKIP_MONDAY:
        is_monday = pd.Series(df.index).dt.day_of_week.values == 0
        df["nifty_bull"] = df["nifty_bull"] & ~is_monday
        df["nifty_bear"] = df["nifty_bear"] & ~is_monday

    # ── Composite signal — all 6 conditions required ─────────────────────────
    long_cond  = (df["c1_long"]  & df["c2_long"]  & df["c3_long"]
                  & df["c4"] & df["c5_body"] & df["nifty_bull"])
    short_cond = (df["c1_short"] & df["c2_short"] & df["c3_short"]
                  & df["c4"] & df["c5_body"] & df["nifty_bear"])

    df["signal"] = "FLAT"
    df.loc[long_cond,  "signal"] = "LONG"
    df.loc[short_cond, "signal"] = "SHORT"

    # ── Steps 3 & 7: Long-only symbol blocklist ───────────────────────────────
    from config import LONG_ONLY_SYMBOLS
    symbol = df.attrs.get("symbol", "")
    if symbol in LONG_ONLY_SYMBOLS:
        df.loc[df["signal"] == "SHORT", "signal"] = "FLAT"

    # ── Debug counters — conditions met per bar ───────────────────────────────
    df["conditions_met_long"]  = (df["c1_long"].astype(int)  + df["c2_long"].astype(int) +
                                   df["c3_long"].astype(int)  + df["c4"].astype(int) +
                                   df["c5_body"].astype(int))
    df["conditions_met_short"] = (df["c1_short"].astype(int) + df["c2_short"].astype(int) +
                                   df["c3_short"].astype(int) + df["c4"].astype(int) +
                                   df["c5_body"].astype(int))
    return df


# ── Quick test ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    from data import fetch_intraday, filter_session, fetch_nifty_trend
    from indicators import apply_all, add_nifty_trend

    raw = fetch_intraday("ICICIBANK.NS")
    raw = filter_session(raw)
    raw = apply_all(raw)

    nifty = fetch_nifty_trend()
    nifty = filter_session(nifty, "09:15", "15:30")
    nifty = add_nifty_trend(nifty)

    sig = generate_signals(raw, nifty)
    trades = sig[sig["signal"] != "FLAT"]
    print(f"Total LONG signals:  {(sig['signal']=='LONG').sum()}")
    print(f"Total SHORT signals: {(sig['signal']=='SHORT').sum()}")
    print(trades[["close", "vwap", "rsi", "signal"]].head(10))