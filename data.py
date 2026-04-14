# data.py — Fetch and cache OHLCV + index data via yfinance

import yfinance as yf
import pandas as pd
from datetime import datetime, date
import pytz

IST = pytz.timezone("Asia/Kolkata")


def fetch_intraday(symbol: str, interval: str = "5m", period: str = "60d") -> pd.DataFrame:
    """
    Download intraday OHLCV for an NSE symbol.
    Returns a timezone-aware DataFrame indexed in IST.
    yfinance supports up to 60 days for 5-min data.
    """
    ticker = yf.Ticker(symbol)
    df = ticker.history(interval=interval, period=period, auto_adjust=True)

    if df.empty:
        raise ValueError(f"No data returned for {symbol}")

    # Normalise column names
    df.columns = [c.lower() for c in df.columns]
    df.index = df.index.tz_convert(IST)
    df.index.name = "datetime"

    # Keep only OHLCV
    df = df[["open", "high", "low", "close", "volume"]].copy()
    df.dropna(inplace=True)
    return df


def fetch_nifty_trend(interval: str = "15m", period: str = "60d") -> pd.DataFrame:
    """Fetch Nifty 50 index bars for the macro trend filter."""
    from config import NIFTY_INDEX
    return fetch_intraday(NIFTY_INDEX, interval=interval, period=period)


def filter_session(df: pd.DataFrame, start: str = "09:45", end: str = "13:30") -> pd.DataFrame:
    """
    Keep only bars that fall within the intraday trading window.
    start / end are 'HH:MM' strings in IST.
    """
    t_start = pd.Timestamp(start, tz=IST).time()
    t_end   = pd.Timestamp(end,   tz=IST).time()
    mask = (df.index.time >= t_start) & (df.index.time <= t_end)
    return df.loc[mask].copy()


def group_by_date(df: pd.DataFrame):
    """Yield (date, day_df) pairs — handy for day-by-day backtesting."""
    df["_date"] = df.index.date
    for d, grp in df.groupby("_date"):
        yield d, grp.drop(columns="_date")


# ── Quick test ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    df = fetch_intraday("RELIANCE.NS")
    df = filter_session(df)
    print(df.tail(10))
    print(f"\nTotal bars (session-filtered, 60d): {len(df)}")
