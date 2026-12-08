"""
FastAPI Backend for NL2SQL.
"""

import os
from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv

from .schema_context import SchemaContextBuilder
from .generator import NL2SQLGenerator, NL2SQLResult
from .executor import QueryExecutor, QueryResult
from .validator import validate_sql

load_dotenv()

# Global instances
schema_builder: Optional[SchemaContextBuilder] = None
generator: Optional[NL2SQLGenerator] = None
executor: Optional[QueryExecutor] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global schema_builder, generator, executor

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL not set")

    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if not gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY not set")

    query_timeout_ms = int(os.getenv("QUERY_TIMEOUT_MS", "30000"))
    max_rows = int(os.getenv("MAX_ROWS", "100"))
    schema_cache_ttl = int(os.getenv("SCHEMA_CACHE_TTL", "3600"))
    readonly_role = os.getenv("READONLY_ROLE")

    schema_builder = SchemaContextBuilder(database_url, cache_ttl=schema_cache_ttl)
    generator = NL2SQLGenerator(schema_builder, api_key=gemini_api_key)
    executor = QueryExecutor(
        database_url,
        query_timeout_ms=query_timeout_ms,
        max_rows=max_rows,
        readonly_role=readonly_role
    )

    # Warm up schema cache
    schema_builder.build_schema_context()

    yield

    if executor:
        executor.close()


app = FastAPI(
    title="NL2SQL API",
    description="Natural Language to SQL Query Generator",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    execute: bool = Field(default=True, description="Whether to execute the query")


class QueryResponse(BaseModel):
    sql: str
    explanation: str
    confidence: float
    tables_used: list[str]
    warnings: list[str]
    clarification_needed: bool = False
    clarification_question: Optional[str] = None
    execution_result: Optional[dict] = None


class SchemaResponse(BaseModel):
    schema: str
    tables: list[str]


class HealthResponse(BaseModel):
    status: str
    version: str


@app.get("/api/health", response_model=HealthResponse)
async def health():
    return HealthResponse(status="ok", version="1.0.0")


@app.get("/api/schema", response_model=SchemaResponse)
async def get_schema():
    if not schema_builder:
        raise HTTPException(status_code=503, detail="Service not initialized")
    schema_json = schema_builder.get_schema_for_llm()
    tables = schema_builder.get_table_names()
    return SchemaResponse(schema=schema_json, tables=tables)


@app.post("/api/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    if not generator or not executor:
        raise HTTPException(status_code=503, detail="Service not initialized")

    # Generate SQL
    result: NL2SQLResult = generator.generate(request.question)

    response = QueryResponse(
        sql=result.sql,
        explanation=result.explanation,
        confidence=result.confidence,
        tables_used=result.tables_used,
        warnings=result.warnings,
        clarification_needed=result.clarification_needed,
        clarification_question=result.clarification_question
    )

    # Execute if requested and not clarification
    if request.execute and not result.clarification_needed and result.sql:
        # Validate again before execution
        validation = validate_sql(result.sql)
        if not validation.is_valid:
            raise HTTPException(
                status_code=400,
                detail=f"Generated SQL failed validation: {', '.join(validation.errors)}"
            )

        exec_result: QueryResult = executor.execute(result.sql)

        response.execution_result = {
            "success": exec_result.success,
            "data": exec_result.data,
            "columns": exec_result.columns,
            "row_count": exec_result.row_count,
            "execution_time_ms": exec_result.execution_time_ms,
            "error": exec_result.error,
            "statement_type": exec_result.statement_type
        }

        if not exec_result.success:
            raise HTTPException(status_code=400, detail=exec_result.error or "Query execution failed")

    return response


@app.post("/api/validate")
async def validate(sql: str):
    """Validate SQL without executing."""
    validation = validate_sql(sql)
    return {
        "valid": validation.is_valid,
        "errors": validation.errors,
        "warnings": validation.warnings,
        "tables_used": validation.tables_used
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)