"""
Metadata Extractor for DDL Statements
Extracts table definitions, columns, constraints, and relationships
"""

import logging
import sqlglot
from sqlglot import exp
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
from logger import get_logger

logger = get_logger(__name__, level=logging.DEBUG)


class ConstraintType(Enum):
    """Types of database constraints"""
    PRIMARY_KEY = "PRIMARY_KEY"
    FOREIGN_KEY = "FOREIGN_KEY"
    UNIQUE = "UNIQUE"
    CHECK = "CHECK"
    NOT_NULL = "NOT_NULL"
    DEFAULT = "DEFAULT"


@dataclass
class ColumnMetadata:
    """Metadata for a database column"""
    name: str
    data_type: str
    nullable: bool = True
    default_value: Optional[str] = None
    primary_key: bool = False
    unique: bool = False
    auto_increment: bool = False
    comment: Optional[str] = None
    position: int = 0
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return asdict(self)


@dataclass
class ConstraintMetadata:
    """Metadata for table constraints"""
    name: Optional[str]
    type: ConstraintType
    columns: List[str]
    referenced_table: Optional[str] = None
    referenced_columns: Optional[List[str]] = None
    check_expression: Optional[str] = None
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        data = asdict(self)
        data['type'] = self.type.value
        return data


@dataclass
class TableMetadata:
    """Metadata for a database table"""
    name: str
    schema: Optional[str] = None
    columns: List[ColumnMetadata] = None
    constraints: List[ConstraintMetadata] = None
    comment: Optional[str] = None
    table_type: str = "TABLE"  # TABLE, VIEW, etc.
    
    def __post_init__(self):
        if self.columns is None:
            self.columns = []
        if self.constraints is None:
            self.constraints = []
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            'name': self.name,
            'schema': self.schema,
            'columns': [col.to_dict() for col in self.columns],
            'constraints': [cons.to_dict() for cons in self.constraints],
            'comment': self.comment,
            'table_type': self.table_type
        }
    
    def get_column(self, name: str) -> Optional[ColumnMetadata]:
        """Get column by name"""
        for col in self.columns:
            if col.name.lower() == name.lower():
                return col
        return None
    
    def get_primary_key_columns(self) -> List[str]:
        """Get list of primary key column names"""
        pk_cols = [col.name for col in self.columns if col.primary_key]
        
        # Also check constraints
        for constraint in self.constraints:
            if constraint.type == ConstraintType.PRIMARY_KEY:
                pk_cols.extend(constraint.columns)
        
        return list(set(pk_cols))
    
    def get_foreign_keys(self) -> List[ConstraintMetadata]:
        """Get all foreign key constraints"""
        return [c for c in self.constraints if c.type == ConstraintType.FOREIGN_KEY]


class DDLMetadataExtractor:
    """
    Extracts metadata from DDL statements (CREATE TABLE, ALTER TABLE, etc.)
    """
    
    def __init__(self):
        self.tables: Dict[str, TableMetadata] = {}
    
    def extract_from_ast(self, ast, statement: str) -> Optional[TableMetadata]:
        """
        Extract metadata from a parsed AST
        
        Args:
            ast: Parsed sqlglot AST
            statement: Original SQL statement
            
        Returns:
            TableMetadata object or None
        """
        if isinstance(ast, exp.Create):
            return self._extract_create_table(ast, statement)
        elif isinstance(ast, exp.Alter):
            return self._extract_alter_table(ast)
        
        return None
    
    def _extract_create_table(self, ast: exp.Create, statement: str) -> Optional[TableMetadata]:
        """
        Extract metadata from CREATE TABLE statement
        
        Args:
            ast: CREATE statement AST
            statement: Original SQL
            
        Returns:
            TableMetadata object
        """
        # Get table name
        table_name = None
        schema_name = None
        
        if isinstance(ast.this, exp.Schema):
            table_expr = ast.this.this
            if isinstance(table_expr, exp.Table):
                table_name = table_expr.name
                if table_expr.db:
                    schema_name = table_expr.db
        
        if not table_name:
            return None
        
        logger.debug(f"Table Name: {table_name}")
        logger.debug(f"Schema Name: {schema_name}")
        
        table_meta = TableMetadata(
            name=table_name,
            schema=schema_name
        )
        
        # Extract columns
        if isinstance(ast.this, exp.Schema):
            position = 0
            for expr in ast.this.expressions:
                if isinstance(expr, exp.ColumnDef):
                    col_meta = self._extract_column_definition(expr, position)
                    table_meta.columns.append(col_meta)
                    position += 1
                elif isinstance(expr, exp.PrimaryKey):
                    # Table-level primary key constraint
                    pk_constraint = self._extract_primary_key_constraint(expr)
                    table_meta.constraints.append(pk_constraint)
                elif isinstance(expr, exp.ForeignKey):
                    # Table-level foreign key constraint
                    fk_constraint = self._extract_foreign_key_constraint(expr)
                    table_meta.constraints.append(fk_constraint)
                elif isinstance(expr, exp.UniqueColumnConstraint) or isinstance(expr, exp.Unique):
                    # Unique constraint
                    unique_constraint = self._extract_unique_constraint(expr)
                    table_meta.constraints.append(unique_constraint)
        
        # Store in cache
        self.tables[table_name] = table_meta
        
        return table_meta
    
    def _extract_column_definition(self, col_def: exp.ColumnDef, position: int) -> ColumnMetadata:
        """
        Extract column metadata from ColumnDef expression
        
        Args:
            col_def: ColumnDef expression
            position: Column position in table
            
        Returns:
            ColumnMetadata object
        """
        col_name = col_def.this.name if col_def.this else "unknown"
        
        # Get data type
        data_type = "UNKNOWN"
        if col_def.kind:
            data_type = col_def.kind.sql()
        
        # Initialize column metadata
        col_meta = ColumnMetadata(
            name=col_name,
            data_type=data_type,
            position=position,
            nullable=True  # Default to nullable
        )

        # Need Column lvl foreign key constraint too?
        
        # Extract constraints
        if col_def.constraints:
            for constraint in col_def.constraints:
                if isinstance(constraint.kind, exp.NotNullColumnConstraint):
                    col_meta.nullable = False
                elif isinstance(constraint.kind, exp.PrimaryKeyColumnConstraint):
                    col_meta.primary_key = True
                    col_meta.nullable = False
                elif isinstance(constraint.kind, exp.UniqueColumnConstraint):
                    col_meta.unique = True
                elif isinstance(constraint.kind, exp.DefaultColumnConstraint):
                    col_meta.default_value = constraint.this.sql() if constraint.this else None
                elif isinstance(constraint.kind, exp.AutoIncrementColumnConstraint):
                    col_meta.auto_increment = True
        
        return col_meta
    
    def _extract_primary_key_constraint(self, pk_expr: exp.PrimaryKey) -> ConstraintMetadata:
        """
        Extract primary key constraint metadata
        
        Args:
            pk_expr: PrimaryKey expression
            
        Returns:
            ConstraintMetadata object
        """
        columns = []
        if pk_expr.expressions:
            for col_expr in pk_expr.expressions:
                if isinstance(col_expr, exp.Column):
                    columns.append(col_expr.name)
        
        return ConstraintMetadata(
            name=None,
            type=ConstraintType.PRIMARY_KEY,
            columns=columns
        )
    
    def _extract_foreign_key_constraint(self, fk_expr: exp.ForeignKey) -> ConstraintMetadata:
        """
        Extract foreign key constraint metadata
        
        Args:
            fk_expr: ForeignKey expression
            
        Returns:
            ConstraintMetadata object
        """

        logger.debug(f"Extracting foreign key constraint: {repr(fk_expr)}")

        columns = []
        # if fk_expr.expressions:
        #     for col_expr in fk_expr.expressions:
        #         if isinstance(col_expr, exp.Column):
        #             columns.append(col_expr.name)

        if fk_expr.expressions:
            for col_expr in fk_expr.expressions:
                logger.debug(f"Foreign key column expression: {repr(col_expr)}")
                columns.append(col_expr.name)
        
        logger.debug(f"Foreign key columns: {columns}")

        # Get referenced table and columns
        referenced_table = None
        referenced_columns = []
        
        if isinstance(fk_expr, exp.ForeignKey):
            # ref = fk_expr.reference -- not compatable with sqlglot version
            ref = fk_expr.args.get("reference")
            tbl = ref.this.this
            logger.debug(f"Table expression: {repr(tbl)}")

            if isinstance(tbl, exp.Table):
                logger.debug(f"Referenced table expression: {repr(tbl)}")
                referenced_table = tbl.name
            for col in ref.this.expressions:
                referenced_columns.append(col.name)
        
        logger.debug(f"Referenced table: {referenced_table}")
        logger.debug(f"Referenced columns: {referenced_columns}")
        
        return ConstraintMetadata(
            name=None,
            type=ConstraintType.FOREIGN_KEY,
            columns=columns,
            referenced_table=referenced_table,
            referenced_columns=referenced_columns if referenced_columns else None
        )
    
    def _extract_unique_constraint(self, unique_expr) -> ConstraintMetadata:
        """
        Extract unique constraint metadata
        
        Args:
            unique_expr: Unique constraint expression
            
        Returns:
            ConstraintMetadata object
        """
        columns = []
        if hasattr(unique_expr, 'expressions') and unique_expr.expressions:
            for col_expr in unique_expr.expressions:
                if isinstance(col_expr, exp.Column):
                    columns.append(col_expr.name)
        
        return ConstraintMetadata(
            name=None,
            type=ConstraintType.UNIQUE,
            columns=columns
        )
    
    def _extract_alter_table(self, ast: exp.Alter) -> Optional[TableMetadata]:
        """
        Extract metadata from ALTER TABLE statement
        
        Args:
            ast: ALTER statement AST
            
        Returns:
            TableMetadata object or None
        """
        # Get table name
        table_name = None
        if ast.this and isinstance(ast.this, exp.Table):
            table_name = ast.this.name
        
        if not table_name:
            return None
        
        # Get existing table or create new
        table_meta = self.tables.get(table_name)
        if not table_meta:
            table_meta = TableMetadata(name=table_name)
            self.tables[table_name] = table_meta
        
        # Process ALTER actions
        if ast.actions:
            for action in ast.actions:
                if isinstance(action, exp.ColumnDef):
                    # ADD COLUMN
                    position = len(table_meta.columns)
                    col_meta = self._extract_column_definition(action, position)
                    table_meta.columns.append(col_meta)
        
        return table_meta
    
    def get_all_tables(self) -> List[TableMetadata]:
        """Get all extracted table metadata"""
        return list(self.tables.values())
    
    def get_table(self, name: str) -> Optional[TableMetadata]:
        """Get table metadata by name"""
        return self.tables.get(name)
    
    def get_relationships(self) -> List[Dict]:
        """
        Get all foreign key relationships
        
        Returns:
            List of relationship dictionaries
        """
        relationships = []
        
        for table in self.tables.values():
            for fk in table.get_foreign_keys():
                relationships.append({
                    'source_table': table.name,
                    'source_columns': fk.columns,
                    'target_table': fk.referenced_table,
                    'target_columns': fk.referenced_columns,
                    'constraint_name': fk.name
                })
        
        return relationships


# Example usage
if __name__ == "__main__":
    from sql_parser import SQLParser, SQLDialect
    
    sample_ddl = """
    CREATE TABLE users.customers (
        id INT PRIMARY KEY AUTO_INCREMENT,
        name VARCHAR(100) NOT NULL,
        email VARCHAR(100) UNIQUE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    
    CREATE TABLE orders (
        order_id INT PRIMARY KEY,
        customer_id INT NOT NULL,
        order_date DATE,
        total_amount DECIMAL(10,2),
        FOREIGN KEY (customer_id) REFERENCES customers(id)
    );
    """
    
    parser = SQLParser(SQLDialect.MYSQL)
    statements = parser.parse_file(sample_ddl)
    
    extractor = DDLMetadataExtractor()
    
    for stmt in statements:
        if stmt['parsed_successfully']:
            table_meta = extractor.extract_from_ast(stmt['ast'], stmt['statement'])
            if table_meta:
                print(f"\nTable: {table_meta.name}")
                print(f"Columns: {len(table_meta.columns)}")
                for col in table_meta.columns:
                    print(f"  - {col.name}: {col.data_type} (PK: {col.primary_key}, Nullable: {col.nullable})")
                
                print(f"Constraints: {len(table_meta.constraints)}")
                for cons in table_meta.constraints:
                    print(f"  - {cons.type.value}: {cons.columns}")
    
    print("\n\nRelationships:")
    for rel in extractor.get_relationships():
        print(f"  {rel['source_table']}.{rel['source_columns']} -> {rel['target_table']}.{rel['target_columns']}")