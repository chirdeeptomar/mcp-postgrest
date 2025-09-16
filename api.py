#!/usr/bin/env -S uv run python
"""
Minimal WebSocket wrapper for MCP PostgREST Server
Compatible with websockets 15.x
"""

import asyncio
import json
import logging
import sys

import websockets

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("minimal-mcp-server")

# Import your existing MCP server functions
try:
    from server import (
        postgrest,
        postgrest_aggregate,
        postgrest_count,
        postgrest_delete,
        postgrest_insert,
        postgrest_join,
        postgrest_rpc,
        postgrest_schema,
        postgrest_select,
        postgrest_status,
        postgrest_text_search,
        postgrest_update,
        postgrest_upsert,
    )
except ImportError:
    print("❌ Could not import server.py. Make sure it's in the same directory.")
    sys.exit(1)

# Tool mapping
TOOLS = {
    "postgrest_select": postgrest_select,
    "postgrest_insert": postgrest_insert,
    "postgrest_update": postgrest_update,
    "postgrest_delete": postgrest_delete,
    "postgrest_count": postgrest_count,
    "postgrest_aggregate": postgrest_aggregate,
    "postgrest_join": postgrest_join,
    "postgrest_rpc": postgrest_rpc,
    "postgrest_upsert": postgrest_upsert,
    "postgrest_text_search": postgrest_text_search,
    "postgrest_schema": postgrest_schema,
    "postgrest_status": postgrest_status,
}


async def handler(websocket):
    """Handle WebSocket connection (websockets 15.x compatible)"""
    try:
        client_addr = websocket.remote_address
        logger.info("Client connected from %s", client_addr)
    except Exception:
        logger.info("Client connected")

    try:
        async for message in websocket:
            try:
                # Parse JSON-RPC request
                request = json.loads(message)
                response = await process_request(request)
                await websocket.send(json.dumps(response))

            except json.JSONDecodeError:
                error_resp = make_error_response(None, -32700, "Parse error")
                await websocket.send(json.dumps(error_resp))

            except Exception as e:
                logger.error("Message processing error: %s", e)
                req_id = request.get("id") if "request" in locals() else None
                error_resp = make_error_response(req_id, -1, str(e))
                await websocket.send(json.dumps(error_resp))

    except websockets.exceptions.ConnectionClosed:
        logger.info("Client disconnected")
    except Exception as e:
        logger.error("Handler error: %s", e)


def make_error_response(request_id, code, message):
    """Create JSON-RPC error response"""
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": code, "message": message},
    }


def make_success_response(request_id, result):
    """Create JSON-RPC success response"""
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


async def process_request(request):
    """Process MCP JSON-RPC request"""
    req_id = request.get("id")
    method = request.get("method", "")
    params = request.get("params", {})

    logger.info("Method: %s, ID: %s", method, req_id)

    if method == "initialize":
        # Initialize PostgREST
        try:
            await postgrest.initialize()
            logger.info("PostgREST initialized")
        except Exception as e:
            logger.warning("PostgREST init warning: %s", e)

        result = {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "PostgREST MCP Server", "version": "1.0.0"},
        }
        return make_success_response(req_id, result)

    elif method == "tools/list":
        tools = [
            {"name": name, "description": f"Execute {name}"} for name in TOOLS.keys()
        ]
        return make_success_response(req_id, {"tools": tools})

    elif method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})

        if tool_name not in TOOLS:
            return make_error_response(req_id, -32601, f"Unknown tool: {tool_name}")

        try:
            logger.info("Calling %s with %s", tool_name, arguments)
            result = await TOOLS[tool_name](**arguments)

            # Format result for MCP
            mcp_result = {
                "content": [{"type": "text", "text": json.dumps(result, indent=2)}]
            }
            return make_success_response(req_id, mcp_result)

        except Exception as e:
            logger.error("Tool %s failed: %s", tool_name, e)
            return make_error_response(req_id, -1, str(e))

    else:
        return make_error_response(req_id, -32601, f"Unknown method: {method}")


async def main():
    """Start the minimal WebSocket server"""
    host = "localhost"
    port = 3001

    logger.info(
        "Starting WebSocket MCP Server for websockets %s", websockets.__version__
    )
    logger.info("Binding to %s:%s", host, port)

    # For websockets 15.x, use the updated API
    try:
        # websockets 15.x way
        async with websockets.serve(handler, host, port):
            logger.info("✅ MCP WebSocket server running on ws://%s:%s", host, port)
            logger.info("Ready for MCP connections from FastAPI client")
            logger.info("Press Ctrl+C to stop")

            # Keep server running indefinitely
            await asyncio.Future()

    except Exception as e:
        logger.error("Failed to start server: %s", e)
        # Try alternative binding method for different websockets versions
        try:
            logger.info("Trying alternative server startup...")
            server = await websockets.serve(handler, host, port)
            logger.info("✅ MCP WebSocket server running on ws://%s:%s", host, port)
            logger.info("Press Ctrl+C to stop")
            await server.wait_closed()
        except Exception as e2:
            logger.error("Alternative startup also failed: %s", e2)
            raise


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Server stopped by user")
    except Exception as e:
        logger.error("Fatal error: %s", e)
        import traceback

        traceback.print_exc()
        sys.exit(1)
