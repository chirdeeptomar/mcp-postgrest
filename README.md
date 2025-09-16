# PostgREST MCP Server

A comprehensive Model Context Protocol (MCP) server that provides tools for interacting with PostgREST APIs. This server supports all major PostgREST operations including CRUD operations, advanced querying, aggregations, joins, full-text search, and more.

## Features

### Core CRUD Operations

- **Select**: Query data with filtering, ordering, pagination
- **Insert**: Insert single or multiple records
- **Update**: Update records with conditions
- **Delete**: Delete records with conditions
- **Upsert**: Insert or update with conflict resolution

### Advanced Operations

- **Aggregation**: Perform count, sum, avg, min, max operations
- **Joins**: Query with embedded resources and relationships
- **RPC**: Call PostgreSQL stored procedures/functions
- **Full-text Search**: PostgreSQL text search capabilities
- **Bulk Operations**: Execute multiple operations with transaction support
- **Count**: Get record counts with different strategies (exact, planned, estimated)

### Utility Operations

- **Schema**: Retrieve OpenAPI specification
- **Text Search**: Full-text search with various search types

## Installation

1. Clone or download the server files
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Configure environment variables:

```bash
cp .env.example .env
# Edit .env with your PostgREST configuration
```

## Configuration

The server uses environment variables for configuration:

- `POSTGREST_URL`: PostgREST API base URL (required)
- `POSTGREST_AUTH_TOKEN`: JWT token for authentication (optional)
- `POSTGREST_HEADER_*`: Custom headers (optional)

### Example Configuration

```bash
POSTGREST_URL=http://localhost:3000
POSTGREST_AUTH_TOKEN=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
POSTGREST_HEADER_X_API_KEY=your_api_key
POSTGREST_HEADER_ROLE=api_user
```

## Usage

### Running the Server

```bash
fastmcp run run_server.py --transport http
or
python run_server.py --transport http
```

### Running MCP Inspector

```bash
npx @modelcontextprotocol/inspector --config ./config.json --server postgrest-mcp-server
```

### Available Tools

#### 1. postgrest_select

Query data from tables with advanced filtering and pagination.

```json
{
  "table": "users",
  "select": "id,name,email",
  "filter": {
    "age": { "gte": 18 },
    "status": "active"
  },
  "order": "created_at.desc",
  "limit": 10
}
```

#### 2. postgrest_insert

Insert new records into tables.

```json
{
  "table": "users",
  "data": {
    "name": "John Doe",
    "email": "john@example.com",
    "age": 30
  },
  "select": "id,name,email"
}
```

#### 3. postgrest_update

Update existing records.

```json
{
  "table": "users",
  "data": { "status": "inactive" },
  "filter": { "id": 123 },
  "select": "id,name,status"
}
```

#### 4. postgrest_delete

Delete records from tables.

```json
{
  "table": "users",
  "filter": { "status": "inactive" },
  "select": "id,name"
}
```

#### 5. postgrest_aggregate

Perform aggregation operations.

```json
{
  "table": "orders",
  "select": "count,sum(total),avg(total)",
  "filter": { "status": "completed" },
  "group_by": "customer_id"
}
```

#### 6. postgrest_join

Query with joins using embedded resources.

```json
{
  "table": "users",
  "select": "name,email,orders(id,total,items(name,price))",
  "filter": { "status": "active" }
}
```

#### 7. postgrest_rpc

Call stored procedures/functions.

```json
{
  "function_name": "get_user_statistics",
  "params": {
    "user_id": 123,
    "start_date": "2024-01-01"
  }
}
```

#### 8. postgrest_count

Get record counts.

```json
{
  "table": "users",
  "filter": { "status": "active" },
  "count_type": "exact"
}
```

#### 9. postgrest_upsert

Insert or update with conflict resolution.

```json
{
  "table": "users",
  "data": {
    "email": "john@example.com",
    "name": "John Doe Updated"
  },
  "conflict_columns": "email",
  "update_columns": "name,updated_at"
}
```

#### 10. postgrest_text_search

Perform full-text search.

```json
{
  "table": "articles",
  "search_column": "content",
  "query": "machine learning",
  "search_type": "fts",
  "select": "id,title,content"
}
```

#### 11. postgrest_bulk_operation

Execute multiple operations.

```json
{
  "operations": [
    {
      "method": "POST",
      "table": "users",
      "data": { "name": "User 1", "email": "user1@example.com" }
    },
    {
      "method": "POST",
      "table": "users",
      "data": { "name": "User 2", "email": "user2@example.com" }
    }
  ],
  "atomic": true
}
```

#### 12. postgrest_schema

Get OpenAPI schema.

```json
{
  "format": "json"
}
```

## Filter Operations

The server supports PostgREST's powerful filtering capabilities:

### Comparison Operators

```json
{
  "filter": {
    "age": { "gte": 18 }, // age >= 18
    "price": { "lt": 100 }, // price < 100
    "name": { "like": "%john%" }, // name LIKE '%john%'
    "status": { "in": ["active", "pending"] } // status IN (...)
  }
}
```

### Logical Operators

```json
{
  "filter": {
    "or": {
      "age.gte": 65,
      "status.eq": "premium"
    }
  }
}
```

### Full List of Operators

- `eq` - equals
- `neq` - not equals
- `gt` - greater than
- `gte` - greater than or equal
- `lt` - less than
- `lte` - less than or equal
- `like` - LIKE operator
- `ilike` - case-insensitive LIKE
- `in` - IN operator
- `is` - IS operator (for null checks)
- `fts` - full-text search
- `plfts` - phrase full-text search
- `phfts` - phrase prefix full-text search
- `wfts` - word full-text search

## Ordering

Use the `order` parameter for sorting:

```json
{
  "order": "created_at.desc,name.asc"
}
```

## Pagination

### Limit/Offset

```json
{
  "limit": 10,
  "offset": 20
}
```

### Range Headers

```json
{
  "range": "0-9"
}
```

## Error Handling

The server provides detailed error information including:

- HTTP status codes
- Error messages
- Response headers
- Request details

## Security Considerations

- Always use HTTPS in production
- Implement proper authentication with JWT tokens
- Configure PostgREST with appropriate row-level security (RLS)
- Use environment variables for sensitive configuration
- Validate and sanitize all inputs

## Integration with MCP Clients

This server can be used with any MCP-compatible client. The tools can be called programmatically to interact with your PostgREST API.

## PostgREST Compatibility

This server is designed to work with PostgREST v9.0+ and supports:

- All CRUD operations
- Advanced querying features
- Embedded resources (joins)
- Stored procedure calls
- Full-text search
- Aggregation functions
- Row-level security integration

## Development

### Project Structure

```
postgrest-mcp-server/
├── postgrest_mcp_server.py  # Main server implementation
├── requirements.txt         # Python dependencies
├── .env.example            # Environment configuration template
└── README.md              # This file
```

### Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License.

## Support

For issues and questions:

1. Check the PostgREST documentation
2. Review the MCP specification
3. Open an issue in the repository

## Examples

### E-commerce Query Example

```json
{
  "table": "orders",
  "select": "id,total,status,customer:customers(name,email),items:order_items(quantity,product:products(name,price))",
  "filter": {
    "status": "completed",
    "created_at": { "gte": "2024-01-01" }
  },
  "order": "created_at.desc",
  "limit": 50
}
```

### User Analytics Example

```json
{
  "function_name": "user_analytics",
  "params": {
    "start_date": "2024-01-01",
    "end_date": "2024-12-31",
    "user_type": "premium"
  }
}
```

### Bulk User Creation Example

```json
{
  "operations": [
    {
      "method": "POST",
      "table": "users",
      "data": [
        { "name": "Alice", "email": "alice@example.com" },
        { "name": "Bob", "email": "bob@example.com" },
        { "name": "Charlie", "email": "charlie@example.com" }
      ]
    },
    {
      "method": "POST",
      "table": "user_preferences",
      "data": [
        { "user_email": "alice@example.com", "theme": "dark" },
        { "user_email": "bob@example.com", "theme": "light" },
        { "user_email": "charlie@example.com", "theme": "auto" }
      ]
    }
  ],
  "atomic": true
}
```
