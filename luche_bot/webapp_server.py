"""
webapp_server.py — FastAPI сервер для отдачи Web App и REST API.
Запускается параллельно с ботом.

Эндпоинты:
  GET  /webapp/*        — статика (index.html, style.css, app.js)
  GET  /api/products    — список товаров из БД
  GET  /api/products/{id} — конкретный товар
"""

import asyncio
import logging
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, FileResponse
import uvicorn
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from database.models import get_products, get_product
from bot.config import config

logger = logging.getLogger(__name__)

app = FastAPI(title="LUCHE Web App Server")

WEBAPP_DIR = Path(__file__).parent / "webapp"

# ── Статика ───────────────────────────────────────────────────
app.mount("/static", StaticFiles(directory=str(WEBAPP_DIR)), name="static")


@app.get("/webapp")
@app.get("/webapp/")
async def serve_webapp():
    return FileResponse(str(WEBAPP_DIR / "index.html"))


@app.get("/webapp/{filename}")
async def serve_webapp_file(filename: str):
    file_path = WEBAPP_DIR / filename
    if file_path.exists():
        return FileResponse(str(file_path))
    return JSONResponse({"error": "Not found"}, status_code=404)


# ── API товаров ────────────────────────────────────────────────

@app.get("/api/products")
async def api_products(category: str = None, in_stock: bool = True):
    """
    Возвращает список товаров.
    ?category=Худи&in_stock=true
    """
    products = await get_products(category=category, in_stock_only=in_stock)
    # Скрываем служебные поля
    clean = []
    for p in products:
        clean.append({
            "id":          p["id"],
            "name":        p["name"],
            "description": p.get("description", ""),
            "price":       p.get("price", 0),
            "image_url":   p.get("image_url", ""),
            "category":    p.get("category", ""),
            "in_stock":    bool(p.get("in_stock", 0)),
        })
    return JSONResponse({"products": clean, "count": len(clean)})


@app.get("/api/products/{product_id}")
async def api_product(product_id: str):
    product = await get_product(product_id)
    if not product:
        return JSONResponse({"error": "Not found"}, status_code=404)
    return JSONResponse({
        "id":          product["id"],
        "name":        product["name"],
        "description": product.get("description", ""),
        "price":       product.get("price", 0),
        "image_url":   product.get("image_url", ""),
        "category":    product.get("category", ""),
        "in_stock":    bool(product.get("in_stock", 0)),
    })


@app.get("/health")
async def health():
    return {"status": "ok"}


async def start_webapp_server(port: int = 8000):
    cfg = uvicorn.Config(app=app, host="0.0.0.0", port=port, log_level="warning")
    server = uvicorn.Server(cfg)
    logger.info(f"🌐 Web App сервер запущен на порту {port}")
    await server.serve()
