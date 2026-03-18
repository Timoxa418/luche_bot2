"""
mcp/tools.py — Инструменты MCP сервера.
Каждый инструмент — это async функция с описанием параметров.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from services.moysklad_api import moysklad
from services.sync_service import sync_products
from database.models import get_orders, get_order, get_products, create_order
from typing import Dict, Any


# ─────────────────────────────────────────────────────────────
#  Описание инструментов (схема для клиентов)
# ─────────────────────────────────────────────────────────────

TOOLS = [
    {
        "name": "get_products_from_moysklad",
        "description": "Получить список товаров напрямую из МойСклад API (без кэша).",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Максимум товаров (по умолчанию 50)", "default": 50}
            }
        }
    },
    {
        "name": "sync_products",
        "description": "Запустить синхронизацию товаров из МойСклад в локальную базу данных.",
        "parameters": {"type": "object", "properties": {}}
    },
    {
        "name": "get_products",
        "description": "Получить товары из локальной базы данных.",
        "parameters": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "description": "Фильтр по категории"},
                "in_stock_only": {"type": "boolean", "description": "Только товары в наличии", "default": True}
            }
        }
    },
    {
        "name": "get_orders",
        "description": "Получить список заказов.",
        "parameters": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "description": "Фильтр по статусу: new/paid/processing/done/cancelled"
                },
                "limit": {"type": "integer", "default": 20}
            }
        }
    },
    {
        "name": "get_order",
        "description": "Получить детали конкретного заказа по ID.",
        "parameters": {
            "type": "object",
            "required": ["order_id"],
            "properties": {
                "order_id": {"type": "integer", "description": "ID заказа"}
            }
        }
    },
    {
        "name": "create_order",
        "description": "Создать новый заказ вручную.",
        "parameters": {
            "type": "object",
            "required": ["user_id", "full_name", "phone", "items"],
            "properties": {
                "user_id": {"type": "integer"},
                "full_name": {"type": "string"},
                "phone": {"type": "string"},
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "product_id": {"type": "string"},
                            "name": {"type": "string"},
                            "quantity": {"type": "integer"},
                            "price": {"type": "number"},
                            "total": {"type": "number"}
                        }
                    }
                },
                "total": {"type": "number"}
            }
        }
    }
]


# ─────────────────────────────────────────────────────────────
#  Исполнение инструментов
# ─────────────────────────────────────────────────────────────

async def execute_tool(name: str, params: Dict) -> Dict[str, Any]:
    """Диспетчер вызова инструментов."""

    if name == "get_products_from_moysklad":
        limit = params.get("limit", 50)
        raw = await moysklad.get_all_products()
        products = [moysklad.normalize_product(p) for p in raw[:limit]]
        return {"products": products, "count": len(products)}

    elif name == "sync_products":
        updated, errors = await sync_products()
        return {"updated": updated, "errors": errors, "success": errors == 0}

    elif name == "get_products":
        category = params.get("category")
        in_stock = params.get("in_stock_only", True)
        products = await get_products(category=category, in_stock_only=in_stock)
        return {"products": products, "count": len(products)}

    elif name == "get_orders":
        status = params.get("status")
        limit = params.get("limit", 20)
        orders = await get_orders(status=status, limit=limit)
        return {"orders": orders, "count": len(orders)}

    elif name == "get_order":
        order_id = params.get("order_id")
        if not order_id:
            return {"error": "Требуется order_id"}
        order = await get_order(order_id)
        if not order:
            return {"error": f"Заказ #{order_id} не найден"}
        return {"order": order}

    elif name == "create_order":
        try:
            items = params.get("items", [])
            total = params.get("total", sum(i.get("total", 0) for i in items))
            order_id = await create_order(
                user_id=params["user_id"],
                full_name=params["full_name"],
                phone=params["phone"],
                items=items,
                total=total
            )
            return {"order_id": order_id, "success": True}
        except Exception as e:
            return {"error": str(e)}

    else:
        return {"error": f"Инструмент '{name}' не найден"}
