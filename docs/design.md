# NL2SQL Design Document

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Frontend   │────▶│   Backend   │────▶│  Database   │
│  (React)    │     │  (FastAPI)  │     │ (PostgreSQL)│
└─────────────┘     └─────────────┘     └─────────────┘
                           │
                           ▼
                    ┌─────────────┐
                    │     LLM     │
                    │ (Gemini)    │
                    └─────────────┘
```

## Components

### 1. Schema Context Builder (`backend/schema_context.py`)
- Extracts schema from PostgreSQL: tables, columns, types, FKs, PKs
- Builds compact representation for LLM prompt
- Caches schema to avoid repeated DB queries

### 2. SQL Validator (`backend/validator.py`)
- Uses `sqlglot` to parse and validate SQL
- Enforces read-only: only SELECT (with optional CTEs)
- Blocks: INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, GRANT
- Blocks multiple statements
- Blocks comments that could hide statements
- Returns validation result with details

### 3. NL2SQL Generator (`backend/generator.py`)
- Constructs prompt with schema context + user question
- Calls Gemini API with structured output schema
- Parses and validates LLM response
- Returns structured output contract

### 4. Query Executor (`backend/executor.py`)
- Creates read-only DB connection (role with SELECT only)
- Sets statement_timeout (e.g., 30s)
- Enforces row LIMIT (default 100, max 1000)
- Uses parameterized queries for any values
- Returns results or error

### 5. FastAPI Routes (`backend/main.py`)
- `POST /api/query` - Main endpoint
- `GET /api/schema` - Get current schema context
- `GET /api/health` - Health check

### 6. Frontend (`frontend/`)
- Simple chat-like interface
- Shows generated SQL, explanation, results
- Handles clarification requests

## LLM Prompt Strategy

### System Prompt
```
You are a PostgreSQL expert. Generate read-only SELECT queries only.
Use CTEs for complex logic. Never generate INSERT/UPDATE/DELETE/DROP/ALTER.
Return JSON with: sql, explanation, confidence (0-1), tables_used, warnings.
If ambiguous, return clarification_needed: true with question.
```

### Schema Context Format
```json
{
  "tables": [
    {
      "name": "users",
      "columns": [
        {"name": "id", "type": "integer", "pk": true},
        {"name": "email", "type": "varchar", "nullable": false},
        {"name": "created_at", "type": "timestamp", "nullable": false}
      ],
      "foreign_keys": []
    }
  ]
}
```

## Safety Measures

1. **SQL Validation**: sqlglot parse tree analysis before execution
2. **Read-Only Role**: DB user with only SELECT privileges
3. **Statement Timeout**: 30 seconds max
4. **Row Limit**: 100 default, 1000 max (server-side)
5. **Parameterization**: All user values as bound parameters
6. **No Secrets in Logs**: Structured logging without API keys/results

## Error Handling

- LLM errors → 502 with generic message
- Validation errors → 400 with details
- DB errors → 500 with generic message
- Timeout → 408
- Ambiguous → 200 with clarification_needed

## Configuration (env vars)
- `DATABASE_URL` - PostgreSQL connection string
- `GEMINI_API_KEY` - Google Gemini API key
- `QUERY_TIMEOUT_MS` - Statement timeout (default 30000)
- `MAX_ROWS` - Max rows to return (default 100)
- `SCHEMA_CACHE_TTL` - Schema cache TTL in seconds (default 3600)