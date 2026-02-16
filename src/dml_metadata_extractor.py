"""
Metadata Extractor for DML Statements
Extracts data flow from SELECT, INSERT, UPDATE, DELETE statements
Tracks column transformations and lineage
"""

import sqlglot
from sqlglot import exp
from typing import List, Dict, Optional, Set, Any, Tuple
from dataclasses import dataclass, asdict, field
from enum import Enum


class TransformationType(Enum):
    """Types of column transformations"""
    DIRECT = "DIRECT"  # Direct column reference
    CALCULATED = "CALCULATED"  # Mathematical operation
    CONCATENATION = "CONCATENATION"  # String concatenation
    CASE_WHEN = "CASE_WHEN"  # Conditional logic
    AGGREGATE = "AGGREGATE"  # SUM, COUNT, AVG, etc.
    CAST = "CAST"  # Type conversion
    FUNCTION = "FUNCTION"  # Function call
    SUBQUERY = "SUBQUERY"  # Subquery result
    LITERAL = "LITERAL"  # Literal value


@dataclass
class ColumnTransformation:
    """Represents a column transformation in a query"""
    target_column: str  # Output column name
    target_alias: Optional[str]  # Column alias
    source_columns: List[Dict[str, str]]  # List of {table: str, column: str}
    transformation_type: TransformationType
    expression: str  # Original SQL expression
    function_name: Optional[str] = None  # If it's a function, which one
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        data = asdict(self)
        data['transformation_type'] = self.transformation_type.value
        return data


@dataclass
class JoinRelationship:
    """Represents a JOIN between tables"""
    left_table: str
    right_table: str
    join_type: str  # INNER, LEFT, RIGHT, FULL, CROSS
    on_conditions: List[Dict]  # List of join conditions
    left_table_alias: Optional[str] = None
    right_table_alias: Optional[str] = None
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return asdict(self)


@dataclass
class QueryMetadata:
    """Metadata for a DML query"""
    query_type: str  # SELECT, INSERT, UPDATE, DELETE
    source_tables: List[str]
    target_table: Optional[str]  # For INSERT/UPDATE
    column_transformations: List[ColumnTransformation]
    join_relationships: List[JoinRelationship]
    where_conditions: Optional[str]
    group_by_columns: List[str]
    having_condition: Optional[str]
    order_by_columns: List[str]
    is_cte: bool = False
    cte_name: Optional[str] = None
    table_aliases: Dict[str, str] = field(default_factory=dict)  # alias -> real table name
    column_aliases: Dict[str, str] = field(default_factory=dict)  # alias -> expression
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            'query_type': self.query_type,
            'source_tables': self.source_tables,
            'target_table': self.target_table,
            'column_transformations': [t.to_dict() for t in self.column_transformations],
            'join_relationships': [j.to_dict() for j in self.join_relationships],
            'where_conditions': self.where_conditions,
            'group_by_columns': self.group_by_columns,
            'having_condition': self.having_condition,
            'order_by_columns': self.order_by_columns,
            'is_cte': self.is_cte,
            'cte_name': self.cte_name,
            'table_aliases': self.table_aliases,
            'column_aliases': self.column_aliases
        }


class DMLMetadataExtractor:
    """
    Extracts metadata and lineage from DML statements
    """
    
    def __init__(self):
        self.queries: List[QueryMetadata] = []
        self.cte_definitions: Dict[str, QueryMetadata] = {}
        self._current_alias_map: Dict[str, str] = {}  # alias -> real table name for current query
    
    def extract_from_ast(self, ast, statement: str) -> Optional[QueryMetadata]:
        """
        Extract metadata from a DML statement AST
        
        Args:
            ast: Parsed sqlglot AST
            statement: Original SQL statement
            
        Returns:
            QueryMetadata object or None
        """
        if isinstance(ast, exp.Select):
            return self._extract_select(ast, statement)
        elif isinstance(ast, exp.Insert):
            return self._extract_insert(ast)
        elif isinstance(ast, exp.Update):
            return self._extract_update(ast)
        elif isinstance(ast, exp.Delete):
            return self._extract_delete(ast)
        
        return None
    
    def _extract_select(self, select_ast: exp.Select, statement: str) -> QueryMetadata:
        """
        Extract metadata from SELECT statement
        
        Args:
            select_ast: SELECT AST
            statement: Original SQL
            
        Returns:
            QueryMetadata object
        """
        query_meta = QueryMetadata(
            query_type="SELECT",
            source_tables=[],
            target_table=None,
            column_transformations=[],
            join_relationships=[],
            where_conditions=None,
            group_by_columns=[],
            having_condition=None,
            order_by_columns=[]
        )
        
        # Extract CTEs first
        if select_ast.args.get('with'):
            self._extract_ctes(select_ast.args['with'])
        
        # Extract source tables + build alias map
        source_tables, alias_map = self._extract_from_tables(select_ast)
        query_meta.source_tables = source_tables
        query_meta.table_aliases = alias_map
        self._current_alias_map = alias_map
        
        # Extract column transformations (uses alias map for resolution)
        query_meta.column_transformations = self._extract_column_transformations(select_ast)
        
        # Build column aliases from transformations
        column_aliases = {}
        for t in query_meta.column_transformations:
            if t.target_alias:
                column_aliases[t.target_alias] = t.expression
        query_meta.column_aliases = column_aliases
        
        # Extract JOIN relationships (uses alias map for resolution)
        query_meta.join_relationships = self._extract_joins(select_ast)
        
        # Extract WHERE clause
        if select_ast.args.get('where'):
            query_meta.where_conditions = select_ast.args['where'].sql()
        
        # Extract GROUP BY
        if select_ast.args.get('group'):
            group_by = select_ast.args['group']
            if group_by.expressions:
                query_meta.group_by_columns = [
                    expr.sql() for expr in group_by.expressions
                ]
        
        # Extract HAVING
        if select_ast.args.get('having'):
            query_meta.having_condition = select_ast.args['having'].sql()
        
        # Extract ORDER BY
        if select_ast.args.get('order'):
            order_by = select_ast.args['order']
            if order_by.expressions:
                query_meta.order_by_columns = [
                    expr.sql() for expr in order_by.expressions
                ]
        
        self.queries.append(query_meta)
        return query_meta
    
    def _extract_ctes(self, with_expr):
        """
        Extract Common Table Expressions (CTEs)
        
        Args:
            with_expr: WITH clause expression
        """
        if not with_expr.expressions:
            return
        
        for cte in with_expr.expressions:
            if isinstance(cte, exp.CTE):
                cte_name = cte.alias
                cte_query = cte.this
                
                if isinstance(cte_query, exp.Select):
                    cte_meta = self._extract_select(cte_query, cte_query.sql())
                    cte_meta.is_cte = True
                    cte_meta.cte_name = cte_name
                    self.cte_definitions[cte_name] = cte_meta
    
    def _extract_from_tables(self, select_ast: exp.Select) -> Tuple[List[str], Dict[str, str]]:
        """
        Extract all tables referenced in FROM and JOIN clauses,
        along with their alias mappings.
        
        Args:
            select_ast: SELECT AST
            
        Returns:
            Tuple of (list of real table names, dict of alias -> real table name)
        """
        tables = set()
        alias_map = {}  # alias -> real_table_name
        
        # Get FROM clause (use find() for sqlglot v28+ compatibility)
        from_clause = select_ast.find(exp.From)
        if from_clause:
            for table_expr in from_clause.find_all(exp.Table):
                table_name = table_expr.name
                table_alias = table_expr.alias
                if table_name:
                    tables.add(table_name)
                    if table_alias:
                        alias_map[table_alias] = table_name
        
        # Get JOIN clauses
        joins = select_ast.args.get('joins', [])
        for join in joins:
            for table_expr in join.find_all(exp.Table):
                table_name = table_expr.name
                table_alias = table_expr.alias
                if table_name:
                    tables.add(table_name)
                    if table_alias:
                        alias_map[table_alias] = table_name
        
        return list(tables), alias_map
    
    def _extract_column_transformations(self, select_ast: exp.Select) -> List[ColumnTransformation]:
        """
        Extract column transformations from SELECT clause
        
        Args:
            select_ast: SELECT AST
            
        Returns:
            List of ColumnTransformation objects
        """
        transformations = []
        
        expressions = select_ast.expressions
        if not expressions:
            return transformations
        
        for expr in expressions:
            transformation = self._analyze_expression(expr)
            if transformation:
                transformations.append(transformation)
        
        return transformations
    
    def _analyze_expression(self, expr) -> Optional[ColumnTransformation]:
        """
        Analyze a single expression and determine its transformation
        
        Args:
            expr: Expression to analyze
            
        Returns:
            ColumnTransformation object or None
        """
        # Get alias if present
        alias = None
        if isinstance(expr, exp.Alias):
            alias = expr.alias
            expr = expr.this
        
        # Determine target column name
        target_column = alias if alias else self._get_expression_name(expr)
        
        # Analyze transformation type
        source_columns = []
        transformation_type = TransformationType.DIRECT
        function_name = None
        
        if isinstance(expr, exp.Column):
            # Direct column reference
            transformation_type = TransformationType.DIRECT
            raw_table = expr.table if expr.table else None
            resolved_table = self._current_alias_map.get(raw_table, raw_table) if raw_table else None
            source_columns = [{
                'table': resolved_table,
                'table_alias': raw_table,
                'column': expr.name
            }]
        
        elif isinstance(expr, (exp.Add, exp.Sub, exp.Mul, exp.Div)):
            # Mathematical operation
            transformation_type = TransformationType.CALCULATED
            source_columns = self._extract_columns_from_expression(expr)
        
        elif isinstance(expr, exp.Concat):
            # String concatenation
            transformation_type = TransformationType.CONCATENATION
            source_columns = self._extract_columns_from_expression(expr)
        
        elif isinstance(expr, exp.Case):
            # CASE WHEN expression
            transformation_type = TransformationType.CASE_WHEN
            source_columns = self._extract_columns_from_expression(expr)
        
        elif isinstance(expr, (exp.Sum, exp.Count, exp.Avg, exp.Min, exp.Max)):
            # Aggregate function
            transformation_type = TransformationType.AGGREGATE
            function_name = type(expr).__name__.upper()
            source_columns = self._extract_columns_from_expression(expr)
        
        elif isinstance(expr, exp.Cast):
            # Type cast
            transformation_type = TransformationType.CAST
            source_columns = self._extract_columns_from_expression(expr)
        
        elif isinstance(expr, exp.Func):
            # Generic function
            transformation_type = TransformationType.FUNCTION
            function_name = type(expr).__name__
            source_columns = self._extract_columns_from_expression(expr)
        
        elif isinstance(expr, exp.Subquery):
            # Subquery
            transformation_type = TransformationType.SUBQUERY
            source_columns = []  # Subquery columns need recursive analysis
        
        elif isinstance(expr, exp.Literal):
            # Literal value
            transformation_type = TransformationType.LITERAL
            source_columns = []
        
        else:
            # Unknown type - extract columns anyway
            source_columns = self._extract_columns_from_expression(expr)
        
        return ColumnTransformation(
            target_column=target_column,
            target_alias=alias,
            source_columns=source_columns,
            transformation_type=transformation_type,
            expression=expr.sql(),
            function_name=function_name
        )
    
    def _extract_columns_from_expression(self, expr) -> List[Dict[str, str]]:
        """
        Extract all column references from an expression,
        resolving table aliases to real table names.
        
        Args:
            expr: Expression to analyze
            
        Returns:
            List of column dictionaries with resolved table names
        """
        columns = []
        
        for column in expr.find_all(exp.Column):
            raw_table = column.table if column.table else None
            resolved_table = self._current_alias_map.get(raw_table, raw_table) if raw_table else None
            columns.append({
                'table': resolved_table,
                'table_alias': raw_table,
                'column': column.name
            })
        
        return columns
    
    def _get_expression_name(self, expr) -> str:
        """
        Get a name for an expression (for unnamed columns)
        
        Args:
            expr: Expression
            
        Returns:
            Column name string
        """
        if isinstance(expr, exp.Column):
            return expr.name
        elif isinstance(expr, (exp.Sum, exp.Count, exp.Avg, exp.Min, exp.Max)):
            func_name = type(expr).__name__.lower()
            inner = self._get_expression_name(expr.this) if expr.this else "expr"
            return f"{func_name}_{inner}"
        else:
            return "expr"
    
    def _get_from_table(self, select_ast: exp.Select) -> Optional[str]:
        """
        Get the base table name from the FROM clause.
        
        Args:
            select_ast: SELECT AST
            
        Returns:
            Real table name (not alias) or None
        """
        from_clause = select_ast.find(exp.From)
        if from_clause:
            for table_expr in from_clause.find_all(exp.Table):
                return table_expr.name
        return None
    
    def _reverse_alias(self, table_name: str) -> Optional[str]:
        """
        Find the alias for a given real table name.
        
        Args:
            table_name: Real table name
            
        Returns:
            Alias string or None if no alias exists
        """
        for alias, real_name in self._current_alias_map.items():
            if real_name == table_name:
                return alias
        return None
    
    def _extract_joins(self, select_ast: exp.Select) -> List[JoinRelationship]:
        """
        Extract JOIN relationships from query.
        Resolves table aliases to real names and derives left_table
        from ON conditions rather than blind chaining.
        
        Args:
            select_ast: SELECT AST
            
        Returns:
            List of JoinRelationship objects
        """
        relationships = []
        
        # Process JOINs
        joins = select_ast.args.get('joins', [])
        for join in joins:
            # FIX: Properly derive join type from kind + side
            join_side = join.side if hasattr(join, 'side') and join.side else ""
            join_kind = join.kind if hasattr(join, 'kind') and join.kind else ""
            
            if join_side and join_kind:
                resolved_join_type = f"{join_side} {join_kind}"
            elif join_side:
                resolved_join_type = join_side
            elif join_kind:
                resolved_join_type = join_kind
            else:
                resolved_join_type = "INNER"
            
            # Get joined table name + alias
            joined_table = None
            joined_alias = None
            for table_expr in join.find_all(exp.Table):
                joined_table = table_expr.name
                joined_alias = table_expr.alias
                break
            
            # Extract ON conditions (aliases are resolved inside)
            on_conditions = []
            left_table_from_cond = None
            if join.args.get('on'):
                on_expr = join.args['on']
                on_conditions = self._extract_join_conditions(on_expr)
                
                # FIX: Derive left table from ON condition instead of blind chaining
                if on_conditions:
                    cond_left = on_conditions[0].get('left_table')
                    cond_right = on_conditions[0].get('right_table')
                    # The left table in the ON condition that is NOT the joined table
                    if cond_left and cond_left != joined_table:
                        left_table_from_cond = cond_left
                    elif cond_right and cond_right != joined_table:
                        left_table_from_cond = cond_right
            
            # Determine left table: prefer ON condition, fallback to FROM table
            left_table = left_table_from_cond or self._get_from_table(select_ast)
            left_alias = self._reverse_alias(left_table) if left_table else None
            
            if left_table and joined_table:
                relationships.append(JoinRelationship(
                    left_table=left_table,
                    right_table=joined_table,
                    left_table_alias=left_alias,
                    right_table_alias=joined_alias,
                    join_type=resolved_join_type,
                    on_conditions=on_conditions
                ))
        
        return relationships
    
    def _extract_join_conditions(self, on_expr) -> List[Dict]:
        """
        Extract join conditions from ON clause,
        resolving table aliases to real table names.
        
        Args:
            on_expr: ON clause expression
            
        Returns:
            List of condition dictionaries with resolved table names
        """
        conditions = []
        
        # Handle equality conditions
        for eq_expr in on_expr.find_all(exp.EQ):
            left = eq_expr.left
            right = eq_expr.right
            
            if isinstance(left, exp.Column) and isinstance(right, exp.Column):
                left_alias = left.table or None
                right_alias = right.table or None
                conditions.append({
                    'left_table': self._current_alias_map.get(left_alias, left_alias),
                    'left_table_alias': left_alias,
                    'left_column': left.name,
                    'right_table': self._current_alias_map.get(right_alias, right_alias),
                    'right_table_alias': right_alias,
                    'right_column': right.name,
                    'operator': '='
                })
        
        return conditions
    
    def _extract_insert(self, insert_ast: exp.Insert) -> QueryMetadata:
        """Extract metadata from INSERT statement"""
        # Implementation for INSERT
        # Similar structure to SELECT extraction
        pass
    
    def _extract_update(self, update_ast: exp.Update) -> QueryMetadata:
        """Extract metadata from UPDATE statement"""
        # Implementation for UPDATE
        pass
    
    def _extract_delete(self, delete_ast: exp.Delete) -> QueryMetadata:
        """Extract metadata from DELETE statement"""
        # Implementation for DELETE
        pass


# Example usage
if __name__ == "__main__":
    from sql_parser import SQLParser, SQLDialect
    
    sample_query = """
    SELECT 
        c.customer_id,
        c.name AS customer_name,
        COUNT(o.order_id) AS total_orders,
        SUM(o.total_amount) AS total_spent,
        CASE 
            WHEN SUM(o.total_amount) > 1000 THEN 'VIP'
            ELSE 'Regular'
        END AS customer_tier
    FROM customers c
    INNER JOIN orders o ON c.customer_id = o.customer_id
    WHERE o.order_date >= '2024-01-01'
    GROUP BY c.customer_id, c.name
    HAVING COUNT(o.order_id) > 5
    ORDER BY total_spent DESC;
    """
    
    parser = SQLParser(SQLDialect.POSTGRES)
    statements = parser.parse_file(sample_query)
    
    extractor = DMLMetadataExtractor()
    
    for stmt in statements:
        if stmt['parsed_successfully']:
            query_meta = extractor.extract_from_ast(stmt['ast'], stmt['statement'])
            if query_meta:
                print(f"\nQuery Type: {query_meta.query_type}")
                print(f"Source Tables: {query_meta.source_tables}")
                print(f"\nColumn Transformations:")
                for trans in query_meta.column_transformations:
                    print(f"  {trans.target_column} ({trans.transformation_type.value})")
                    print(f"    Sources: {trans.source_columns}")
                    print(f"    Expression: {trans.expression}")
                
                print(f"\nJoin Relationships:")
                for join in query_meta.join_relationships:
                    print(f"  {join.left_table} {join.join_type} JOIN {join.right_table}")
                    print(f"    Conditions: {join.on_conditions}")