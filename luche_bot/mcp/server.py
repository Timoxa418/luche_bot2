"""
mcp/server.py — MCP (Model Context Protocol) сервер для LUCHE Bot.
Реализует JSON-RPC 2.0 поверх HTTP (FastAPI).
Позволяет внешним системам и AI-агентам управлять магазином.
"""

import asyncio
import json
import logging
from typing import Any, Dict, Optional
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
import uvicorn
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from mcp.tools import TOOLS, execute_tool
from bot.config import config

logger = logging.getLogger(__name__)
app = FastAPI(title="LUCHE MCP Server", version="1.0.0")


# ─────────────────────────────────────────────────────────────
#  JSON-RPC 2.0 обработчик
# ─────────────────────────────────────────────────────────────

def jsonrpc_response(result: Any, request_id: Any) -> Dict:
    return {"jsonrpc": "2.0", "result": result, "id": request_id}


def jsonrpc_error(code: int, message: str, request_id: Any) -> Dict:
    return {
        "jsonrpc": "2.0",
        "error": {"code": code, "message": message},
        "id": request_id
    }


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    """
    Единственный endpoint MCP сервера.
    Принимает JSON-RPC 2.0 запросы.

    Методы:
    - mcp.list_tools    — список доступных инструментов
    - mcp.call_tool     — вызов инструмента
    """
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            jsonrpc_error(-32700, "Parse error", None),
            status_code=400
        )

    req_id = body.get("id")
    method = body.get("method", "")
    params = body.get("params", {})

    # ── mcp.list_tools ─────────────────────────────────────────
    if method == "mcp.list_tools":
        tools_info = [
            {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool.get("parameters", {})
            }
            for tool in TOOLS
        ]
        return JSONResponse(jsonrpc_response({"tools": tools_info}, req_id))

    # ── mcp.call_tool ──────────────────────────────────────────
    elif method == "mcp.call_tool":
        tool_name = params.get("name")
        tool_params = params.get("parameters", {})

        if not tool_name:
            return JSONResponse(
                jsonrpc_error(-32602, "Missing tool name", req_id)
            )

        result = await execute_tool(tool_name, tool_params)
        if result.get("error"):
            return JSONResponse(
                jsonrpc_error(-32000, result["error"], req_id)
            )
        return JSONResponse(jsonrpc_response(result, req_id))

    else:
        return JSONResponse(
            jsonrpc_error(-32601, f"Method not found: {method}", req_id)
        )


@app.get("/health")
async def health():
    return {"status": "ok", "service": "LUCHE MCP Server"}


# ─────────────────────────────────────────────────────────────
#  Запуск сервера
# ─────────────────────────────────────────────────────────────

async def start_mcp_server():
    """Запускает MCP сервер как фоновую задачу."""
    cfg = uvicorn.Config(
        app=app,
        host=config.MCP_HOST,
        port=config.MCP_PORT,
        log_level="warning"
    )
    server = uvicorn.Server(cfg)
    logger.info(f"🔌 MCP сервер запущен на {config.MCP_HOST}:{config.MCP_PORT}")
    await server.serve()


if __name__ == "__main__":
    asyncio.run(start_mcp_server())
