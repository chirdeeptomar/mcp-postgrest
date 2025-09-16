#!/usr/bin/env python3
"""
PostgREST MCP Server

A comprehensive MCP server that provides tools for interacting with PostgREST APIs.
Clean class-based implementation without global variables.
"""

import logging
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from fastmcp import FastMCP

from postgrest.client import PostgRESTClient

# Load environment variables first
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("postgrest-mcp-server")


# Create client instance
postgrest = PostgRESTClient()

# Create the MCP server instance
mcp = FastMCP("PostgREST MCP Server")


@mcp.tool()
async def postgrest_select(
    table: str,
    select: str = "*",
    filter: Optional[Dict[str, Any]] = None,
    order: Optional[str] = None,
    limit: Optional[int] = None,
    offset: Optional[int] = None,
    range_header: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Select/query data from a table with advanced filtering, ordering, and pagination.

    Args:
        table: Table name to query
        select: Columns to select (comma-separated or *)
        filter: Filter conditions (key-value pairs with operators)
        order: Order by clause (e.g., 'created_at.desc,name.asc')
        limit: Maximum number of records to return
        offset: Number of records to skip
        range_header: Range header for pagination (e.g., '0-9')

    Returns:
        Dictionary with data, status_code, and headers
    """
    await postgrest.initialize()

    params = {
        "select": select,
        "filter": filter or {},
        "order": order,
        "limit": limit,
        "offset": offset,
        "range": range_header,
    }

    query_params = postgrest.build_query_params(params)
    request_headers = postgrest.build_headers(params)

    url = f"{postgrest.base_url}/{table}"
    if query_params:
        url += f"?{query_params}"

    response = await postgrest.client.get(url, headers=request_headers)
    response.raise_for_status()

    return {
        "data": response.json(),
        "status_code": response.status_code,
        "headers": dict(response.headers),
    }


@mcp.tool()
async def postgrest_insert(
    table: str,
    data: Any,
    select: Optional[str] = None,
    prefer: str = "return=representation",
    on_conflict: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Insert new records into a table.

    Args:
        table: Table name
        data: Single record (dict) or multiple records (list of dicts) to insert
        select: Columns to return from inserted records
        prefer: Prefer header (e.g., 'return=representation')
        on_conflict: ON CONFLICT clause for upserts

    Returns:
        Dictionary with data, status_code, and headers
    """
    await postgrest.initialize()

    params = {"select": select, "prefer": prefer, "on_conflict": on_conflict}
    request_headers = postgrest.build_headers(params)

    if select:
        current_prefer = request_headers.get("Prefer", "")
        request_headers["Prefer"] = f"{current_prefer},return=representation".strip(",")

    url = f"{postgrest.base_url}/{table}"
    response = await postgrest.client.post(url, json=data, headers=request_headers)
    response.raise_for_status()

    return {
        "data": response.json() if response.content else None,
        "status_code": response.status_code,
        "headers": dict(response.headers),
    }


@mcp.tool()
async def postgrest_update(
    table: str,
    data: Dict[str, Any],
    filter: Dict[str, Any],
    select: Optional[str] = None,
    prefer: str = "return=representation",
) -> Dict[str, Any]:
    """
    Update existing records in a table.

    Args:
        table: Table name
        data: Data to update
        filter: Filter conditions to identify records to update
        select: Columns to return from updated records
        prefer: Prefer header

    Returns:
        Dictionary with data, status_code, and headers
    """
    await postgrest.initialize()

    params = {"filter": filter, "select": select, "prefer": prefer}
    query_params = postgrest.build_query_params(params)
    request_headers = postgrest.build_headers(params)

    url = f"{postgrest.base_url}/{table}"
    if query_params:
        url += f"?{query_params}"

    response = await postgrest.client.patch(url, json=data, headers=request_headers)
    response.raise_for_status()

    return {
        "data": response.json() if response.content else None,
        "status_code": response.status_code,
        "headers": dict(response.headers),
    }


@mcp.tool()
async def postgrest_delete(
    table: str,
    filter: Dict[str, Any],
    select: Optional[str] = None,
    prefer: str = "return=representation",
) -> Dict[str, Any]:
    """
    Delete records from a table.

    Args:
        table: Table name
        filter: Filter conditions to identify records to delete
        select: Columns to return from deleted records
        prefer: Prefer header

    Returns:
        Dictionary with data, status_code, and headers
    """
    await postgrest.initialize()

    params = {"filter": filter, "select": select, "prefer": prefer}
    query_params = postgrest.build_query_params(params)
    request_headers = postgrest.build_headers(params)

    url = f"{postgrest.base_url}/{table}"
    if query_params:
        url += f"?{query_params}"

    response = await postgrest.client.delete(url, headers=request_headers)
    response.raise_for_status()

    return {
        "data": response.json() if response.content else None,
        "status_code": response.status_code,
        "headers": dict(response.headers),
    }


@mcp.tool()
async def postgrest_aggregate(
    table: str,
    select: str,
    filter: Optional[Dict[str, Any]] = None,
    group_by: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Perform aggregation operations on data.

    Args:
        table: Table name
        select: Aggregation functions (e.g., 'count,sum(price),avg(rating)')
        filter: Filter conditions
        group_by: Columns to group by (will be added to select clause)

    Returns:
        Dictionary with aggregated data
    """
    # Handle group_by by modifying the select clause
    final_select = select
    if group_by:
        final_select = f"{group_by},{select}"

    return await postgrest_select(table=table, select=final_select, filter=filter)


@mcp.tool()
async def postgrest_join(
    table: str,
    select: str,
    filter: Optional[Dict[str, Any]] = None,
    order: Optional[str] = None,
    limit: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Query with joins using PostgREST embedded resources.

    Args:
        table: Main table name
        select: Select clause with joins (e.g., '*, orders(*, items(*))')
        filter: Filter conditions on main table
        order: Order by clause
        limit: Limit results

    Returns:
        Dictionary with joined data
    """
    return await postgrest_select(
        table=table, select=select, filter=filter, order=order, limit=limit
    )


@mcp.tool()
async def postgrest_rpc(
    function_name: str,
    params: Optional[Dict[str, Any]] = None,
    prefer: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Call a PostgreSQL stored procedure/function.

    Args:
        function_name: Name of the stored procedure/function
        params: Parameters to pass to the function
        prefer: Prefer header for function calls

    Returns:
        Dictionary with function result
    """
    await postgrest.initialize()

    request_params = {"prefer": prefer}
    request_headers = postgrest.build_headers(request_params)

    url = f"{postgrest.base_url}/rpc/{function_name}"
    response = await postgrest.client.post(
        url, json=params or {}, headers=request_headers
    )
    response.raise_for_status()

    return {
        "data": response.json() if response.content else None,
        "status_code": response.status_code,
        "headers": dict(response.headers),
    }


@mcp.tool()
async def postgrest_count(
    table: str, filter: Optional[Dict[str, Any]] = None, count_type: str = "exact"
) -> Dict[str, Any]:
    """
    Get count of records with optional filtering.

    Args:
        table: Table name
        filter: Filter conditions
        count_type: Type of count to perform (exact, planned, estimated)

    Returns:
        Dictionary with count information
    """
    await postgrest.initialize()

    params = {"filter": filter or {}}
    query_params = postgrest.build_query_params(params)
    request_headers = postgrest.headers.copy()
    request_headers["Prefer"] = f"count={count_type}"

    url = f"{postgrest.base_url}/{table}"
    if query_params:
        url += f"?{query_params}"

    response = await postgrest.client.head(url, headers=request_headers)
    response.raise_for_status()

    content_range = response.headers.get("content-range", "")
    total_count = content_range.split("/")[-1] if "/" in content_range else "unknown"

    return {
        "count": total_count,
        "status_code": response.status_code,
        "content_range": content_range,
    }


@mcp.tool()
async def postgrest_upsert(
    table: str,
    data: Any,
    conflict_columns: str,
    update_columns: Optional[str] = None,
    select: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Upsert (insert or update) records using ON CONFLICT.

    Args:
        table: Table name
        data: Single record (dict) or multiple records (list of dicts) to upsert
        conflict_columns: Columns for conflict resolution
        update_columns: Columns to update on conflict
        select: Columns to return

    Returns:
        Dictionary with upsert result
    """
    await postgrest.initialize()

    request_headers = postgrest.headers.copy()
    request_headers["Prefer"] = "resolution=merge-duplicates"

    if update_columns:
        request_headers["Prefer"] += (
            f",on-conflict={conflict_columns},update={update_columns}"
        )

    if select:
        request_headers["Prefer"] += ",return=representation"

    url = f"{postgrest.base_url}/{table}"
    response = await postgrest.client.post(url, json=data, headers=request_headers)
    response.raise_for_status()

    return {
        "data": response.json() if response.content else None,
        "status_code": response.status_code,
        "headers": dict(response.headers),
    }


@mcp.tool()
async def postgrest_text_search(
    table: str,
    search_column: str,
    query: str,
    search_type: str = "fts",
    select: Optional[str] = None,
    filter: Optional[Dict[str, Any]] = None,
    order: Optional[str] = None,
    limit: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Perform full-text search using PostgreSQL text search.

    Args:
        table: Table name
        search_column: Column to search in
        query: Search query
        search_type: Type of text search (fts, plfts, phfts, wfts)
        select: Columns to select
        filter: Additional filter conditions
        order: Order by clause
        limit: Limit results

    Returns:
        Dictionary with search results
    """
    search_filter = {search_column: {search_type: query}}
    if filter:
        search_filter.update(filter)

    return await postgrest_select(
        table=table,
        select=select or "*",
        filter=search_filter,
        order=order,
        limit=limit,
    )


@mcp.tool()
async def postgrest_schema(format_type: str = "json") -> Dict[str, Any]:
    """
    Get OpenAPI schema/specification for the PostgREST API.

    Args:
        format_type: Schema format (json or openapi)

    Returns:
        Dictionary with schema information
    """
    await postgrest.initialize()

    url = f"{postgrest.base_url}/"
    request_headers = {"Accept": "application/openapi+json"}

    response = await postgrest.client.get(url, headers=request_headers)
    response.raise_for_status()

    return {"schema": response.json(), "status_code": response.status_code}


@mcp.tool()
async def postgrest_status() -> Dict[str, Any]:
    """
    Get PostgREST connection status and configuration.

    Returns:
        Dictionary with status information
    """
    try:
        await postgrest.initialize()
        return {
            "status": "connected",
            "base_url": postgrest.base_url,
            "initialized": postgrest.initialized,
            "message": "PostgREST client is connected and ready",
        }
    except Exception as e:
        return {
            "status": "error",
            "base_url": postgrest.base_url,
            "initialized": postgrest.initialized,
            "message": f"Failed to connect: {str(e)}",
        }


# Cleanup function
@mcp.tool()
async def cleanup():
    """Cleanup resources"""
    await postgrest.cleanup()


# Initialize the server
async def initialize():
    """Initialize the server"""
    try:
        await postgrest.initialize()
        logger.info("PostgREST MCP Server initialized successfully")
    except Exception as e:
        logger.warning(
            "Initial connection failed: %s. Will retry on first tool call.", e
        )


# Set up initialization callback
mcp.on_initialize = initialize
