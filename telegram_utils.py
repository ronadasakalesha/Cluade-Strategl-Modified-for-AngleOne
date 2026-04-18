# telegram_utils.py — Simple Telegram notification helper

import requests
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, ENABLE_TELEGRAM

def send_telegram_msg(message: str):
    """
    Send a markdown-formatted message to the configured Telegram chat.
    Fails silently if Telegram is disabled or credentials are missing to avoid crashing the bot.
    """
    if not ENABLE_TELEGRAM:
        return

    if "YOUR_" in TELEGRAM_BOT_TOKEN or "YOUR_" in TELEGRAM_CHAT_ID:
        # Credentials not set yet
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "Markdown"
    }

    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
    except Exception as e:
        print(f"  [Telegram Error] {e}")

if __name__ == "__main__":
    # Test
    send_telegram_msg("*Bot Test*: Live monitoring script initialized.")
