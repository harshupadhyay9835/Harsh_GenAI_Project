"""
Schema Context Builder.
Extracts schema from PostgreSQL and builds compact representation for LLM.
"""

import json
import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.engine import Engine
import threading


@dataclass
class ColumnInfo:
    name: str
    type: str
    nullable: bool
    pk: bool = False
    fk: Optional[str] = None


@dataclass
class TableInfo:
    name: str
    columns: List[ColumnInfo]
    foreign_keys: List[Dict[str, Any]]


@dataclass
class SchemaContext:
    tables: List[TableInfo]


class SchemaContextBuilder:
    def __init__(self, database_url: str, cache_ttl: int = 3600):
        self.database_url = database_url
        self.cache_ttl = cache_ttl
        self._cache: Optional[SchemaContext] = None
        self._cache_time: float = 0
        self._lock = threading.Lock()
        self._engine: Optional[Engine] = None

    def _get_engine(self) -> Engine:
        if self._engine is None:
            self._engine = create_engine(self.database_url)
        return self._engine

    def build_schema_context(self, force_refresh: bool = False) -> SchemaContext:
        """Build schema context from database."""
        with self._lock:
            now = time.time()
            if not force_refresh and self._cache and (now - self._cache_time) < self.cache_ttl:
                return self._cache

            engine = self._get_engine()
            inspector = inspect(engine)

            tables = []
            for table_name in inspector.get_table_names():
                columns = []
                pk_columns = set(inspector.get_pk_constraint(table_name).get('constrained_columns', []))

                fk_constraints = inspector.get_foreign_keys(table_name)
                fk_map = {}
                for fk in fk_constraints:
                    for col in fk['constrained_columns']:
                        fk_map[col] = fk['referred_table']

                for col in inspector.get_columns(table_name):
                    col_name = col['name']
                    col_type = str(col['type'])
                    nullable = col.get('nullable', True)
                    is_pk = col_name in pk_columns
                    fk_target = fk_map.get(col_name)

                    columns.append(ColumnInfo(
                        name=col_name,
                        type=col_type,
                        nullable=nullable,
                        pk=is_pk,
                        fk=fk_target
                    ))

                foreign_keys = []
                for fk in fk_constraints:
                    foreign_keys.append({
                        'column': fk['constrained_columns'][0] if fk['constrained_columns'] else '',
                        'referred_table': fk['referred_table'],
                        'referred_column': fk['referred_columns'][0] if fk['referred_columns'] else ''
                    })

                tables.append(TableInfo(
                    name=table_name,
                    columns=columns,
                    foreign_keys=foreign_keys
                ))

            self._cache = SchemaContext(tables=tables)
            self._cache_time = now
            return self._cache

    def get_schema_for_llm(self, force_refresh: bool = False) -> str:
        """Get compact schema representation for LLM prompt."""
        context = self.build_schema_context(force_refresh)

        # Build compact JSON
        schema_dict = {
            "tables": [
                {
                    "name": t.name,
                    "columns": [
                        {
                            "name": c.name,
                            "type": c.type,
                            "nullable": c.nullable,
                            "pk": c.pk,
                            "fk": c.fk
                        }
                        for c in t.columns
                    ],
                    "foreign_keys": t.foreign_keys
                }
                for t in context.tables
            ]
        }

        return json.dumps(schema_dict, separators=(',', ':'))

    def get_table_names(self) -> List[str]:
        """Get list of table names."""
        context = self.build_schema_context()
        return [t.name for t in context.tables]

    def invalidate_cache(self):
        """Invalidate schema cache."""
        with self._lock:
            self._cache = None
            self._cache_time = 0