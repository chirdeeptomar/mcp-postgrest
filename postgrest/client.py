"""PostgREST client"""

import logging
import os
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import httpx

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("postgrest-client")


class PostgRESTClient:
    """PostgREST client handler"""

    def __init__(self):
        self.client: Optional[httpx.AsyncClient] = None
        self.base_url: str = ""
        self.headers: Dict[str, str] = {}
        self.initialized: bool = False

    async def initialize(self):
        """Initialize the PostgREST client"""
        if self.initialized and self.client:
            return

        # Get configuration from environment with port 3002 as default
        self.base_url = os.getenv("POSTGREST_URL", "http://localhost:3002").rstrip("/")
        auth_token = os.getenv("POSTGREST_AUTH_TOKEN")

        # Build headers
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        if auth_token and auth_token != "your_jwt_token_here":
            self.headers["Authorization"] = f"Bearer {auth_token}"

        # Add custom headers from environment
        for key, value in os.environ.items():
            if key.startswith("POSTGREST_HEADER_"):
                header_name = key[17:].replace("_", "-").title()
                self.headers[header_name] = value

        # Close existing client if any
        if self.client:
            await self.client.aclose()

        # Create new client
        self.client = httpx.AsyncClient(headers=self.headers, timeout=30.0)

        # Test connection
        try:
            response = await self.client.get(self.base_url)
            response.raise_for_status()
            logger.info("Successfully connected to PostgREST at %s", self.base_url)
            self.initialized = True
        except Exception as e:
            logger.error("Failed to connect to PostgREST: %s", e)
            raise ConnectionError(f"PostgREST connection failed: {e}") from e

    def build_query_params(self, params: Dict[str, Any]) -> str:
        """Build query parameters for PostgREST API calls"""
        query_params = {}

        if "select" in params and params["select"]:
            query_params["select"] = params["select"]

        if "filter" in params and params["filter"]:
            for key, value in params["filter"].items():
                if isinstance(value, dict):
                    for op, op_value in value.items():
                        query_params[key] = f"{op}.{op_value}"
                else:
                    query_params[key] = f"eq.{value}"

        if "order" in params and params["order"]:
            query_params["order"] = params["order"]

        if "limit" in params and params["limit"]:
            query_params["limit"] = str(params["limit"])

        if "offset" in params and params["offset"]:
            query_params["offset"] = str(params["offset"])

        return urlencode(query_params)

    def build_headers(self, params: Dict[str, Any]) -> Dict[str, str]:
        """Build headers for PostgREST requests"""
        request_headers = self.headers.copy()

        if "prefer" in params and params["prefer"]:
            request_headers["Prefer"] = params["prefer"]

        if "range" in params and params["range"]:
            request_headers["Range"] = params["range"]

        return request_headers

    async def cleanup(self):
        """Cleanup resources"""
        if self.client:
            await self.client.aclose()
            self.client = None
            self.initialized = False
