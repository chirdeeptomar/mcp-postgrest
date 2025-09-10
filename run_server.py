#!/usr/bin/env python3
"""
Simple runner for the PostgREST MCP Server
"""

import asyncio
import os
import sys

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the server object from server.py
try:
    from server import server
except ImportError as e:
    print(f"Import error: {e}")
    print("Make sure you have installed the required dependencies:")
    print("pip install mcp httpx python-dotenv")
    sys.exit(1)

# Export the server object for MCP CLI
mcp = server
app = server


async def main():
    """Run the PostgREST MCP Server"""
    try:
        await server.run()
    except Exception as e:
        print(f"Error running server: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
