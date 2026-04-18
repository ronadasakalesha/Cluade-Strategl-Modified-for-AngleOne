# indicators.py — Pure pandas indicator calculations (no TA-Lib dependency)

import pandas as pd
import numpy as np
from config import (
    EMA_FAST, EMA_SLOW, RSI_PERIOD,
    VOL_MA_PERIOD, VOL_SURGE_MULT,
)


# ── VWAP ──────────────────────────────────────────────────────────────────────

def add_vwap(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute intraday VWAP, resetting at the start of each calendar date.
    VWAP = cumulative(typical_price × volume) / cumulative(volume)
    Typical price = (high + low + close) / 3
    """
    df = df.copy()
    df["typical_price"] = (df["high"] + df["low"] + df["close"]) / 3
    df["tp_vol"] = df["typical_price"] * df["volume"]

    # Prefix cumulative sums per day
    dates = df.index.date
    cum_vol  = []
    cum_tpvol = []
    running_vol   = 0.0
    running_tpvol = 0.0
    prev_date = None

    for i, row in df.iterrows():
        d = i.date()
        if d != prev_date:           # new day → reset
            running_vol   = 0.0
            running_tpvol = 0.0
            prev_date = d
        running_vol   += row["volume"]
        running_tpvol += row["tp_vol"]
        cum_vol.append(running_vol)
        cum_tpvol.append(running_tpvol)

    df["cum_vol"]   = cum_vol
    df["cum_tpvol"] = cum_tpvol
    df["vwap"] = df["cum_tpvol"] / df["cum_vol"]
    df.drop(columns=["typical_price", "tp_vol", "cum_vol", "cum_tpvol"], inplace=True)
    return df


# ── EMAs ──────────────────────────────────────────────────────────────────────

def add_emas(df: pd.DataFrame) -> pd.DataFrame:
    """Add EMA_FAST and EMA_SLOW columns."""
    df = df.copy()
    df[f"ema{EMA_FAST}"] = df["close"].ewm(span=EMA_FAST, adjust=False).mean()
    df[f"ema{EMA_SLOW}"] = df["close"].ewm(span=EMA_SLOW, adjust=False).mean()
    return df


# ── RSI ───────────────────────────────────────────────────────────────────────

def add_rsi(df: pd.DataFrame) -> pd.DataFrame:
    """Wilder-smoothed RSI (standard 14-period)."""
    df = df.copy()
    delta = df["close"].diff()
    gain  = delta.clip(lower=0)
    loss  = (-delta).clip(lower=0)
    avg_gain = gain.ewm(alpha=1 / RSI_PERIOD, min_periods=RSI_PERIOD, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / RSI_PERIOD, min_periods=RSI_PERIOD, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["rsi"] = 100 - (100 / (1 + rs))
    return df


# ── Volume surge ──────────────────────────────────────────────────────────────

def add_volume_surge(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add vol_ma (rolling mean) and vol_surge (bool: current bar > 1.5× avg).
    The rolling mean uses the PREVIOUS N bars to avoid lookahead.
    """
    df = df.copy()
    df["vol_ma"]    = df["volume"].shift(1).rolling(VOL_MA_PERIOD).mean()
    df["vol_surge"] = df["volume"] >= (df["vol_ma"] * VOL_SURGE_MULT)
    return df


# ── Nifty trend filter ────────────────────────────────────────────────────────

def add_nifty_trend(nifty_df: pd.DataFrame) -> pd.DataFrame:
    """
    Add ema21 to the Nifty 15-min dataframe.
    Caller checks: close > ema21 → bull trend (allow longs)
                   close < ema21 → bear trend (allow shorts)
    """
    nifty_df = nifty_df.copy()
    nifty_df["ema21"] = nifty_df["close"].ewm(span=21, adjust=False).mean()
    return nifty_df


# ── Convenience: apply all ───────────────────────────────────────────────────

def add_candle_body_filter(df: pd.DataFrame) -> pd.DataFrame:
    """
    Step 4: body_ok = True when |close-open| >= CANDLE_BODY_MIN_RATIO × (high-low).
    Eliminates doji and spinning-top entry bars.
    Activate by adding '& df["body_ok"]' to long_cond / short_cond in signals.py.
    """
    from config import CANDLE_BODY_MIN_RATIO
    df = df.copy()
    body   = (df["close"] - df["open"]).abs()
    rng    = (df["high"] - df["low"]).replace(0, np.nan)
    df["body_ok"] = (body / rng) >= CANDLE_BODY_MIN_RATIO
    df["body_ok"] = df["body_ok"].fillna(False)
    return df


def add_adx(df: pd.DataFrame) -> pd.DataFrame:
    """
    Step 5: Pure-pandas ADX(14).
    Adds columns: plus_di, minus_di, adx.
    Activate by adding '& (df["adx"] >= ADX_MIN)' to signals.py composites.
    """
    from config import ADX_PERIOD
    df = df.copy()
    high, low, close = df["high"], df["low"], df["close"]
    prev_close = close.shift(1)

    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low  - prev_close).abs(),
    ], axis=1).max(axis=1)

    plus_dm  = high.diff().clip(lower=0)
    minus_dm = (-low.diff()).clip(lower=0)
    cross_mask = plus_dm >= minus_dm
    minus_dm[cross_mask]  = 0
    plus_dm[~cross_mask]  = 0

    alpha = 1 / ADX_PERIOD
    atr    = tr.ewm(alpha=alpha, min_periods=ADX_PERIOD, adjust=False).mean()
    plus_s = plus_dm.ewm(alpha=alpha, min_periods=ADX_PERIOD, adjust=False).mean()
    minus_s= minus_dm.ewm(alpha=alpha, min_periods=ADX_PERIOD, adjust=False).mean()

    df["plus_di"]  = 100 * plus_s  / atr.replace(0, np.nan)
    df["minus_di"] = 100 * minus_s / atr.replace(0, np.nan)
    dx_num = (df["plus_di"] - df["minus_di"]).abs()
    dx_den = (df["plus_di"] + df["minus_di"]).replace(0, np.nan)
    df["adx"] = (100 * dx_num / dx_den).ewm(alpha=alpha, min_periods=ADX_PERIOD, adjust=False).mean()
    return df


def apply_all(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply all indicators to a raw OHLCV DataFrame.
    v3: ADX is now computed here and gated in signals.py (ADX_MIN = 20).
    """
    df = add_vwap(df)
    df = add_emas(df)
    df = add_rsi(df)
    df = add_volume_surge(df)
    df = add_adx(df)              # v3: ADX trending filter — active
    df = add_candle_body_filter(df)  # v4 ready: wired but not yet gated in signals
    df.dropna(inplace=True)
    return df


# ── Quick test ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    from data import fetch_intraday, filter_session
    raw = fetch_intraday("HDFCBANK.NS")
    raw = filter_session(raw)
    out = apply_all(raw)
    print(out[["close", "vwap", "ema9", "ema21", "rsi", "vol_surge"]].tail(15))