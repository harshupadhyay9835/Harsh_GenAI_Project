# NL2SQL - Natural Language to SQL Query Generator

A secure, production-ready system that converts natural language questions into safe, read-only PostgreSQL queries using Google Gemini.

## Features

- **Natural Language Interface**: Ask questions in plain English
- **Schema-Aware Generation**: Uses database schema (tables, columns, types, FKs) as LLM context
- **Read-Only Enforcement**: Only SELECT statements allowed (with CTEs). Blocks INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, GRANT, multiple statements
- **SQL Validation**: Uses sqlglot for AST-based validation (not regex)
- **Safe Execution**: Read-only DB role, statement timeout (30s), row LIMIT (default 100)
- **Parameterized Queries**: No string concatenation of user input
- **Minimal Schema Context**: Sends only necessary schema to LLM, no row data or secrets
- **Structured Output**: Returns `{ sql, explanation, confidence, tables_used, warnings }`
- **Clarification Handling**: Returns clarification request for ambiguous questions
- **PostgreSQL Dialect**: Generates dialect-correct SQL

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

## Quick Start

### Prerequisites

- Python 3.11+
- PostgreSQL database
- Google Gemini API key

### Backend Setup

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Copy and configure environment
cp ../.env.example .env
# Edit .env with your DATABASE_URL and GEMINI_API_KEY

# Run the API server
uvicorn main:app --reload --port 8000
```

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

The frontend will be available at `http://localhost:3000` with API proxy to `http://localhost:8000`.

### Database Setup

```bash
# Run the schema
psql -d your_database -f db/schema.sql
```

## API Endpoints

### POST /api/query
Generate and optionally execute SQL from natural language.

**Request:**
```json
{
  "question": "Show me all orders from Alice with their products",
  "execute": true
}
```

**Response:**
```json
{
  "sql": "SELECT ...",
  "explanation": "Gets orders for Alice with product details",
  "confidence": 0.95,
  "tables_used": ["users", "orders", "order_items", "products"],
  "warnings": [],
  "execution_result": {
    "success": true,
    "data": [...],
    "columns": [...],
    "row_count": 5,
    "execution_time_ms": 12.3
  }
}
```

### GET /api/schema
Get current database schema context.

### GET /api/health
Health check endpoint.

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | required | PostgreSQL connection string |
| `GEMINI_API_KEY` | required | Google Gemini API key |
| `QUERY_TIMEOUT_MS` | 30000 | Statement timeout in milliseconds |
| `MAX_ROWS` | 100 | Maximum rows to return |
| `SCHEMA_CACHE_TTL` | 3600 | Schema cache TTL in seconds |
| `READONLY_ROLE` | optional | PostgreSQL read-only role name |

## Security

- All queries validated with sqlglot AST parsing
- Read-only database role enforced
- Statement timeout prevents long-running queries
- Row limit enforced server-side
- No user input concatenated into SQL
- API keys and results never logged

## Testing

```bash
# Run all tests
python -m pytest tests/ -v

# Run specific test file
python -m pytest tests/test_validator.py -v
```

## Project Structure

```
nl2sql/
├── backend/
│   ├── main.py              # FastAPI application
│   ├── validator.py         # SQL validation (sqlglot)
│   ├── schema_context.py    # Schema extraction & caching
│   ├── generator.py         # NL2SQL generation (Gemini)
│   ├── executor.py          # Safe query execution
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx          # Main chat interface
│   │   ├── main.tsx         # Entry point
│   │   └── index.css        # Tailwind styles
│   ├── package.json
│   ├── vite.config.ts
│   └── tailwind.config.js
├── db/
│   └── schema.sql           # Sample e-commerce schema
├── docs/
│   ├── brief.md
│   ├── design.md
│   └── STEPS.md
├── tests/
│   ├── test_validator.py    # 31 tests for SQL validator
│   ├── test_generator.py    # 6 tests for NL2SQL generator
│   └── conftest.py
├── .env.example
└── README.md
```

## License

MIT# Harsh_GenAI_Project
