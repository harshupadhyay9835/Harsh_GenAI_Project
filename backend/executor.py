"""
Query Executor.
Executes SQL queries (SELECT, DDL, DML) with safety constraints.
"""

import os
import sqlglot
from sqlglot import exp
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from sqlalchemy import create_engine, text, event
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool
import time


@dataclass
class QueryResult:
    success: bool
    data: List[Dict[str, Any]]
    columns: List[str]
    row_count: int
    execution_time_ms: float
    error: Optional[str] = None
    statement_type: str = "SELECT"


class QueryExecutor:
    def __init__(
        self,
        database_url: str,
        query_timeout_ms: int = 30000,
        max_rows: int = 100,
        readonly_role: Optional[str] = None
    ):
        self.database_url = database_url
        self.query_timeout_ms = query_timeout_ms
        self.max_rows = max_rows
        self.readonly_role = readonly_role
        self._engine: Optional[Engine] = None

    def _get_engine(self) -> Engine:
        if self._engine is None:
            # Use NullPool to avoid connection pooling issues
            self._engine = create_engine(
                self.database_url,
                poolclass=NullPool,
                isolation_level="AUTOCOMMIT"
            )

            # Set statement timeout on connection
            @event.listens_for(self._engine, "connect")
            def set_timeout(dbapi_connection, connection_record):
                with dbapi_connection.cursor() as cursor:
                    cursor.execute(f"SET statement_timeout = {self.query_timeout_ms}")
                    if self.readonly_role:
                        cursor.execute(f"SET ROLE {self.readonly_role}")

        return self._engine

    def _is_select_statement(self, sql: str) -> bool:
        """Check if SQL is a SELECT statement."""
        try:
            ast = sqlglot.parse_one(sql.strip(), dialect="postgres")
            return isinstance(ast, (exp.Select, exp.With, exp.Union, exp.Intersect, exp.Except))
        except Exception:
            return False

    def execute(self, sql: str, params: Optional[Dict[str, Any]] = None) -> QueryResult:
        """
        Execute any SQL query (SELECT, DDL, DML).
        Enforces row limit for SELECT statements only.
        """
        start_time = time.time()
        statement_type = "UNKNOWN"

        try:
            ast = sqlglot.parse_one(sql.strip(), dialect="postgres")
            statement_type = type(ast).__name__
        except Exception:
            pass

        is_select = self._is_select_statement(sql)

        # Only enforce LIMIT for SELECT statements
        if is_select:
            sql_upper = sql.upper().strip()
            if "LIMIT" not in sql_upper:
                sql = f"{sql.rstrip(';')} LIMIT {self.max_rows}"

        engine = self._get_engine()

        try:
            with engine.connect() as conn:
                result = conn.execute(text(sql), params or {})

                # Handle different statement types
                if is_select:
                    columns = list(result.keys())
                    rows = result.fetchall()
                    data = [dict(zip(columns, row)) for row in rows]
                    row_count = len(data)
                else:
                    # DDL/DML statements - no result rows typically
                    columns = []
                    data = []
                    # For INSERT/UPDATE/DELETE, get affected row count
                    if hasattr(result, 'rowcount') and result.rowcount >= 0:
                        row_count = result.rowcount
                    else:
                        row_count = 0

                execution_time_ms = (time.time() - start_time) * 1000

                return QueryResult(
                    success=True,
                    data=data,
                    columns=columns,
                    row_count=row_count,
                    execution_time_ms=execution_time_ms,
                    statement_type=statement_type
                )

        except Exception as e:
            execution_time_ms = (time.time() - start_time) * 1000
            error_msg = str(e)

            # Sanitize error message
            if "statement_timeout" in error_msg.lower():
                error_msg = f"Query timeout ({self.query_timeout_ms}ms)"
            elif "permission denied" in error_msg.lower():
                error_msg = "Permission denied"

            return QueryResult(
                success=False,
                data=[],
                columns=[],
                row_count=0,
                execution_time_ms=execution_time_ms,
                error=error_msg,
                statement_type=statement_type
            )

    def close(self):
        """Close the engine."""
        if self._engine:
            self._engine.dispose()
            self._engine = None