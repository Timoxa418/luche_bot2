"""
services/moysklad_api.py — Интеграция с МойСклад API
Документация: https://dev.moysklad.ru/doc/api/remap/1.2/
"""

import aiohttp
import asyncio
import logging
from typing import List, Dict, Optional, Any
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from bot.config import config

logger = logging.getLogger(__name__)


class MoySkladAPI:
    """Клиент для работы с МойСклад JSON API v1.2."""

    def __init__(self):
        self.base_url = config.MOYSKLAD_BASE_URL
        self.token = config.MOYSKLAD_API_TOKEN
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bearer {self.token}",
                    "Accept-Encoding": "gzip",
                    "Content-Type": "application/json;charset=utf-8"
                },
                timeout=aiohttp.ClientTimeout(total=30)
            )
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    async def _request(self, method: str, endpoint: str,
                       params: Dict = None, data: Dict = None) -> Any:
        """Универсальный метод запроса к API."""
        session = await self._get_session()
        url = f"{self.base_url}{endpoint}"
        try:
            async with session.request(
                method, url, params=params, json=data
            ) as resp:
                if resp.status == 200 or resp.status == 201:
                    return await resp.json()
                else:
                    text = await resp.text()
                    logger.error(f"МойСклад API ошибка {resp.status}: {text[:200]}")
                    return None
        except aiohttp.ClientError as e:
            logger.error(f"МойСклад API сетевая ошибка: {e}")
            return None

    # ─────────────────────────────────────────────────────────
    #  Товары (Assortment)
    # ─────────────────────────────────────────────────────────

    async def get_assortment(self, offset: int = 0, limit: int = 100) -> Optional[Dict]:
        """
        GET /entity/assortment — список всех товаров и модификаций.
        Возвращает сырой ответ API.
        """
        return await self._request("GET", "/entity/assortment", params={
            "offset": offset,
            "limit": limit,
            "expand": "images",
            "filter": "archived=false"
        })

    async def get_all_products(self) -> List[Dict]:
        """Загружает ВСЕ товары постранично."""
        products = []
        offset = 0
        limit = 100

        while True:
            data = await self.get_assortment(offset=offset, limit=limit)
            if not data or "rows" not in data:
                break

            rows = data["rows"]
            products.extend(rows)

            # Проверяем, есть ли ещё страницы
            meta = data.get("meta", {})
            total = meta.get("size", 0)
            offset += limit
            if offset >= total:
                break

            await asyncio.sleep(0.2)  # Не спамим API

        return products

    async def get_product_images(self, product_id: str) -> List[str]:
        """
        GET /entity/product/{id}/images — изображения товара.
        Возвращает список URL изображений.
        """
        data = await self._request("GET", f"/entity/product/{product_id}/images")
        if not data or "rows" not in data:
            return []

        urls = []
        for img in data["rows"]:
            meta = img.get("meta", {})
            href = meta.get("href", "")
            # Для скачивания изображения нужна авторизация — возвращаем href
            if href:
                urls.append(href)
        return urls

    async def get_stock(self) -> Dict[str, float]:
        """
        GET /report/stock/all — остатки по всем товарам.
        Возвращает dict: {moysklad_id: quantity}
        """
        data = await self._request("GET", "/report/stock/all", params={
            "limit": 1000,
            "groupBy": "product"
        })
        if not data or "rows" not in data:
            return {}

        stock = {}
        for row in data["rows"]:
            href = row.get("meta", {}).get("href", "")
            # Извлекаем ID из href
            product_id = href.split("/")[-1] if "/" in href else ""
            if product_id:
                stock[product_id] = row.get("stock", 0)
        return stock

    # ─────────────────────────────────────────────────────────
    #  Заказы
    # ─────────────────────────────────────────────────────────

    async def create_customer_order(self, order_data: Dict) -> Optional[Dict]:
        """
        POST /entity/customerorder — создаёт заказ покупателя в МойСклад.
        """
        return await self._request("POST", "/entity/customerorder", data=order_data)

    async def get_customer_orders(self, limit: int = 20) -> Optional[Dict]:
        """GET /entity/customerorder — список заказов."""
        return await self._request("GET", "/entity/customerorder", params={
            "limit": limit,
            "order": "moment,desc"
        })

    async def get_organization(self) -> Optional[Dict]:
        """Получает организацию (нужна для создания заказов)."""
        data = await self._request("GET", "/entity/organization")
        if data and "rows" in data and data["rows"]:
            return data["rows"][0]
        return None

    # ─────────────────────────────────────────────────────────
    #  Вспомогательные методы
    # ─────────────────────────────────────────────────────────

    def parse_price(self, product: Dict) -> float:
        """Извлекает цену продажи из товара."""
        sale_prices = product.get("salePrices", [])
        for p in sale_prices:
            if p.get("priceType", {}).get("name") == "Цена продажи":
                return p.get("value", 0) / 100  # МойСклад хранит в копейках
        # Берём первую цену если нет "Цена продажи"
        if sale_prices:
            return sale_prices[0].get("value", 0) / 100
        return 0.0

    def parse_image_url(self, product: Dict) -> str:
        """Извлекает URL первого изображения."""
        images = product.get("images", {})
        rows = images.get("rows", []) if isinstance(images, dict) else []
        if rows:
            meta = rows[0].get("meta", {})
            return meta.get("downloadHref", meta.get("href", ""))
        return ""

    def parse_category(self, product: Dict) -> str:
        """Извлекает название категории."""
        folder = product.get("productFolder", {})
        return folder.get("name", "") if folder else ""

    def normalize_product(self, raw: Dict) -> Dict:
        """
        Преобразует сырой ответ МойСклад в нормализованный формат.
        """
        product_id = raw.get("id", "")
        name = raw.get("name", "Без названия")
        description = raw.get("description", "")
        price = self.parse_price(raw)
        image_url = self.parse_image_url(raw)
        category = self.parse_category(raw)

        return {
            "id": product_id,
            "name": name,
            "description": description,
            "price": price,
            "image_url": image_url,
            "category": category,
            "in_stock": 1,   # обновляется отдельно через get_stock
            "quantity": 0,
            "moysklad_id": product_id,
            "meta": {
                "href": raw.get("meta", {}).get("href", ""),
                "type": raw.get("meta", {}).get("type", "product")
            }
        }

    async def build_order_payload(self, order_id: int, user_full_name: str,
                                   items: List[Dict], org_id: str) -> Dict:
        """Формирует payload для создания заказа в МойСклад."""
        positions = []
        for item in items:
            moysklad_href = f"{self.base_url}/entity/product/{item['product_id']}"
            positions.append({
                "quantity": item["quantity"],
                "price": int(item["price"] * 100),  # в копейках
                "assortment": {
                    "meta": {
                        "href": moysklad_href,
                        "type": "product",
                        "mediaType": "application/json"
                    }
                }
            })

        return {
            "organization": {
                "meta": {
                    "href": f"{self.base_url}/entity/organization/{org_id}",
                    "type": "organization",
                    "mediaType": "application/json"
                }
            },
            "description": f"Заказ #{order_id} от {user_full_name} (Telegram)",
            "positions": positions
        }


# Синглтон
moysklad = MoySkladAPI()
