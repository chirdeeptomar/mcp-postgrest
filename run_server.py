#!/usr/bin/env python3
"""
Simple runner for the PostgREST MCP Server
"""

import os
import sys

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the server object from server.py
try:
    from server import mcp
except ImportError as e:
    print(f"Import error: {e}")
    print("Make sure you have installed the required dependencies:")
    print("pip install mcp httpx python-dotenv")
    sys.exit(1)


def main():
    """Run the PostgREST MCP Server"""
    try:
        mcp.run(transport="http", host="127.0.0.1", port=8000)

    except Exception as e:
        print(f"Error running server: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
