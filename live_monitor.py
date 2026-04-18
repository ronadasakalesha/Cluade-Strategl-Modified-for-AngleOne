# live_monitor.py — Main monitoring loop for trading alerts

import time
import pandas as pd
from datetime import datetime
import pytz
import logging
from pathlib import Path

# Setup logging (Crucial for PythonAnywhere)
LOG_FILE = Path(__file__).resolve().parent / "bot.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

from config import (
    UNIVERSE, NIFTY_INDEX, POLL_INTERVAL_SEC, 
    LIVE_INTERVAL, LIVE_TREND_INTERVAL,
    ENABLE_ORDERS
)
from angle_one_utils import AngleOneClient, IST
from indicators import apply_all, add_nifty_trend
from signals import generate_signals
from telegram_utils import send_telegram_msg

class LiveMonitor:
    def __init__(self):
        self.client = AngleOneClient()
        self.last_bar_time = {}  # { "WIPRO.NS": last_processed_timestamp }
        self.current_signals = {} # { "WIPRO.NS": "FLAT" }
        self.nifty_df = None

    def startup(self):
        """Initialize session and load metadata."""
        if not self.client.login():
            logger.error("Critical Error: Could not login to Angle One.")
            return False
        
        self.client.load_instruments()
        
        # Initialize signals state
        for sym in UNIVERSE:
            self.current_signals[sym] = "FLAT"
            self.last_bar_time[sym] = None
            
        send_telegram_msg("🚀 *Trading Bot Started*\nMonitoring universe for VWAP Confluence signals.")
        return True

    def refresh_nifty_trend(self):
        """Update the macro trend filter (Nifty 15m)."""
        logger.info("Refreshing Nifty Trend...")
        try:
            df = self.client.fetch_ohlcv(NIFTY_INDEX, LIVE_TREND_INTERVAL, days=3)
            if not df.empty:
                self.nifty_df = add_nifty_trend(df)
            else:
                logger.warning("  Warning: Nifty data empty.")
        except Exception as e:
            logger.error(f"  Error fetching Nifty trend: {e}")

    def run_cycle(self):
        """One iteration of the monitoring loop."""
        self.refresh_nifty_trend()
        
        for sym in UNIVERSE:
            try:
                # Fetch recent data (enough for indicators to stabilize)
                raw = self.client.fetch_ohlcv(sym, LIVE_INTERVAL, days=3)
                if raw.empty:
                    continue
                
                # Apply strategy logic
                df = apply_all(raw)
                df.attrs["symbol"] = sym
                sig_df = generate_signals(df, self.nifty_df)
                
                # Check the latest COMPLETED bar
                # Usually the very last row in the df might be the "forming" bar 
                # depending on how Angle One API behaves. We take the last specific completed one.
                latest_bar = sig_df.iloc[-1]
                latest_time = sig_df.index[-1]
                latest_signal = latest_bar["signal"]
                
                # Detection: Has the signal changed compared to our tracked state?
                # And is it a new bar (timestamp different from last processed)?
                if latest_time != self.last_bar_time.get(sym):
                    if latest_signal != self.current_signals[sym]:
                        self.process_signal_change(sym, latest_signal, latest_bar)
                        self.current_signals[sym] = latest_signal
                    
                    self.last_bar_time[sym] = latest_time
                
            except Exception as e:
                logger.error(f"  [Error] Processing {sym}: {e}")

    def process_signal_change(self, symbol: str, new_signal: str, bar_data):
        """Trigger alerts and potentially orders."""
        timestamp = bar_data.name.strftime("%H:%M")
        price = bar_data["close"]
        vwap = bar_data["vwap"]
        rsi = bar_data["rsi"]
        
        msg = (
            f"🔔 *SIGNAL CHANGE*: {symbol}\n"
            f"Action: *{new_signal}*\n"
            f"Time: {timestamp} (IST)\n"
            f"Price: ₹{price:.2f}\n"
            f"Indicators: VWAP: {vwap:.2f}, RSI: {rsi:.1f}"
        )
        
        logger.info(f"SIGNAL {symbol}: {new_signal} @ {price}")
        send_telegram_msg(msg)
        
        if new_signal != "FLAT" and ENABLE_ORDERS:
            self.execute_order(symbol, new_signal, price)

    def execute_order(self, symbol: str, direction: str, price: float):
        """Placeholder for order placement logic."""
        logger.info(f"  [EXECUTION] Would place {direction} order for {symbol} at {price}")

    def loop(self):
        """Infinite loop with polling interval."""
        logger.info(f"Monitoring Loop Active. Polling every {POLL_INTERVAL_SEC}s.")
        while True:
            # Simple session check (9:15 to 15:30 IST)
            now = datetime.now(IST).time()
            if now < datetime.strptime("09:15", "%H:%M").time() or \
               now > datetime.strptime("15:30", "%H:%M").time():
                logger.info(f"{datetime.now(IST).strftime('%H:%M:%S')} - Outside Market Hours. Sleeping...")
                time.sleep(300) # Sleep 5m
                continue

            start_time = time.time()
            self.run_cycle()
            
            elapsed = time.time() - start_time
            wait = max(1, POLL_INTERVAL_SEC - elapsed)
            time.sleep(wait)

if __name__ == "__main__":
    monitor = LiveMonitor()
    try:
        if monitor.startup():
            monitor.loop()
    except Exception as e:
        logger.critical(f"Bot crashed with unexpected error: {e}", exc_info=True)
        send_telegram_msg(f"⚠️ *BOT CRASHED*\nError: {e}")
