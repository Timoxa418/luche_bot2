"""
services/sync_service.py — Сервис синхронизации товаров с МойСклад.
Запускается автоматически каждые N минут и вручную из админ-панели.
"""

import asyncio
import logging
from datetime import datetime
from typing import Tuple
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from services.moysklad_api import moysklad
from database.models import upsert_product, get_products_count
from bot.config import config

logger = logging.getLogger(__name__)

_last_sync: str = "никогда"
_sync_lock = asyncio.Lock()


async def sync_products() -> Tuple[int, int]:
    """
    Синхронизирует товары из МойСклад в локальную БД.
    Возвращает (кол-во обновлённых, кол-во ошибок).
    """
    global _last_sync

    async with _sync_lock:
        logger.info("🔄 Запуск синхронизации с МойСклад...")
        updated = 0
        errors = 0

        try:
            # 1. Получаем остатки
            stock = await moysklad.get_stock()
            logger.info(f"📦 Получено остатков: {len(stock)}")

            # 2. Получаем все товары
            raw_products = await moysklad.get_all_products()
            logger.info(f"📋 Получено товаров из МойСклад: {len(raw_products)}")

            # 3. Сохраняем в БД
            for raw in raw_products:
                try:
                    product = moysklad.normalize_product(raw)
                    pid = product["id"]

                    # Обновляем остатки
                    qty = stock.get(pid, 0)
                    product["quantity"] = qty
                    product["in_stock"] = 1 if qty > 0 else 0

                    await upsert_product(product)
                    updated += 1
                except Exception as e:
                    logger.warning(f"Ошибка обработки товара: {e}")
                    errors += 1

            _last_sync = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
            logger.info(f"✅ Синхронизация завершена: обновлено {updated}, ошибок {errors}")

        except Exception as e:
            logger.error(f"❌ Критическая ошибка синхронизации: {e}")
            errors += 1

        return updated, errors


def get_last_sync() -> str:
    return _last_sync


async def start_auto_sync():
    """Фоновая задача — синхронизирует каждые SYNC_INTERVAL секунд."""
    logger.info(f"⏱️ Автосинхронизация запущена (каждые {config.SYNC_INTERVAL} сек.)")
    # Первая синхронизация при запуске
    await sync_products()

    while True:
        await asyncio.sleep(config.SYNC_INTERVAL)
        await sync_products()
