"""
Unit tests for SQL Validator.
Tests allowed and blocked cases, injection attempts.
"""

import pytest
from backend.validator import validate_sql, validate_and_normalize, ValidationResult


class TestAllowedQueries:
    """Tests for queries that should be allowed."""

    def test_simple_select(self):
        sql = "SELECT id, name FROM users"
        result = validate_sql(sql)
        assert result.is_valid is True
        assert result.errors == []
        assert "users" in result.tables_used

    def test_select_with_where(self):
        sql = "SELECT id, email FROM users WHERE id = 1"
        result = validate_sql(sql)
        assert result.is_valid is True

    def test_select_with_join(self):
        sql = """
            SELECT u.name, o.total_cents
            FROM users u
            JOIN orders o ON u.id = o.user_id
        """
        result = validate_sql(sql)
        assert result.is_valid is True
        assert "users" in result.tables_used
        assert "orders" in result.tables_used

    def test_select_with_cte(self):
        sql = """
            WITH user_orders AS (
                SELECT user_id, COUNT(*) as order_count
                FROM orders
                GROUP BY user_id
            )
            SELECT u.name, uo.order_count
            FROM users u
            JOIN user_orders uo ON u.id = uo.user_id
        """
        result = validate_sql(sql)
        assert result.is_valid is True
        assert "users" in result.tables_used
        assert "orders" in result.tables_used

    def test_select_with_aggregation(self):
        sql = """
            SELECT category, COUNT(*) as product_count, AVG(price_cents) as avg_price
            FROM products
            GROUP BY category
        """
        result = validate_sql(sql)
        assert result.is_valid is True

    def test_select_with_subquery(self):
        sql = """
            SELECT name FROM users
            WHERE id IN (SELECT user_id FROM orders WHERE status = 'delivered')
        """
        result = validate_sql(sql)
        assert result.is_valid is True

    def test_select_with_limit(self):
        sql = "SELECT * FROM users LIMIT 10"
        result = validate_sql(sql)
        assert result.is_valid is True

    def test_select_with_order_by(self):
        sql = "SELECT * FROM users ORDER BY created_at DESC"
        result = validate_sql(sql)
        assert result.is_valid is True

    def test_case_insensitive(self):
        sql = "select id from users"
        result = validate_sql(sql)
        assert result.is_valid is True


class TestBlockedQueries:
    """Tests for queries that should still be blocked (only dangerous admin commands)."""

    def test_grant_blocked(self):
        sql = "GRANT SELECT ON users TO public"
        result = validate_sql(sql)
        assert result.is_valid is False

    def test_command_blocked(self):
        sql = "VACUUM ANALYZE"
        result = validate_sql(sql)
        assert result.is_valid is False

    def test_multiple_statements_blocked(self):
        sql = "CREATE TABLE test (id INT)"
        result = validate_sql(sql)
        assert result.is_valid is False

    def test_grant_blocked(self):
        sql = "GRANT SELECT ON users TO public"
        result = validate_sql(sql)
        assert result.is_valid is False

    def test_multiple_statements_blocked(self):
        sql = "SELECT * FROM users; SELECT * FROM orders"
        result = validate_sql(sql)
        assert result.is_valid is False
        assert any("Multiple" in e for e in result.errors)

    def test_multiple_statements_with_cte_blocked(self):
        sql = "WITH cte AS (SELECT 1) SELECT * FROM cte; SELECT * FROM users"
        result = validate_sql(sql)
        assert result.is_valid is False

    def test_comment_hiding_statement(self):
        sql = "SELECT * FROM users; -- INSERT INTO users VALUES (1, 'hack')"
        result = validate_sql(sql)
        # This should be blocked due to multiple statements
        # Comment detection is a warning
        assert result.is_valid is False or len(result.warnings) > 0


class TestEdgeCases:
    """Tests for edge cases."""

    def test_empty_sql(self):
        result = validate_sql("")
        assert result.is_valid is False
        assert "Empty" in result.errors[0]

    def test_whitespace_only(self):
        result = validate_sql("   \n\t  ")
        assert result.is_valid is False

    def test_semicolon_stripped(self):
        sql = "SELECT * FROM users;"
        is_valid, normalized, errors, warnings, tables, stmt_type = validate_and_normalize(sql)
        assert is_valid is True
        assert not normalized.endswith(';')
        assert stmt_type == "Select"

    def test_cte_with_dml_inside_allowed_with_warning(self):
        sql = """
            WITH bad AS (INSERT INTO users VALUES (1, 'test'))
            SELECT * FROM bad
        """
        result = validate_sql(sql)
        # DML inside CTE is now allowed with warning
        assert result.is_valid is True
        assert len(result.warnings) > 0
        assert any("Dangerous" in w for w in result.warnings)

    def test_unknown_table_no_error(self):
        # Validator doesn't check table existence, only syntax
        sql = "SELECT * FROM nonexistent_table"
        result = validate_sql(sql)
        assert result.is_valid is True
        assert "nonexistent_table" in result.tables_used


class TestValidationResult:
    """Tests for validation result structure."""

    def test_result_structure(self):
        sql = "SELECT id FROM users"
        result = validate_sql(sql)
        assert isinstance(result, ValidationResult)
        assert hasattr(result, 'is_valid')
        assert hasattr(result, 'errors')
        assert hasattr(result, 'warnings')
        assert hasattr(result, 'tables_used')

    def test_tables_extracted(self):
        sql = """
            SELECT u.name, p.name
            FROM users u
            JOIN orders o ON u.id = o.user_id
            JOIN order_items oi ON o.id = oi.order_id
            JOIN products p ON oi.product_id = p.id
        """
        result = validate_sql(sql)
        assert set(result.tables_used) == {"users", "orders", "order_items", "products"}


class TestInjectionAttempts:
    """Tests for SQL injection attempts."""

    def test_union_injection(self):
        sql = "SELECT * FROM users WHERE id = 1 UNION SELECT * FROM products"
        result = validate_sql(sql)
        # UNION is allowed in SELECT, but should not allow data exfiltration
        # This is a valid SELECT with UNION
        assert result.is_valid is True

    def test_comment_injection(self):
        sql = "SELECT * FROM users WHERE id = 1; -- DROP TABLE users"
        result = validate_sql(sql)
        assert result.is_valid is False

    def test_always_true_injection(self):
        sql = "SELECT * FROM users WHERE id = 1 OR 1=1"
        result = validate_sql(sql)
        # This is syntactically valid, validator doesn't check logic
        assert result.is_valid is True

    def test_nested_comment_injection(self):
        sql = "SELECT * FROM users /* DROP TABLE users */ WHERE id = 1"
        result = validate_sql(sql)
        # Comment with DROP should trigger warning
        assert len(result.warnings) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])