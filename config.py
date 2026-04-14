# config.py — Central strategy parameters
# Change values here; nothing else needs editing.

UNIVERSE = [
    # Tier 1 — proven ≥ 70% WR in v1 backtest
    "HDFCBANK.NS", "BAJFINANCE.NS", "POWERGRID.NS", "INFY.NS",
    "MARUTI.NS", "TITAN.NS", "SUNPHARMA.NS", "WIPRO.NS",
    # Tier 2 — solid, kept under review
    "SBIN.NS", "RELIANCE.NS", "LT.NS", "ADANIPORTS.NS",
    "HINDUNILVR.NS", "AXISBANK.NS", "KOTAKBANK.NS", "ICICIBANK.NS",
    # Removed v1→v2: TCS.NS (60.0%), NTPC.NS (59.1%), ULTRACEMCO.NS (55.6%)
    # Removed: TATAMOTORS.NS (data issue). Replace with "M&M.NS" if desired.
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
CAPITAL         = 100_000       # ₹ starting capital
RISK_PER_TRADE  = 0.01          # 1 % of capital at risk per trade
MAX_TRADES_DAY  = 3
MAX_CONSEC_LOSS = 2             # stop trading day after N consecutive losses
MAX_DAILY_DD    = 0.02          # stop if daily drawdown > 2 % of capital

# ── v2 improvements ───────────────────────────────────────────────────────────
SKIP_MONDAY          = True     # Step 2: Monday WR was 63.7% vs 69.1% rest
LONG_ONLY_SYMBOLS    = [        # Step 3: block SHORTs on weak-short symbols
    "ICICIBANK.NS",             #   SHORT WR 55.3%
    "AXISBANK.NS",              #   SHORT WR 56.4%
    "LT.NS",                    #   SHORT WR 57.6%
]
CANDLE_BODY_MIN_RATIO = 0.50    # Step 4 (next): body ≥ 50% of bar range
ADX_PERIOD            = 14      # Step 5 (next): ADX trending filter
ADX_MIN               = 20