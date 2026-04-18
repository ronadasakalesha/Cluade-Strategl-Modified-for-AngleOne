# config.py — Central strategy parameters
# Change values here; nothing else needs editing.

UNIVERSE = [
    # Tier 1 — ≥ 72% WR in v2 backtest
    "WIPRO.NS", "LT.NS", "HDFCBANK.NS", "INFY.NS",
    "AXISBANK.NS", "POWERGRID.NS", "BAJFINANCE.NS", "SBIN.NS",
    "TITAN.NS", "ICICIBANK.NS", "MARUTI.NS", "HINDUNILVR.NS",
    # Tier 2 — kept under review (≥ 70%)
    "SUNPHARMA.NS", "ADANIPORTS.NS",
    # Watch — borderline, review after v3
    "RELIANCE.NS",
    # Removed v1→v2: TCS.NS (60.0%), NTPC.NS (59.1%), ULTRACEMCO.NS (55.6%)
    # Removed v2→v3: KOTAKBANK.NS (63.8% — both sides weak, sim confirmed -0.86%)
    # Removed: TATAMOTORS.NS (yfinance 5m data issue)
]

NIFTY_INDEX = "^NSEI"          # 15-min trend filter symbol

# ── Timeframe ─────────────────────────────────────────────────────────────────
INTERVAL        = "5m"          # yfinance interval for trade data
TREND_INTERVAL  = "15m"         # yfinance interval for Nifty trend filter
PERIOD          = "60d"         # historical data window for backtesting

# ── Session window (IST, 24-h) ────────────────────────────────────────────────
SESSION_START   = "09:45"
SESSION_END     = "13:30"

# ── Indicator parameters ──────────────────────────────────────────────────────
EMA_FAST        = 9
EMA_SLOW        = 21
RSI_PERIOD      = 14
VOL_MA_PERIOD   = 20
VOL_SURGE_MULT  = 1.5           # bar volume must be >= this × 20-bar avg

# ── Long entry RSI band ───────────────────────────────────────────────────────
RSI_LONG_LOW    = 52
RSI_LONG_HIGH   = 68

# ── Short entry RSI band ──────────────────────────────────────────────────────
RSI_SHORT_LOW   = 32
RSI_SHORT_HIGH  = 48

# ── Trade management ──────────────────────────────────────────────────────────
RR_TARGET1      = 1.0           # first partial exit at 1 × SL distance
RR_TARGET2      = 2.0           # full exit at 2 × SL distance
PARTIAL_EXIT    = 0.50          # fraction of position closed at T1
SL_MAX_PCT      = 0.005         # hard cap: SL cannot exceed 0.5 % of entry

# ── Risk / money management ───────────────────────────────────────────────────
CAPITAL         = 1_000       # ₹ starting capital
RISK_PER_TRADE  = 0.01          # 1 % of capital at risk per trade
MAX_TRADES_DAY  = 3
MAX_CONSEC_LOSS = 2             # stop trading day after N consecutive losses
MAX_DAILY_DD    = 0.02          # stop if daily drawdown > 2 % of capital

# ── v2 improvements ───────────────────────────────────────────────────────────
SKIP_MONDAY          = True     # Step 2: Monday WR was 63.7% vs 69.1% rest
LONG_ONLY_SYMBOLS    = [        # Steps 3 & 7: block SHORTs on weak-short symbols
    "ICICIBANK.NS",             #   v2 SHORT WR 55.3% → now 72.5% long-only
    "AXISBANK.NS",              #   v2 SHORT WR 56.4% → now 77.4% long-only
    "LT.NS",                    #   v2 SHORT WR 57.6% → now 80.0% long-only
    "TITAN.NS",                 #   v3 SHORT WR 65.5% — consumer discretionary, structurally bullish
]

# ── v3 / v4 improvements ─────────────────────────────────────────────────────
SKIP_MONDAY          = True     # Step 2: Monday WR was 63.7% vs 69.1% rest
LONG_ONLY_SYMBOLS    = [        # Steps 3 & 7: block SHORTs on weak-short symbols
    "ICICIBANK.NS",             #   v2 SHORT WR 55.3% → now 72.5% long-only
    "AXISBANK.NS",              #   v2 SHORT WR 56.4% → now 77.4% long-only
    "LT.NS",                    #   v2 SHORT WR 57.6% → now 80.0% long-only
    "TITAN.NS",                 #   v3 SHORT WR 65.5% — consumer discretionary
]

# Step 8 (v4 ACTIVE): candle body quality filter
# Removes doji/spinning-top entry bars — uniform across all stocks.
CANDLE_BODY_MIN_RATIO = 0.50    # |close-open| must be >= 50% of (high-low)

# ADX (v3 REVERTED): anti-predictive on 5-min NSE for BAJFINANCE/SUNPHARMA/
# POWERGRID/RELIANCE. Kept here for config completeness & future per-symbol use.
# NOT active in signals.py — see post-mortem in signals.py docstring.
ADX_PERIOD            = 14
ADX_MIN               = 20

import os
from pathlib import Path
from dotenv import load_dotenv

# Load variables from .env file (Absolute path for compatibility with PythonAnywhere)
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# ── Angle One SmartAPI Credentials ──────────────────────────────────────────
# Get these from https://smartapi.angelbroking.com/
ANGLE_API_KEY      = os.getenv("ANGLE_API_KEY", "YOUR_API_KEY")
ANGLE_CLIENT_ID    = os.getenv("ANGLE_CLIENT_ID", "YOUR_CLIENT_ID")
ANGLE_PASSWORD     = os.getenv("ANGLE_PASSWORD", "YOUR_PASSWORD")
ANGLE_TOTP_SECRET  = os.getenv("ANGLE_TOTP_SECRET", "YOUR_TOTP_SECRET_KEY")

# ── Telegram Bot Configuration ──────────────────────────────────────────────
# Create a bot via @BotFather and get chat ID via @userinfobot
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN")
TELEGRAM_CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID", "YOUR_CHAT_ID")

# ── Live Monitoring Settings ────────────────────────────────────────────────
POLL_INTERVAL_SEC  = 30       # How often to check for new candle completion
LIVE_INTERVAL      = "FIVE_MINUTE"  # Angle One interval sync with 5m backtest
LIVE_TREND_INTERVAL= "FIFTEEN_MINUTE"

# ── Live Execution Toggles ──────────────────────────────────────────────────
ENABLE_TELEGRAM    = True     # Send alerts to Telegram
ENABLE_ORDERS      = False    # IMPORTANT: Keep False until alerts are verified