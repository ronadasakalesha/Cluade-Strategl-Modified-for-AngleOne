# angle_one_utils.py — Angle One SmartAPI integration wrapper

import time
import pandas as pd
import pyotp
import requests
from SmartApi import SmartConnect
from datetime import datetime, timedelta
import pytz
from config import (
    ANGLE_API_KEY, ANGLE_CLIENT_ID, ANGLE_PASSWORD, ANGLE_TOTP_SECRET
)

IST = pytz.timezone("Asia/Kolkata")

class AngleOneClient:
    def __init__(self):
        self.smart_api = SmartConnect(api_key=ANGLE_API_KEY)
        self.session = None
        self.token_map = {}  # { "WIPRO.NS": {"token": "3787", "symbol": "WIPRO-EQ"}, ... }

    def login(self):
        """Authenticate and start a session."""
        print(f"Logging in to Angle One (Client: {ANGLE_CLIENT_ID})...")
        try:
            totp = pyotp.TOTP(ANGLE_TOTP_SECRET).now()
            data = self.smart_api.generateSession(ANGLE_CLIENT_ID, ANGLE_PASSWORD, totp)
            
            if data['status']:
                self.session = data['data']
                print("  Login Successful.")
                return True
            else:
                print(f"  Login Failed: {data.get('message')}")
                return False
        except Exception as e:
            print(f"  Login Error: {e}")
            return False

    def load_instruments(self):
        """Fetch and cache the instrument master for token mapping."""
        url = "https://margincalculator.angelone.in/OpenAPI_File/files/OpenAPIScripMaster.json"
        print("Fetching Instrument Master (this may take a few seconds)...")
        try:
            response = requests.get(url, timeout=30)
            instruments = response.json()
            
            # Map symbol names to tokens for NSE CM (Cash Market)
            # Strategy uses "WIPRO.NS", we need to map to "WIPRO-EQ" in Angle One
            for inst in instruments:
                if inst['exch_seg'] == 'NSE':
                    full_name = f"{inst['symbol'].split('-')[0]}.NS"
                    self.token_map[full_name] = {
                        "token": inst['token'],
                        "symbol": inst['symbol'],
                        "name": inst['name']
                    }
            print(f"  Loaded {len(self.token_map)} NSE instruments.")
        except Exception as e:
            print(f"  Error loading instruments: {e}")

    def fetch_ohlcv(self, symbol: str, interval: str, days: int = 5) -> pd.DataFrame:
        """
        Fetch historical candle data and return a formatted DataFrame.
        Interval should be ONE_MINUTE, FIVE_MINUTE, etc.
        """
        if symbol not in self.token_map:
            raise ValueError(f"Symbol {symbol} not found in token map. Ensure instrument master is loaded.")

        token = self.token_map[symbol]['token']
        
        to_date = datetime.now(IST)
        from_date = to_date - timedelta(days=days)

        params = {
            "exchange": "NSE",
            "symboltoken": token,
            "interval": interval,
            "fromdate": from_date.strftime("%Y-%m-%d %H:%M"),
            "todate": to_date.strftime("%Y-%m-%d %H:%M")
        }

        try:
            res = self.smart_api.getCandleData(params)
            if not res['status']:
                raise RuntimeError(f"API Error fetching data for {symbol}: {res.get('message')}")

            data = res['data']
            if not data:
                return pd.DataFrame()

            # Angle One returns: [timestamp, open, high, low, close, volume]
            df = pd.DataFrame(data, columns=['datetime', 'open', 'high', 'low', 'close', 'volume'])
            
            # Convert timestamp and set as index
            df['datetime'] = pd.to_datetime(df['datetime']).dt.tz_localize('UTC').dt.tz_convert(IST)
            df.set_index('datetime', inplace=True)
            
            # Normalise columns
            df.columns = [c.lower() for c in df.columns]
            
            return df
        except Exception as e:
            print(f"  [Error] Failed to fetch data for {symbol}: {e}")
            return pd.DataFrame()

if __name__ == "__main__":
    # Test stub (will fail without real credentials)
    client = AngleOneClient()
    if "YOUR_" not in ANGLE_API_KEY:
        client.login()
        client.load_instruments()
        df = client.fetch_ohlcv("WIPRO.NS", "FIVE_MINUTE")
        print(df.tail())
    else:
        print("Angle One credentials not set in config.py. Skipping test.")
