"""
Configuration initiale du budget PMO — MASI Trading Bot
"""

BUDGET_CONFIG = {
    "total_monthly_mad": 10000,  # MAD
    "allocations": {
        "infrastructure": 0.20,  # 20%
        "external_apis": 0.30,   # 30%
        "reserve": 0.50,         # 50%
    },
    "alert_threshold": 0.80,     # Alerte à 80%
    "negotiation_enabled": True,
}

# Telegram notifications (override via env vars)
TELEGRAM_CONFIG = {
    "bot_token": "",   # TELEGRAM_BOT_TOKEN env var
    "chat_id": "",     # TELEGRAM_CHAT_ID env var
}
