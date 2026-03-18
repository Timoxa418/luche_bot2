"""
database/models.py — Модели базы данных (SQLite + aiosqlite)
Таблицы: users, products, orders, order_items, cart
"""

import aiosqlite
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from bot.config import config


# ─────────────────────────────────────────────────────────────
#  Инициализация базы данных
# ─────────────────────────────────────────────────────────────

async def init_db():
    """Создаёт таблицы при первом запуске."""
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        await db.executescript("""
            PRAGMA journal_mode=WAL;

            -- Пользователи Telegram
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY,
                telegram_id   INTEGER UNIQUE NOT NULL,
                username      TEXT,
                first_name    TEXT,
                last_name     TEXT,
                phone         TEXT,
                full_name     TEXT,
                created_at    TEXT DEFAULT (datetime('now')),
                updated_at    TEXT DEFAULT (datetime('now'))
            );

            -- Товары (синхронизируются из МойСклад)
            CREATE TABLE IF NOT EXISTS products (
                id            TEXT PRIMARY KEY,       -- UUID из МойСклад
                name          TEXT NOT NULL,
                description   TEXT,
                price         REAL DEFAULT 0,
                image_url     TEXT,
                category      TEXT,
                in_stock      INTEGER DEFAULT 1,
                quantity      REAL DEFAULT 0,
                moysklad_id   TEXT UNIQUE,
                meta          TEXT,                   -- JSON с доп. данными
                created_at    TEXT DEFAULT (datetime('now')),
                updated_at    TEXT DEFAULT (datetime('now'))
            );

            -- Заказы
            CREATE TABLE IF NOT EXISTS orders (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id       INTEGER NOT NULL REFERENCES users(telegram_id),
                status        TEXT DEFAULT 'new',     -- new/paid/processing/done/cancelled
                total_amount  REAL DEFAULT 0,
                full_name     TEXT,
                phone         TEXT,
                payment_id    TEXT,                   -- Telegram payment charge ID
                moysklad_id   TEXT,                   -- ID заказа в МойСклад
                notes         TEXT,
                created_at    TEXT DEFAULT (datetime('now')),
                updated_at    TEXT DEFAULT (datetime('now'))
            );

            -- Позиции заказа
            CREATE TABLE IF NOT EXISTS order_items (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id      INTEGER NOT NULL REFERENCES orders(id),
                product_id    TEXT NOT NULL REFERENCES products(id),
                product_name  TEXT NOT NULL,
                quantity      INTEGER NOT NULL DEFAULT 1,
                price         REAL NOT NULL,
                total         REAL NOT NULL
            );

            -- Корзина
            CREATE TABLE IF NOT EXISTS cart (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id       INTEGER NOT NULL,
                product_id    TEXT NOT NULL REFERENCES products(id),
                quantity      INTEGER NOT NULL DEFAULT 1,
                added_at      TEXT DEFAULT (datetime('now')),
                UNIQUE(user_id, product_id)
            );
        """)
        await db.commit()
    print("✅ База данных инициализирована")


# ─────────────────────────────────────────────────────────────
#  USERS
# ─────────────────────────────────────────────────────────────

async def upsert_user(telegram_id: int, username: str = None,
                      first_name: str = None, last_name: str = None) -> None:
    """Создаёт или обновляет пользователя."""
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        await db.execute("""
            INSERT INTO users (telegram_id, username, first_name, last_name, updated_at)
            VALUES (?, ?, ?, ?, datetime('now'))
            ON CONFLICT(telegram_id) DO UPDATE SET
                username   = excluded.username,
                first_name = excluded.first_name,
                last_name  = excluded.last_name,
                updated_at = datetime('now')
        """, (telegram_id, username, first_name, last_name))
        await db.commit()


async def get_user(telegram_id: int) -> Optional[Dict]:
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def update_user_contacts(telegram_id: int, full_name: str, phone: str) -> None:
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        await db.execute("""
            UPDATE users SET full_name=?, phone=?, updated_at=datetime('now')
            WHERE telegram_id=?
        """, (full_name, phone, telegram_id))
        await db.commit()


# ─────────────────────────────────────────────────────────────
#  PRODUCTS
# ─────────────────────────────────────────────────────────────

async def upsert_product(product: Dict) -> None:
    """Создаёт или обновляет товар."""
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        await db.execute("""
            INSERT INTO products
                (id, name, description, price, image_url, category, in_stock, quantity, moysklad_id, meta, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,datetime('now'))
            ON CONFLICT(id) DO UPDATE SET
                name        = excluded.name,
                description = excluded.description,
                price       = excluded.price,
                image_url   = excluded.image_url,
                category    = excluded.category,
                in_stock    = excluded.in_stock,
                quantity    = excluded.quantity,
                meta        = excluded.meta,
                updated_at  = datetime('now')
        """, (
            product["id"], product["name"], product.get("description", ""),
            product.get("price", 0), product.get("image_url", ""),
            product.get("category", ""), product.get("in_stock", 1),
            product.get("quantity", 0), product.get("moysklad_id"),
            json.dumps(product.get("meta", {}), ensure_ascii=False)
        ))
        await db.commit()


async def get_products(category: str = None, in_stock_only: bool = True) -> List[Dict]:
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        query = "SELECT * FROM products WHERE 1=1"
        params = []
        if in_stock_only:
            query += " AND in_stock=1"
        if category:
            query += " AND category=?"
            params.append(category)
        query += " ORDER BY name"
        async with db.execute(query, params) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]


async def get_product(product_id: str) -> Optional[Dict]:
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM products WHERE id=?", (product_id,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def get_products_count() -> int:
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM products") as cur:
            row = await cur.fetchone()
            return row[0]


# ─────────────────────────────────────────────────────────────
#  CART
# ─────────────────────────────────────────────────────────────

async def cart_add(user_id: int, product_id: str, quantity: int = 1) -> None:
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        await db.execute("""
            INSERT INTO cart (user_id, product_id, quantity)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, product_id) DO UPDATE SET
                quantity = quantity + excluded.quantity
        """, (user_id, product_id, quantity))
        await db.commit()


async def cart_update(user_id: int, product_id: str, quantity: int) -> None:
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        if quantity <= 0:
            await db.execute(
                "DELETE FROM cart WHERE user_id=? AND product_id=?",
                (user_id, product_id)
            )
        else:
            await db.execute(
                "UPDATE cart SET quantity=? WHERE user_id=? AND product_id=?",
                (quantity, user_id, product_id)
            )
        await db.commit()


async def cart_remove(user_id: int, product_id: str) -> None:
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        await db.execute(
            "DELETE FROM cart WHERE user_id=? AND product_id=?",
            (user_id, product_id)
        )
        await db.commit()


async def cart_clear(user_id: int) -> None:
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        await db.execute("DELETE FROM cart WHERE user_id=?", (user_id,))
        await db.commit()


async def get_cart(user_id: int) -> List[Dict]:
    """Возвращает корзину с данными товаров."""
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT c.product_id, c.quantity,
                   p.name, p.price, p.image_url,
                   (c.quantity * p.price) AS total
            FROM cart c
            JOIN products p ON p.id = c.product_id
            WHERE c.user_id=?
        """, (user_id,)) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]


# ─────────────────────────────────────────────────────────────
#  ORDERS
# ─────────────────────────────────────────────────────────────

async def create_order(user_id: int, full_name: str, phone: str,
                       items: List[Dict], total: float) -> int:
    """Создаёт заказ и позиции. Возвращает ID заказа."""
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        cur = await db.execute("""
            INSERT INTO orders (user_id, full_name, phone, total_amount, status)
            VALUES (?, ?, ?, ?, 'new')
        """, (user_id, full_name, phone, total))
        order_id = cur.lastrowid

        for item in items:
            await db.execute("""
                INSERT INTO order_items (order_id, product_id, product_name, quantity, price, total)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (order_id, item["product_id"], item["name"],
                  item["quantity"], item["price"], item["total"]))

        await db.commit()
        return order_id


async def update_order_status(order_id: int, status: str,
                              payment_id: str = None) -> None:
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        if payment_id:
            await db.execute(
                "UPDATE orders SET status=?, payment_id=?, updated_at=datetime('now') WHERE id=?",
                (status, payment_id, order_id)
            )
        else:
            await db.execute(
                "UPDATE orders SET status=?, updated_at=datetime('now') WHERE id=?",
                (status, order_id)
            )
        await db.commit()


async def get_order(order_id: int) -> Optional[Dict]:
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM orders WHERE id=?", (order_id,)) as cur:
            row = await cur.fetchone()
            if not row:
                return None
            order = dict(row)

        async with db.execute(
            "SELECT * FROM order_items WHERE order_id=?", (order_id,)
        ) as cur:
            items = await cur.fetchall()
            order["items"] = [dict(i) for i in items]
        return order


async def get_orders(status: str = None, limit: int = 20) -> List[Dict]:
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        query = "SELECT * FROM orders"
        params = []
        if status:
            query += " WHERE status=?"
            params.append(status)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        async with db.execute(query, params) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]


async def get_stats() -> Dict:
    """Статистика для админ-панели."""
    async with aiosqlite.connect(config.DATABASE_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM orders") as cur:
            total_orders = (await cur.fetchone())[0]
        async with db.execute(
            "SELECT COUNT(*) FROM orders WHERE status='paid'"
        ) as cur:
            paid_orders = (await cur.fetchone())[0]
        async with db.execute(
            "SELECT COALESCE(SUM(total_amount),0) FROM orders WHERE status='paid'"
        ) as cur:
            revenue = (await cur.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM users") as cur:
            users = (await cur.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM products WHERE in_stock=1") as cur:
            products = (await cur.fetchone())[0]
        return {
            "total_orders": total_orders,
            "paid_orders": paid_orders,
            "revenue": revenue,
            "users": users,
            "products": products
        }
