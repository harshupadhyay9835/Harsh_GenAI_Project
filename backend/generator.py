"""
NL2SQL Generator using Google Gemini.
Converts natural language to SQL with schema context.
"""

import json
import os
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict
from google import genai
from google.genai import types

from .schema_context import SchemaContextBuilder
from .validator import validate_sql, ValidationResult


@dataclass
class NL2SQLResult:
    sql: str
    explanation: str
    confidence: float
    tables_used: list[str]
    warnings: list[str]
    clarification_needed: bool = False
    clarification_question: Optional[str] = None


class NL2SQLGenerator:
    SYSTEM_PROMPT = """You are a PostgreSQL expert. Generate SQL queries for any operation: SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, etc.

Rules:
1. Generate appropriate SQL for the user's request (SELECT, DDL, or DML)
2. Never generate multiple statements
3. Use CTEs for complex logic
4. Always qualify column names with table aliases when joining
5. Use explicit column lists, not SELECT *
6. For SELECT queries, add reasonable LIMIT (default 100) if not specified
7. For DDL/DML, be precise and follow PostgreSQL syntax

Output JSON with:
- sql: the SQL query string
- explanation: what the query does in plain English
- confidence: 0.0 to 1.0
- tables_used: array of table names
- warnings: array of any warnings

If the question is ambiguous or cannot be answered from the schema, return:
{
  "clarification_needed": true,
  "clarification_question": "Your clarifying question here",
  "sql": "",
  "explanation": "",
  "confidence": 0.0,
  "tables_used": [],
  "warnings": []
}"""

    def __init__(
        self,
        schema_builder: SchemaContextBuilder,
        api_key: Optional[str] = None,
        model: str = "gemini-3.5-flash-lite"
    ):
        self.schema_builder = schema_builder
        self.model = model
        api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY not provided")
        self.client = genai.Client(api_key=api_key)

    def generate(self, question: str, max_retries: int = 2) -> NL2SQLResult:
        """Generate SQL from natural language question."""
        schema_json = self.schema_builder.get_schema_for_llm()

        user_prompt = f"""Database Schema:
{schema_json}

Question: {question}

Generate the SQL query."""

        for attempt in range(max_retries + 1):
            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=self.SYSTEM_PROMPT,
                        temperature=0.1,
                        max_output_tokens=2048,
                        response_mime_type="application/json"
                    )
                )

                result_text = response.text.strip()
                parsed = json.loads(result_text)

                # Handle clarification
                if parsed.get("clarification_needed"):
                    return NL2SQLResult(
                        sql="",
                        explanation="",
                        confidence=0.0,
                        tables_used=[],
                        warnings=[],
                        clarification_needed=True,
                        clarification_question=parsed.get("clarification_question", "Could you clarify your question?")
                    )

                # Validate the generated SQL
                sql = parsed.get("sql", "").strip()
                validation = validate_sql(sql)

                if not validation.is_valid:
                    # Try to fix by retrying with error feedback
                    if attempt < max_retries:
                        user_prompt = f"""Database Schema:
{schema_json}

Question: {question}

Previous attempt failed validation:
{'; '.join(validation.errors)}

Please fix the SQL query."""
                        continue
                    else:
                        return NL2SQLResult(
                            sql="",
                            explanation="",
                            confidence=0.0,
                            tables_used=[],
                            warnings=validation.errors,
                            clarification_needed=False
                        )

                return NL2SQLResult(
                    sql=sql,
                    explanation=parsed.get("explanation", ""),
                    confidence=float(parsed.get("confidence", 0.5)),
                    tables_used=parsed.get("tables_used", validation.tables_used),
                    warnings=validation.warnings + parsed.get("warnings", []),
                    clarification_needed=False
                )

            except json.JSONDecodeError as e:
                if attempt < max_retries:
                    user_prompt = f"""Database Schema:
{schema_json}

Question: {question}

Previous response was not valid JSON. Please return only valid JSON."""
                    continue
                return NL2SQLResult(
                    sql="",
                    explanation="",
                    confidence=0.0,
                    tables_used=[],
                    warnings=[f"LLM response parsing failed: {str(e)}"]
                )
            except Exception as e:
                if attempt < max_retries:
                    continue
                return NL2SQLResult(
                    sql="",
                    explanation="",
                    confidence=0.0,
                    tables_used=[],
                    warnings=[f"Generation error: {str(e)}"]
                )

        return NL2SQLResult(
            sql="",
            explanation="",
            confidence=0.0,
            tables_used=[],
            warnings=["Max retries exceeded"]
        )