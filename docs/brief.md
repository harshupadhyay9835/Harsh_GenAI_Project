# NL2SQL - Natural Language to SQL Query Generator

## Overview
Build a system that converts natural language questions into safe, read-only SQL queries for a PostgreSQL database. The system must enforce strict safety constraints while providing accurate query generation.

## Requirements
1. **Natural Language Interface**: Accept user questions in plain English
2. **Schema-Aware Generation**: Use database schema (tables, columns, types, FKs) as context for LLM
3. **Read-Only Enforcement**: Only SELECT statements allowed (with CTEs). Block INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, GRANT, multiple statements
4. **SQL Validation**: Parse and validate generated SQL using sqlglot, not regex
5. **Safe Execution**: Run queries with read-only DB role, statement timeout, row LIMIT (default <100)
5. **Parameterized Queries**: Never concatenate user input; use bound parameters
6. **Minimal Schema Context**: Send only necessary schema to LLM, no row data or secrets
7. **Structured Output**: Return { sql, explanation, confidence, tables_used, warnings }
8. **Clarification Handling**: Return clarification request for ambiguous questions
9. **Dialect**: PostgreSQL only
10. **Security**: Secrets via env vars only, no API key or result logging

## Stack
- Backend: Python 3.11 + FastAPI
- DB: SQLAlchemy 2 Core + psycopg (PostgreSQL)
- LLM: google-genai (Gemini)
- Frontend: React + Vite + Tailwind
- Tests: pytest
- Deploy: Local

## Output Contract
```json
{
  "sql": "SELECT ...",
  "explanation": "What the query does",
  "confidence": 0.95,
  "tables_used": ["users", "orders"],
  "warnings": []
}
```

Or for clarification:
```json
{
  "clarification_needed": true,
  "question": "Did you mean...?"
}
```