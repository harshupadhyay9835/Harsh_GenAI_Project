"""
SQL Validator using sqlglot.
Allows SELECT, DDL, and DML statements with safety warnings.
"""

import sqlglot
from sqlglot import exp
from typing import List, Tuple, Optional
from dataclasses import dataclass


@dataclass
class ValidationResult:
    is_valid: bool
    errors: List[str]
    warnings: List[str]
    tables_used: List[str]
    statement_type: str


# Only block truly dangerous statements
FORBIDDEN_STATEMENT_TYPES = {
    exp.Grant,
    exp.Command,
    exp.Copy,
    exp.Analyze,
    exp.Lock,
    exp.Cluster,
    exp.Commit,
    exp.Rollback,
    exp.Set,
    exp.Show,
}

# All statement types are now allowed at top level
ALLOWED_TOP_LEVEL = {
    exp.Select, exp.With, exp.Union, exp.Intersect, exp.Except,
    exp.Insert, exp.Update, exp.Delete,
    exp.Create, exp.Alter, exp.Drop, exp.TruncateTable,
}


DANGEROUS_STATEMENTS = {
    exp.Drop,
    exp.TruncateTable,
    exp.Alter,
    exp.Insert,
    exp.Update,
    exp.Delete,
}


def extract_tables(ast: sqlglot.Expression) -> List[str]:
    """Extract table names from the AST."""
    tables = set()
    for table in ast.find_all(exp.Table):
        if table.name:
            tables.add(table.name)
    return sorted(tables)


def has_multiple_statements(sql: str) -> bool:
    """Check if SQL contains multiple statements."""
    try:
        parsed = sqlglot.parse(sql, dialect="postgres")
        return len(parsed) > 1
    except Exception:
        return True


def has_hidden_statements_in_comments(sql: str) -> bool:
    """Check for comments that might hide additional statements."""
    import re
    comment_pattern = r'(--|/\*).*?\b(SELECT|INSERT|UPDATE|DELETE|DROP|ALTER|CREATE)\b'
    return bool(re.search(comment_pattern, sql, re.IGNORECASE | re.DOTALL))


def validate_sql(sql: str) -> ValidationResult:
    """
    Validate SQL for safety.
    Returns ValidationResult with is_valid, errors, warnings, tables_used, statement_type.
    """
    errors = []
    warnings = []

    if not sql or not sql.strip():
        return ValidationResult(False, ["Empty SQL"], warnings, [], "UNKNOWN")

    sql_stripped = sql.strip()

    if has_multiple_statements(sql_stripped):
        errors.append("Multiple statements not allowed")

    if has_hidden_statements_in_comments(sql_stripped):
        warnings.append("Comments contain SQL keywords - potential injection attempt")

    try:
        ast = sqlglot.parse_one(sql_stripped, dialect="postgres")
    except Exception as e:
        return ValidationResult(False, [f"Parse error: {str(e)}"], warnings, [], "UNKNOWN")

    statement_type = type(ast).__name__

    if type(ast) not in ALLOWED_TOP_LEVEL:
        errors.append(f"Statement type '{statement_type}' not allowed.")

    for node in ast.walk():
        if type(node) in FORBIDDEN_STATEMENT_TYPES:
            errors.append(f"Forbidden statement type: {type(node).__name__}")

    # Add warnings for dangerous operations instead of blocking
    for node in ast.walk():
        if type(node) in DANGEROUS_STATEMENTS:
            warnings.append(f"⚠️ Dangerous operation: {type(node).__name__} - this modifies schema/data")

    dangerous_funcs = {'pg_sleep', 'pg_catalog.pg_sleep', 'dbms_pipe.receive_message'}
    for func in ast.find_all(exp.Anonymous):
        if func.this.lower() in dangerous_funcs:
            warnings.append(f"Potentially dangerous function: {func.this}")

    tables_used = extract_tables(ast)

    if isinstance(ast, exp.With):
        for cte in ast.expressions:
            if isinstance(cte, exp.CTE):
                cte_sql = cte.this.sql(dialect="postgres")
                cte_result = validate_sql(cte_sql)
                errors.extend(cte_result.errors)
                warnings.extend(cte_result.warnings)

    is_valid = len(errors) == 0

    return ValidationResult(
        is_valid=is_valid,
        errors=errors,
        warnings=warnings,
        tables_used=tables_used,
        statement_type=statement_type
    )


def validate_and_normalize(sql: str) -> Tuple[bool, str, List[str], List[str], List[str], str]:
    """
    Validate SQL and return normalized version.
    Returns: (is_valid, normalized_sql, errors, warnings, tables_used, statement_type)
    """
    result = validate_sql(sql)
    normalized = sql.strip()
    if normalized.endswith(';'):
        normalized = normalized[:-1]
    return result.is_valid, normalized, result.errors, result.warnings, result.tables_used, result.statement_type