"""
Tests for NL2SQL Generator with mocked LLM.
"""

import json
import pytest
from unittest.mock import Mock, patch, MagicMock
from backend.generator import NL2SQLGenerator, NL2SQLResult
from backend.schema_context import SchemaContextBuilder


class MockSchemaBuilder:
    """Mock schema builder for testing."""

    def get_schema_for_llm(self, force_refresh=False):
        return '{"tables":[{"name":"users","columns":[{"name":"id","type":"integer","nullable":false,"pk":true},{"name":"email","type":"varchar","nullable":false},{"name":"name","type":"varchar","nullable":false}],"foreign_keys":[]},{"name":"orders","columns":[{"name":"id","type":"integer","nullable":false,"pk":true},{"name":"user_id","type":"integer","nullable":false,"fk":"users"},{"name":"status","type":"varchar","nullable":false},{"name":"total_cents","type":"integer","nullable":false}],"foreign_keys":[{"column":"user_id","referred_table":"users","referred_column":"id"}]}]}'

    def get_table_names(self):
        return ["users", "orders"]

    def build_schema_context(self, force_refresh=False):
        return None


@patch('backend.generator.genai.Client')
def test_generator_success(mock_client_class):
    """Test successful SQL generation."""
    # Setup mock
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    mock_response = MagicMock()
    mock_response.text = json.dumps({
        "sql": "SELECT u.name, o.total_cents FROM users u JOIN orders o ON u.id = o.user_id WHERE u.email = 'alice@example.com'",
        "explanation": "Get orders for Alice",
        "confidence": 0.95,
        "tables_used": ["users", "orders"],
        "warnings": []
    })
    mock_client.models.generate_content.return_value = mock_response

    # Create generator
    schema_builder = MockSchemaBuilder()
    generator = NL2SQLGenerator(schema_builder, api_key="test-key")

    # Generate
    result = generator.generate("Show me Alice's orders")

    # Assert
    assert isinstance(result, NL2SQLResult)
    assert result.clarification_needed is False
    assert "Alice" in result.explanation or "alice" in result.explanation.lower()
    assert result.confidence > 0
    assert "users" in result.tables_used
    assert "orders" in result.tables_used
    assert "JOIN" in result.sql.upper()


@patch('backend.generator.genai.Client')
def test_generator_clarification(mock_client_class):
    """Test clarification response."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    mock_response = MagicMock()
    mock_response.text = json.dumps({
        "clarification_needed": True,
        "clarification_question": "Did you mean orders for a specific user?",
        "sql": "",
        "explanation": "",
        "confidence": 0.0,
        "tables_used": [],
        "warnings": []
    })
    mock_client.models.generate_content.return_value = mock_response

    schema_builder = MockSchemaBuilder()
    generator = NL2SQLGenerator(schema_builder, api_key="test-key")

    result = generator.generate("Show me stuff")

    assert result.clarification_needed is True
    assert result.clarification_question is not None
    assert result.sql == ""


@patch('backend.generator.genai.Client')
def test_generator_invalid_sql_retry(mock_client_class):
    """Test retry on invalid SQL."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    # First response: invalid SQL (GRANT - should be blocked)
    mock_response1 = MagicMock()
    mock_response1.text = json.dumps({
        "sql": "GRANT SELECT ON users TO public",
        "explanation": "Grant select permission",
        "confidence": 0.5,
        "tables_used": ["users"],
        "warnings": []
    })

    # Second response: valid SQL
    mock_response2 = MagicMock()
    mock_response2.text = json.dumps({
        "sql": "SELECT * FROM users WHERE email = 'test@test.com'",
        "explanation": "Find user",
        "confidence": 0.9,
        "tables_used": ["users"],
        "warnings": []
    })

    mock_client.models.generate_content.side_effect = [mock_response1, mock_response2]

    schema_builder = MockSchemaBuilder()
    generator = NL2SQLGenerator(schema_builder, api_key="test-key", model="test-model")

    result = generator.generate("Find user", max_retries=1)

    # Should have retried and succeeded
    assert result.clarification_needed is False
    assert "SELECT" in result.sql.upper()
    assert mock_client.models.generate_content.call_count == 2


@patch('backend.generator.genai.Client')
def test_generator_json_decode_error(mock_client_class):
    """Test handling of invalid JSON response."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    mock_response = MagicMock()
    mock_response.text = "This is not valid JSON"
    mock_client.models.generate_content.return_value = mock_response

    schema_builder = MockSchemaBuilder()
    generator = NL2SQLGenerator(schema_builder, api_key="test-key")

    result = generator.generate("Test question", max_retries=0)

    assert result.confidence == 0.0
    assert len(result.warnings) > 0
    assert "parsing failed" in result.warnings[0].lower()


@patch('backend.generator.genai.Client')
def test_generator_exception_handling(mock_client_class):
    """Test handling of LLM API exceptions."""
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client

    mock_client.models.generate_content.side_effect = Exception("API Error")

    schema_builder = MockSchemaBuilder()
    generator = NL2SQLGenerator(schema_builder, api_key="test-key")

    result = generator.generate("Test question", max_retries=0)

    assert result.confidence == 0.0
    assert len(result.warnings) > 0
    assert "generation error" in result.warnings[0].lower()


def test_nl2sql_result_dataclass():
    """Test NL2SQLResult dataclass."""
    result = NL2SQLResult(
        sql="SELECT 1",
        explanation="Test",
        confidence=0.8,
        tables_used=["test"],
        warnings=[]
    )
    assert result.sql == "SELECT 1"
    assert result.confidence == 0.8
    assert result.clarification_needed is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])