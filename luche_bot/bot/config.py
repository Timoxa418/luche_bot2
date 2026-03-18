"""
config.py — Конфигурация проекта LUCHE Bot
Загружает переменные окружения из .env файла
"""

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # ── Telegram ───────────────────────────────────────────────
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
    ADMIN_ID: int = int(os.getenv("ADMIN_ID", "1329748303"))
    PAYMENT_PROVIDER_TOKEN: str = os.getenv("PAYMENT_PROVIDER_TOKEN", "")
    WEBAPP_URL: str = os.getenv("WEBAPP_URL", "https://yourdomain.com/webapp")

    # ── МойСклад ───────────────────────────────────────────────
    MOYSKLAD_API_TOKEN: str = os.getenv("MOYSKLAD_API_TOKEN", "")
    MOYSKLAD_BASE_URL: str = "https://api.moysklad.ru/api/remap/1.2"
    MOYSKLAD_ORG_ID: str = os.getenv("MOYSKLAD_ORG_ID", "")

    # ── База данных ────────────────────────────────────────────
    DATABASE_PATH: str = os.getenv("DATABASE_PATH", "./luche.db")

    # ── Синхронизация ──────────────────────────────────────────
    SYNC_INTERVAL: int = int(os.getenv("SYNC_INTERVAL", "300"))  # 5 минут

    # ── MCP сервер ─────────────────────────────────────────────
    MCP_HOST: str = "0.0.0.0"
    MCP_PORT: int = 8080

    # ── Валюта ─────────────────────────────────────────────────
    CURRENCY: str = "RUB"
    CURRENCY_SYMBOL: str = "₽"


config = Config()
