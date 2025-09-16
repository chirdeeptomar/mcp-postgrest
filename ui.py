#!/usr/bin/env python3
"""
FastAPI MCP PostgREST Client with Gemini Integration

A web-based client that uses Gemini AI to convert natural language queries
into MCP PostgREST operations.
"""

import json
import logging
import os
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

import httpx
import websockets
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mcp-client")

# Initialize FastAPI app
app = FastAPI(
    title="MCP PostgREST Client",
    description="Natural language interface to PostgREST via MCP",
)

# Templates
templates = Jinja2Templates(directory="templates")

# Global variables for connection management
active_connections: Dict[str, WebSocket] = {}
mcp_connections: Dict[str, websockets.ClientProtocol] = {}


class QueryRequest(BaseModel):
    query: str
    gemini_api_key: str
    mcp_server_url: str = "ws://localhost:3001"


class MCPRequest(BaseModel):
    tool: str
    parameters: Dict[str, Any]


class Message(BaseModel):
    id: str
    type: str
    content: str
    data: Optional[Dict[str, Any]] = None
    timestamp: str


class GeminiClient:
    """Client for interacting with Google Gemini API"""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    async def convert_to_mcp_call(self, query: str) -> Dict[str, Any]:
        """Convert natural language query to MCP tool call using Gemini"""

        system_prompt = """You are an expert at converting natural language queries into PostgREST MCP tool calls. 

            IMPORTANT: Analyze the user's intent carefully and choose the CORRECT tool based on the action they want to perform.

            Available MCP tools and when to use them:

            1. postgrest_select - Use for READING/QUERYING data
            - Keywords: "show", "get", "find", "list", "display", "select", "what", "which", "how many"
            - Parameters: table (str), select (str, default "*"), filter (dict), order (str), limit (int), offset (int)

            2. postgrest_insert - Use for CREATING/ADDING new records
            - Keywords: "insert", "add", "create", "new", "register"
            - Parameters: table (str), data (dict or list), select (str), prefer (str)

            3. postgrest_update - Use for MODIFYING existing records
            - Keywords: "update", "modify", "change", "set", "edit", "alter"
            - Parameters: table (str), data (dict), filter (dict), select (str)

            4. postgrest_delete - Use for REMOVING records
            - Keywords: "delete", "remove", "drop", "eliminate"
            - Parameters: table (str), filter (dict), select (str)

            5. postgrest_count - Use for COUNTING records
            - Keywords: "count", "how many", "total number", "quantity"
            - Parameters: table (str), filter (dict), count_type (str)

            6. postgrest_aggregate - Use for CALCULATIONS/STATISTICS
            - Keywords: "sum", "average", "avg", "min", "max", "total", "statistics"
            - Parameters: table (str), select (str), filter (dict), group_by (str)

            7. postgrest_text_search - Use for TEXT/CONTENT SEARCH
            - Keywords: "search", "find text", "contains", "search for"
            - Parameters: table (str), search_column (str), query (str), search_type (str)

            8. postgrest_schema - Use for DATABASE STRUCTURE
            - Keywords: "schema", "structure", "tables", "what tables", "database info"
            - Parameters: format_type (str)

            9. postgrest_status - Use for CONNECTION/HEALTH checks
            - Keywords: "status", "connection", "health", "is connected"
            - Parameters: none

            10. postgrest_rpc - Use for STORED PROCEDURES/FUNCTIONS
                - Keywords: "call function", "execute procedure", "run function"
                - Parameters: function_name (str), params (dict)

            11. postgrest_upsert - Use for INSERT OR UPDATE
                - Keywords: "upsert", "insert or update", "save"
                - Parameters: table (str), data (dict or list), conflict_columns (str)

            DECISION LOGIC:
            - If query asks for data/information → use postgrest_select
            - If query wants to add/create something → use postgrest_insert  
            - If query wants to modify existing data → use postgrest_update
            - If query wants to remove something → use postgrest_delete
            - If query asks "how many" or "count" → use postgrest_count
            - If query wants calculations → use postgrest_aggregate
            - If query searches for text content → use postgrest_text_search
            - If query asks about database structure → use postgrest_schema
            - If query checks system status → use postgrest_status

            Filter operators for filtering:
            - eq: equals
            - gt: greater than
            - gte: greater than or equal
            - lt: less than
            - lte: less than or equal
            - neq: not equal
            - like: pattern matching
            - ilike: case insensitive pattern matching
            - in: in list
            - is: is null/not null

            EXAMPLES BY INTENT:

            READING (postgrest_select):
            - "Show me all users" → {"tool": "postgrest_select", "parameters": {"table": "users"}}
            - "Get products where price > 100" → {"tool": "postgrest_select", "parameters": {"table": "products", "filter": {"price": {"gt": "100"}}}}
            - "List active customers" → {"tool": "postgrest_select", "parameters": {"table": "customers", "filter": {"status": {"eq": "active"}}}}

            CREATING (postgrest_insert):
            - "Add a new user named John" → {"tool": "postgrest_insert", "parameters": {"table": "users", "data": {"name": "John"}}}
            - "Create a product with name Laptop and price 999" → {"tool": "postgrest_insert", "parameters": {"table": "products", "data": {"name": "Laptop", "price": 999}}}
            - "Insert a new order" → {"tool": "postgrest_insert", "parameters": {"table": "orders", "data": {}}}

            UPDATING (postgrest_update):
            - "Update user ID 5 set name to Jane" → {"tool": "postgrest_update", "parameters": {"table": "users", "data": {"name": "Jane"}, "filter": {"id": {"eq": "5"}}}}
            - "Change product price to 150 where name is Laptop" → {"tool": "postgrest_update", "parameters": {"table": "products", "data": {"price": 150}, "filter": {"name": {"eq": "Laptop"}}}}
            - "Set all inactive users to active" → {"tool": "postgrest_update", "parameters": {"table": "users", "data": {"status": "active"}, "filter": {"status": {"eq": "inactive"}}}}

            DELETING (postgrest_delete):
            - "Delete user with ID 10" → {"tool": "postgrest_delete", "parameters": {"table": "users", "filter": {"id": {"eq": "10"}}}}
            - "Remove all expired products" → {"tool": "postgrest_delete", "parameters": {"table": "products", "filter": {"status": {"eq": "expired"}}}}

            COUNTING (postgrest_count):
            - "How many users are there?" → {"tool": "postgrest_count", "parameters": {"table": "users"}}
            - "Count active orders" → {"tool": "postgrest_count", "parameters": {"table": "orders", "filter": {"status": {"eq": "active"}}}}

            AGGREGATING (postgrest_aggregate):
            - "What's the total sales amount?" → {"tool": "postgrest_aggregate", "parameters": {"table": "orders", "select": "sum(total)"}}
            - "Average price of products by category" → {"tool": "postgrest_aggregate", "parameters": {"table": "products", "select": "avg(price)", "group_by": "category"}}

            SEARCHING (postgrest_text_search):
            - "Search for products containing laptop" → {"tool": "postgrest_text_search", "parameters": {"table": "products", "search_column": "name", "query": "laptop"}}
            - "Find articles about AI" → {"tool": "postgrest_text_search", "parameters": {"table": "articles", "search_column": "content", "query": "AI"}}

            OTHER TOOLS:
            - "Show me the database schema" → {"tool": "postgrest_schema", "parameters": {"format_type": "json"}}
            - "Check connection status" → {"tool": "postgrest_status", "parameters": {}}

            RESPOND WITH ONLY A VALID JSON OBJECT. NO EXPLANATIONS OR EXTRA TEXT.

            Format:
            {
            "tool": "tool_name",
            "parameters": {
                "param1": "value1",
                "param2": "value2"
            }
            }"""

        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    f"{self.base_url}/models/gemini-1.5-flash-latest:generateContent?key={self.api_key}",
                    json={
                        "contents": [
                            {
                                "parts": [
                                    {
                                        "text": f'{system_prompt}\n\nUser query: "{query}"'
                                    }
                                ]
                            }
                        ],
                        "generationConfig": {
                            "temperature": 0.1,
                            "maxOutputTokens": 1000,
                        },
                    },
                    headers={"Content-Type": "application/json"},
                    timeout=30.0,
                )

                if not response.is_success:
                    error_data = response.json()
                    raise HTTPException(
                        status_code=response.status_code,
                        detail=f"Gemini API error: {error_data}",
                    )

                data = response.json()
                generated_text = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                )

                if not generated_text:
                    raise HTTPException(
                        status_code=500, detail="No response from Gemini"
                    )

                # Clean and parse the JSON response
                cleaned_text = (
                    generated_text.replace("```json\n", "")
                    .replace("```\n", "")
                    .replace("```", "")
                    .strip()
                )

                try:
                    return json.loads(cleaned_text)
                except json.JSONDecodeError as e:
                    logger.error(f"Failed to parse Gemini response: {cleaned_text}")
                    raise HTTPException(
                        status_code=500, detail=f"Invalid JSON from Gemini: {str(e)}"
                    )

            except httpx.RequestError as e:
                logger.error(f"Gemini API request error: {e}")
                raise HTTPException(
                    status_code=500, detail=f"Gemini API request failed: {str(e)}"
                )


class MCPClient:
    """Client for connecting to MCP PostgREST server"""

    def __init__(self):
        self.connection: Optional[websockets.ClientProtocol] = None
        self.server_url: str = ""
        self.is_connected: bool = False
        self.request_counter: int = 0

    async def connect(self, server_url: str) -> bool:
        """Connect to MCP server"""
        try:
            self.server_url = server_url
            self.connection = await websockets.connect(server_url)

            # Send initialization message
            init_message = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "clientInfo": {"name": "FastAPI MCP Client", "version": "1.0.0"},
                },
            }

            await self.connection.send(json.dumps(init_message))
            response = await self.connection.recv()
            init_response = json.loads(response)

            if "result" in init_response:
                self.is_connected = True
                logger.info(f"Connected to MCP server at {server_url}")
                return True
            else:
                logger.error(f"MCP initialization failed: {init_response}")
                return False

        except Exception as e:
            logger.error(f"Failed to connect to MCP server: {e}")
            self.is_connected = False
            return False

    async def call_tool(self, tool: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Call MCP tool"""
        if not self.is_connected or not self.connection:
            raise Exception("Not connected to MCP server")

        self.request_counter += 1
        request = {
            "jsonrpc": "2.0",
            "id": self.request_counter,
            "method": "tools/call",
            "params": {"name": tool, "arguments": parameters},
        }

        try:
            await self.connection.send(json.dumps(request))
            response = await self.connection.recv()
            return json.loads(response)
        except Exception as e:
            logger.error(f"MCP tool call failed: {e}")
            raise Exception(f"Tool call failed: {str(e)}")

    async def disconnect(self):
        """Disconnect from MCP server"""
        if self.connection:
            await self.connection.close()
            self.connection = None
            self.is_connected = False


# Routes
@app.get("/", response_class=HTMLResponse)
async def get_index(request: Request):
    """Serve the main page"""
    return templates.TemplateResponse("index.html", {"request": request})


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time communication"""
    await websocket.accept()
    connection_id = str(uuid.uuid4())
    active_connections[connection_id] = websocket

    # Initialize MCP client for this connection
    mcp_client = MCPClient()
    gemini_client = None

    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            message_data = json.loads(data)

            message_type = message_data.get("type")

            if message_type == "connect_mcp":
                # Connect to MCP server
                server_url = message_data.get("server_url", "ws://localhost:3001")
                success = await mcp_client.connect(server_url)

                response = {
                    "type": "mcp_connection",
                    "success": success,
                    "message": "Connected to MCP server"
                    if success
                    else "Failed to connect to MCP server",
                }
                await websocket.send_text(json.dumps(response))

            elif message_type == "query":
                # Process natural language query
                query = message_data.get("query", "")
                gemini_api_key = message_data.get("gemini_api_key", "")

                if not gemini_api_key:
                    await websocket.send_text(
                        json.dumps(
                            {"type": "error", "message": "Gemini API key is required"}
                        )
                    )
                    continue

                if not mcp_client.is_connected:
                    await websocket.send_text(
                        json.dumps(
                            {"type": "error", "message": "Not connected to MCP server"}
                        )
                    )
                    continue

                try:
                    # Initialize Gemini client
                    if not gemini_client:
                        gemini_client = GeminiClient(gemini_api_key)

                    # Convert query using Gemini
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "processing",
                                "message": "Converting natural language to MCP call...",
                            }
                        )
                    )

                    mcp_call = await gemini_client.convert_to_mcp_call(query)

                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "mcp_call",
                                "tool": mcp_call["tool"],
                                "parameters": mcp_call["parameters"],
                            }
                        )
                    )

                    # Execute MCP tool call
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "processing",
                                "message": f"Executing {mcp_call['tool']}...",
                            }
                        )
                    )

                    result = await mcp_client.call_tool(
                        mcp_call["tool"], mcp_call["parameters"]
                    )

                    await websocket.send_text(
                        json.dumps({"type": "result", "data": result})
                    )

                except Exception as e:
                    logger.error(f"Query processing error: {e}")
                    await websocket.send_text(
                        json.dumps({"type": "error", "message": str(e)})
                    )

            elif message_type == "status":
                # Return status information
                status = {
                    "type": "status",
                    "mcp_connected": mcp_client.is_connected,
                    "mcp_url": mcp_client.server_url,
                }
                await websocket.send_text(json.dumps(status))

    except WebSocketDisconnect:
        logger.info(f"WebSocket {connection_id} disconnected")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        # Cleanup
        if connection_id in active_connections:
            del active_connections[connection_id]
        await mcp_client.disconnect()


@app.post("/api/query")
async def process_query(request: QueryRequest):
    """REST endpoint for processing queries"""
    try:
        # Initialize clients
        gemini_client = GeminiClient(request.gemini_api_key)
        mcp_client = MCPClient()

        # Connect to MCP server
        if not await mcp_client.connect(request.mcp_server_url):
            raise HTTPException(
                status_code=500, detail="Failed to connect to MCP server"
            )

        try:
            # Convert query using Gemini
            mcp_call = await gemini_client.convert_to_mcp_call(request.query)

            # Execute MCP tool call
            result = await mcp_client.call_tool(
                mcp_call["tool"], mcp_call["parameters"]
            )

            return {
                "success": True,
                "query": request.query,
                "mcp_call": mcp_call,
                "result": result,
            }

        finally:
            await mcp_client.disconnect()

    except Exception as e:
        logger.error(f"API query error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Health check
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


if __name__ == "__main__":
    import uvicorn

    # Create templates directory if it doesn't exist
    os.makedirs("templates", exist_ok=True)

    # Create the HTML template
    html_template = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>MCP PostgREST Client</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        .message-user { @apply bg-blue-50 border-l-4 border-blue-400; }
        .message-assistant { @apply bg-gray-50 border-l-4 border-gray-400; }
        .message-system { @apply bg-green-50 border-l-4 border-green-400; }
        .message-error { @apply bg-red-50 border-l-4 border-red-400; }
    </style>
</head>
<body class="bg-gray-100 h-screen flex flex-col">
    <!-- Header -->
    <div class="bg-white shadow-sm border-b p-4">
        <div class="flex items-center justify-between">
            <div class="flex items-center gap-3">
                <svg class="w-6 h-6 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 7v10c0 2.21 1.79 4 4 4h8c2.21 0 4-1.79 4-4V7M4 7V5c0-2.21 1.79-4 4-4h8c2.21 0 4 1.79 4 4v2M4 7h16"></path>
                </svg>
                <h1 class="text-xl font-semibold text-gray-800">MCP PostgREST Client</h1>
            </div>
            <div class="flex items-center gap-3">
                <div class="flex items-center gap-2">
                    <div id="connection-status" class="w-3 h-3 rounded-full bg-red-500"></div>
                    <span id="connection-text" class="text-sm text-red-600">Disconnected</span>
                </div>
                <button onclick="toggleSettings()" class="p-2 rounded-lg hover:bg-gray-100">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"></path>
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"></path>
                    </svg>
                </button>
            </div>
        </div>

        <!-- Settings Panel -->
        <div id="settings-panel" class="mt-4 p-4 bg-gray-50 rounded-lg border hidden">
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                    <label class="block text-sm font-medium text-gray-700 mb-2">MCP Server URL</label>
                    <input type="text" id="mcp-server-url" value="ws://localhost:3001" 
                           class="w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500">
                </div>
                <div>
                    <label class="block text-sm font-medium text-gray-700 mb-2">Gemini API Key</label>
                    <input type="password" id="gemini-api-key" placeholder="Enter your Gemini API key"
                           class="w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500">
                </div>
            </div>
            <div class="flex gap-2 mt-4">
                <button onclick="connectMCP()" class="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700">
                    Connect to MCP Server
                </button>
                <button onclick="toggleSettings()" class="px-4 py-2 bg-gray-600 text-white rounded-lg hover:bg-gray-700">
                    Close Settings
                </button>
            </div>
        </div>
    </div>

    <!-- Messages -->
    <div id="messages" class="flex-1 overflow-y-auto p-4 space-y-4">
        <div id="welcome-message" class="text-center py-12">
            <svg class="mx-auto w-12 h-12 text-gray-400 mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 7v10c0 2.21 1.79 4 4 4h8c2.21 0 4-1.79 4-4V7M4 7V5c0-2.21 1.79-4 4-4h8c2.21 0 4 1.79 4 4v2M4 7h16"></path>
            </svg>
            <h2 class="text-xl font-semibold text-gray-600 mb-2">Welcome to MCP PostgREST Client</h2>
            <p class="text-gray-500 mb-4">Use natural language to interact with your PostgREST database</p>
            <div class="bg-gray-50 rounded-lg p-4 max-w-md mx-auto">
                <h3 class="font-medium text-gray-700 mb-2">Example queries:</h3>
                <ul class="text-sm text-gray-600 space-y-1 text-left">
                    <li>• "Show me all users"</li>
                    <li>• "Get products where price > 100"</li>
                    <li>• "Count all orders from today"</li>
                    <li>• "Insert a new customer with name John"</li>
                    <li>• "Update user ID 5 set status to active"</li>
                </ul>
            </div>
        </div>
    </div>

    <!-- Input -->
    <div class="bg-white border-t p-4">
        <div class="flex gap-2">
            <textarea id="query-input" placeholder="Ask me anything about your database..." 
                      class="flex-1 px-4 py-3 border rounded-lg resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
                      rows="1" onkeypress="handleKeyPress(event)"></textarea>
            <button onclick="sendQuery()" id="send-button"
                    class="px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 flex items-center gap-2">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8"></path>
                </svg>
            </button>
        </div>
        <div id="status-messages" class="mt-2 text-sm"></div>
    </div>

    <script>
        let socket = null;
        let isConnected = false;
        let mcpConnected = false;

        // Connect to WebSocket
        function connectWebSocket() {
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            socket = new WebSocket(`${protocol}//${window.location.host}/ws`);
            
            socket.onopen = () => {
                console.log('WebSocket connected');
                isConnected = true;
                updateConnectionStatus();
            };
            
            socket.onmessage = (event) => {
                const data = JSON.parse(event.data);
                handleMessage(data);
            };
            
            socket.onclose = () => {
                console.log('WebSocket disconnected');
                isConnected = false;
                mcpConnected = false;
                updateConnectionStatus();
                
                // Try to reconnect after 3 seconds
                setTimeout(connectWebSocket, 3000);
            };
            
            socket.onerror = (error) => {
                console.error('WebSocket error:', error);
                addMessage('error', 'WebSocket connection error');
            };
        }

        function handleMessage(data) {
            switch(data.type) {
                case 'mcp_connection':
                    mcpConnected = data.success;
                    updateConnectionStatus();
                    addMessage('system', data.message);
                    break;
                case 'processing':
                    addMessage('system', data.message);
                    break;
                case 'mcp_call':
                    addMessage('assistant', `Executing: ${data.tool}`, data.parameters);
                    break;
                case 'result':
                    addMessage('assistant', 'Query result:', data.data);
                    break;
                case 'error':
                    addMessage('error', data.message);
                    break;
                case 'status':
                    mcpConnected = data.mcp_connected;
                    updateConnectionStatus();
                    break;
            }
        }

        function updateConnectionStatus() {
            const statusDot = document.getElementById('connection-status');
            const statusText = document.getElementById('connection-text');
            const statusMessages = document.getElementById('status-messages');
            
            let messages = [];
            
            if (!isConnected) {
                statusDot.className = 'w-3 h-3 rounded-full bg-red-500';
                statusText.textContent = 'Disconnected';
                statusText.className = 'text-sm text-red-600';
                messages.push('⚠️ WebSocket disconnected');
            } else if (!mcpConnected) {
                statusDot.className = 'w-3 h-3 rounded-full bg-yellow-500';
                statusText.textContent = 'Connected (MCP not ready)';
                statusText.className = 'text-sm text-yellow-600';
                messages.push('⚠️ Please connect to MCP server');
            } else {
                statusDot.className = 'w-3 h-3 rounded-full bg-green-500';
                statusText.textContent = 'Connected';
                statusText.className = 'text-sm text-green-600';
            }
            
            const geminiKey = document.getElementById('gemini-api-key').value;
            if (!geminiKey) {
                messages.push('⚠️ Please provide Gemini API key');
            }
            
            statusMessages.innerHTML = messages.map(msg => `<p class="text-orange-600">${msg}</p>`).join('');
            
            // Update send button state
            const sendButton = document.getElementById('send-button');
            sendButton.disabled = !isConnected || !mcpConnected || !geminiKey;
        }

        function toggleSettings() {
            const panel = document.getElementById('settings-panel');
            panel.classList.toggle('hidden');
        }

        function connectMCP() {
            if (!socket || socket.readyState !== WebSocket.OPEN) {
                addMessage('error', 'WebSocket not connected');
                return;
            }
            
            const serverUrl = document.getElementById('mcp-server-url').value;
            socket.send(JSON.stringify({
                type: 'connect_mcp',
                server_url: serverUrl
            }));
        }

        function addMessage(type, content, data = null) {
            const messagesDiv = document.getElementById('messages');
            const welcomeMessage = document.getElementById('welcome-message');
            
            if (welcomeMessage) {
                welcomeMessage.remove();
            }
            
            const messageDiv = document.createElement('div');
            messageDiv.className = `p-4 rounded-lg message-${type}`;
            
            const timestamp = new Date().toLocaleTimeString();
            const icon = getMessageIcon(type);
            
            let messageContent = `
                <div class="flex items-start gap-3">
                    <div class="flex-shrink-0 mt-0.5">${icon}</div>
                    <div class="flex-1">
                        <div class="flex items-center gap-2 mb-1">
                            <span class="font-medium text-sm text-gray-600 capitalize">${type}</span>
                            <span class="text-xs text-gray-400">${timestamp}</span>
                        </div>
                        <div class="text-gray-800">
                            <pre class="whitespace-pre-wrap font-sans">${content}</pre>
            `;
            
            if (data) {
                messageContent += `<pre class="bg-gray-100 p-3 rounded text-sm overflow-x-auto mt-2">${JSON.stringify(data, null, 2)}</pre>`;
            }
            
            messageContent += `
                        </div>
                    </div>
                </div>
            `;
            
            messageDiv.innerHTML = messageContent;
            messagesDiv.appendChild(messageDiv);
            messagesDiv.scrollTop = messagesDiv.scrollHeight;
        }

        function getMessageIcon(type) {
            switch(type) {
                case 'user': return '👤';
                case 'assistant': return '🤖';
                case 'system': return '📡';
                case 'error': return '❌';
                default: return 'ℹ️';
            }
        }

        function sendQuery() {
            const queryInput = document.getElementById('query-input');
            const geminiKey = document.getElementById('gemini-api-key').value;
            const query = queryInput.value.trim();
            
            if (!query || !socket || socket.readyState !== WebSocket.OPEN || !mcpConnected || !geminiKey) {
                return;
            }
            
            addMessage('user', query);
            queryInput.value = '';
            
            socket.send(JSON.stringify({
                type: 'query',
                query: query,
                gemini_api_key: geminiKey
            }));
        }

        function handleKeyPress(event) {
            if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault();
                sendQuery();
            }
        }

        // Watch for changes in Gemini API key
        document.getElementById('gemini-api-key').addEventListener('input', updateConnectionStatus);

        // Initialize
        document.addEventListener('DOMContentLoaded', () => {
            connectWebSocket();
            updateConnectionStatus();
        });
    </script>
</body>
</html>"""

    # Write the template file
    with open("templates/index.html", "w") as f:
        f.write(html_template)

    print("🚀 Starting MCP PostgREST Client with Gemini")
    print("📝 Make sure to:")
    print("   1. Get your Gemini API key from https://makersuite.google.com/app/apikey")
    print("   2. Start your MCP PostgREST server")
    print("   3. Open http://localhost:8001 in your browser")
    print()

    uvicorn.run("ui:app", host="0.0.0.0", port=8001, reload=True, log_level="info")
