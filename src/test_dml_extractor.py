"""
Tests for DML Metadata Extractor fixes:
1. Join relationships correctly mapped (type, left_table derivation)
2. Table and column aliases properly tracked and resolved
"""

import sys
import os
import pytest
import sqlglot
from sqlglot import exp

# Add src to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dml_metadata_extractor import DMLMetadataExtractor, TransformationType


@pytest.fixture
def extractor():
    """Fresh DMLMetadataExtractor for each test."""
    return DMLMetadataExtractor()


def parse_select(sql: str) -> exp.Select:
    """Parse SQL and return the Select AST."""
    ast = sqlglot.parse_one(sql)
    # For CREATE VIEW, drill into the inner SELECT
    if isinstance(ast, exp.Create):
        ast = ast.expression
    return ast


# ──────────────────────────────────────────────
# BUG 1: Join Relationship Tests
# ──────────────────────────────────────────────

class TestJoinType:
    """Tests for correct join_type extraction."""

    def test_inner_join_type(self, extractor):
        """INNER JOIN should produce join_type='INNER', not empty string."""
        sql = "SELECT * FROM a INNER JOIN b ON a.id = b.id"
        ast = parse_select(sql)
        result = extractor.extract_from_ast(ast, sql)

        assert len(result.join_relationships) == 1
        join = result.join_relationships[0]
        assert join.join_type.upper() == "INNER" or "INNER" in join.join_type.upper(), \
            f"Expected 'INNER', got '{join.join_type}'"

    def test_left_join_type(self, extractor):
        """LEFT JOIN should produce join_type containing 'LEFT'."""
        sql = "SELECT * FROM a LEFT JOIN b ON a.id = b.id"
        ast = parse_select(sql)
        result = extractor.extract_from_ast(ast, sql)

        join = result.join_relationships[0]
        assert "LEFT" in join.join_type.upper(), \
            f"Expected 'LEFT' in join_type, got '{join.join_type}'"

    def test_right_outer_join_type(self, extractor):
        """RIGHT OUTER JOIN should produce join_type containing 'RIGHT'."""
        sql = "SELECT * FROM a RIGHT OUTER JOIN b ON a.id = b.id"
        ast = parse_select(sql)
        result = extractor.extract_from_ast(ast, sql)

        join = result.join_relationships[0]
        assert "RIGHT" in join.join_type.upper(), \
            f"Expected 'RIGHT' in join_type, got '{join.join_type}'"

    def test_cross_join_type(self, extractor):
        """CROSS JOIN should produce join_type='CROSS'."""
        sql = "SELECT * FROM a CROSS JOIN b"
        ast = parse_select(sql)
        result = extractor.extract_from_ast(ast, sql)

        join = result.join_relationships[0]
        assert "CROSS" in join.join_type.upper(), \
            f"Expected 'CROSS' in join_type, got '{join.join_type}'"


class TestMultiJoinLeftTable:
    """Tests for correct left_table derivation from ON conditions."""

    def test_multi_join_back_reference(self, extractor):
        """When 3rd JOIN references the 1st table, left_table should be the 1st table."""
        sql = """
            SELECT c.name, o.total, a.city
            FROM customers c
            JOIN orders o ON c.id = o.customer_id
            JOIN addresses a ON c.id = a.customer_id
        """
        ast = parse_select(sql)
        result = extractor.extract_from_ast(ast, sql)

        assert len(result.join_relationships) == 2

        # JOIN 1: customers -> orders
        j1 = result.join_relationships[0]
        assert j1.left_table == "customers", f"Join 1 left_table: expected 'customers', got '{j1.left_table}'"
        assert j1.right_table == "orders", f"Join 1 right_table: expected 'orders', got '{j1.right_table}'"

        # JOIN 2: customers -> addresses (NOT orders -> addresses)
        j2 = result.join_relationships[1]
        assert j2.left_table == "customers", f"Join 2 left_table: expected 'customers', got '{j2.left_table}'"
        assert j2.right_table == "addresses", f"Join 2 right_table: expected 'addresses', got '{j2.right_table}'"

    def test_multi_join_chain(self, extractor):
        """When 3rd JOIN references the 2nd table, left_table should be the 2nd table."""
        sql = """
            SELECT *
            FROM customers c
            JOIN orders o ON c.id = o.customer_id
            JOIN order_items oi ON o.id = oi.order_id
        """
        ast = parse_select(sql)
        result = extractor.extract_from_ast(ast, sql)

        # JOIN 2: orders -> order_items
        j2 = result.join_relationships[1]
        assert j2.left_table == "orders", f"Join 2 left_table: expected 'orders', got '{j2.left_table}'"
        assert j2.right_table == "order_items", f"Join 2 right_table: expected 'order_items', got '{j2.right_table}'"


# ──────────────────────────────────────────────
# BUG 2: Alias Tests
# ──────────────────────────────────────────────

class TestTableAliases:
    """Tests for table alias extraction and mapping."""

    def test_table_alias_map(self, extractor):
        """table_aliases should map alias -> real table name."""
        sql = "SELECT c.name FROM customers c JOIN orders o ON c.id = o.customer_id"
        ast = parse_select(sql)
        result = extractor.extract_from_ast(ast, sql)

        assert result.table_aliases.get("c") == "customers", \
            f"Expected alias 'c' -> 'customers', got {result.table_aliases}"
        assert result.table_aliases.get("o") == "orders", \
            f"Expected alias 'o' -> 'orders', got {result.table_aliases}"

    def test_no_alias_tables(self, extractor):
        """Tables without aliases should produce an empty alias map."""
        sql = "SELECT name FROM customers"
        ast = parse_select(sql)
        result = extractor.extract_from_ast(ast, sql)

        assert result.table_aliases == {}, \
            f"Expected empty alias map, got {result.table_aliases}"


class TestSourceColumnAliasResolution:
    """Tests that source column references resolve aliases to real table names."""

    def test_source_column_resolves_alias(self, extractor):
        """c.name should resolve to table='customers', not table='c'."""
        sql = "SELECT c.name FROM customers c"
        ast = parse_select(sql)
        result = extractor.extract_from_ast(ast, sql)

        assert len(result.column_transformations) == 1
        src = result.column_transformations[0].source_columns[0]
        assert src['table'] == "customers", \
            f"Expected resolved table 'customers', got '{src['table']}'"
        assert src.get('table_alias') == "c", \
            f"Expected table_alias 'c', got '{src.get('table_alias')}'"

    def test_source_column_no_alias(self, extractor):
        """Unaliased table reference should remain as-is."""
        sql = "SELECT customers.name FROM customers"
        ast = parse_select(sql)
        result = extractor.extract_from_ast(ast, sql)

        src = result.column_transformations[0].source_columns[0]
        assert src['table'] == "customers", \
            f"Expected 'customers', got '{src['table']}'"


class TestColumnAliases:
    """Tests for column alias tracking."""

    def test_column_alias_map(self, extractor):
        """Column aliases like 'total' should be captured."""
        sql = "SELECT SUM(amount) AS total, name AS customer_name FROM orders"
        ast = parse_select(sql)
        result = extractor.extract_from_ast(ast, sql)

        assert "total" in result.column_aliases, \
            f"Expected 'total' in column_aliases, got {result.column_aliases}"
        assert "customer_name" in result.column_aliases, \
            f"Expected 'customer_name' in column_aliases, got {result.column_aliases}"


class TestOnConditionAliasResolution:
    """Tests that ON conditions resolve aliases to real table names."""

    def test_on_conditions_resolve_alias(self, extractor):
        """ON c.id = o.customer_id should have real table names, not aliases."""
        sql = "SELECT * FROM customers c JOIN orders o ON c.id = o.customer_id"
        ast = parse_select(sql)
        result = extractor.extract_from_ast(ast, sql)

        cond = result.join_relationships[0].on_conditions[0]
        assert cond['left_table'] == "customers", \
            f"ON left_table: expected 'customers', got '{cond['left_table']}'"
        assert cond['right_table'] == "orders", \
            f"ON right_table: expected 'orders', got '{cond['right_table']}'"
        # Also verify aliases are preserved
        assert cond.get('left_table_alias') == "c"
        assert cond.get('right_table_alias') == "o"


class TestJoinAliases:
    """Tests that JoinRelationship stores alias info."""

    def test_join_has_table_aliases(self, extractor):
        """JoinRelationship should carry alias metadata."""
        sql = "SELECT * FROM customers c JOIN orders o ON c.id = o.customer_id"
        ast = parse_select(sql)
        result = extractor.extract_from_ast(ast, sql)

        join = result.join_relationships[0]
        assert join.left_table == "customers"
        assert join.right_table == "orders"
        assert join.left_table_alias == "c"
        assert join.right_table_alias == "o"


class TestRealWorldOracle:
    """Smoke test with real Oracle SQL to ensure no crashes."""

    def test_real_oracle_view_no_crash(self, extractor):
        """The VW_STG_GEO_CAPTURE_OUT view with subqueries and Oracle syntax should not crash."""
        sql = """
            SELECT first_name, last_name, email_address
            FROM (
                SELECT DISTINCT
                    h.email_address,
                    h.phone_number,
                    s.zip_cd_5 AS zip_code
                FROM stg_pos3_tender t,
                     stg_pos4_basket h,
                     tbmzb_store s
                WHERE t.register_num = h.register_num
                  AND t.store_number = h.store_number
                  AND s.store_num = h.store_number
            )
        """
        ast = parse_select(sql)
        # Should not raise an exception
        result = extractor.extract_from_ast(ast, sql)
        assert result is not None
        assert result.query_type == "SELECT"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
