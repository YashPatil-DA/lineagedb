"""
SQL Parser Component
Parses SQL files and creates Abstract Syntax Trees (ASTs)
Uses sqlglot for multi-dialect support
"""


import sqlglot
from sqlglot import parse_one, exp
from typing import List, Dict, Any, Optional
from enum import Enum
import logging
from logger import get_logger

logger = get_logger(__name__, level=logging.DEBUG)


class SQLDialect(Enum):
    """Supported SQL dialects"""
    POSTGRES = "postgres"
    MYSQL = "mysql"
    ORACLE = "oracle"
    SQLSERVER = "tsql"
    GENERIC = "generic"


class SQLParser:
    """
    Parses SQL statements and creates ASTs for further analysis
    """
    
    def __init__(self, dialect: SQLDialect = SQLDialect.GENERIC):
        """
        Initialize the SQL parser
        
        Args:
            dialect: SQL dialect to use for parsing
        """
        self.dialect = dialect.value
        self.parsed_statements: List[Dict] = []
    
    def parse_file(self, content: str) -> List[Dict]:
        """
        Parse a SQL file containing one or more statements
        
        Args:
            content: SQL file content
            
        Returns:
            List of parsed statement dictionaries
        """
        # Split content into individual statements
        statements = self._split_statements(content)
        logger.debug("Found %d statements in SQL file \n %s", len(statements), statements)
        
        self.parsed_statements = []
        for idx, statement in enumerate(statements):
            parsed = self._parse_statement(statement, idx)
            logger.debug("Statement %d: %s", idx, statement)
            logger.debug("Parsed Statement %d: %s", idx, parsed)
            if parsed:
                self.parsed_statements.append(parsed)
        
        return self.parsed_statements
    
    def _split_statements(self, content: str) -> List[str]:
        """
        Split SQL content into individual statements
        Handles multi-statement files
        
        Args:
            content: SQL file content
            
        Returns:
            List of individual SQL statements
        """
        # Remove comments
        logger.debug("Content before removing comments:\n%s", content)
        content = self._remove_comments(content)
        logger.debug("Content after removing comments:\n%s", content)
        
        # Split by semicolon (basic approach)
        # More sophisticated splitting may be needed for complex cases
        statements = []
        current_statement = []
        
        lines = content.split('\n')
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            
            current_statement.append(line)
            
            # Check if statement ends with semicolon
            if stripped.endswith(';'):
                stmt = '\n'.join(current_statement)
                if stmt.strip():
                    statements.append(stmt)
                current_statement = []
        
        # Add any remaining statement
        if current_statement:
            stmt = '\n'.join(current_statement)
            if stmt.strip():
                statements.append(stmt)
        
        return statements
    
    def _remove_comments(self, content: str) -> str:
        """
        Remove SQL comments from content
        
        Args:
            content: SQL content
            
        Returns:
            Content without comments
        """
        import re
        
        # Remove single-line comments (-- style)
        content = re.sub(r'--[^\n]*', '', content)
        
        # Remove multi-line comments (/* */ style)
        # flags=re.DOTALL - Returns only first match
        content = re.sub(r'/\*.*?\*/', '', content, flags=re.DOTALL)
        
        return content
    
    def _parse_statement(self, statement: str, index: int) -> Optional[Dict]:
        """
        Parse a single SQL statement
        
        Args:
            statement: SQL statement string
            index: Statement index in file
            
        Returns:
            Dictionary containing parsed information
        """
        try:
            # Parse the statement using sqlglot
            ast = parse_one(statement, dialect=self.dialect)
            
            # Identify statement type
            stmt_type = type(ast).__name__
            
            return {
                'index': index,
                'statement': statement.strip(),
                'ast': ast,
                'type': stmt_type,
                'parsed_successfully': True,
                'error': None
            }
        
        except Exception as e:
            # If parsing fails, still return the statement with error info
            return {
                'index': index,
                'statement': statement.strip(),
                'ast': None,
                'type': 'UNKNOWN',
                'parsed_successfully': False,
                'error': str(e)
            }
    
    def get_statement_type(self, ast) -> str:
        """
        Get the type of SQL statement
        
        Args:
            ast: Parsed AST
            
        Returns:
            Statement type as string
        """
        if isinstance(ast, exp.Create):
            if isinstance(ast.this, exp.Schema):
                return "CREATE_TABLE"
            elif ast.kind == "VIEW":
                return "CREATE_VIEW"
            elif ast.kind == "PROCEDURE":
                return "CREATE_PROCEDURE"
            elif ast.kind == "FUNCTION":
                return "CREATE_FUNCTION"
        elif isinstance(ast, exp.Select):
            return "SELECT"
        elif isinstance(ast, exp.Insert):
            return "INSERT"
        elif isinstance(ast, exp.Update):
            return "UPDATE"
        elif isinstance(ast, exp.Delete):
            return "DELETE"
        elif isinstance(ast, exp.Alter):
            return "ALTER"
        elif isinstance(ast, exp.Drop):
            return "DROP"
        
        return type(ast).__name__
    
    def extract_tables(self, ast) -> List[str]:
        """
        Extract all table references from an AST
        
        Args:
            ast: Parsed AST
            
        Returns:
            List of table names
        """
        tables = []
        
        # Find all Table nodes in the AST
        for table in ast.find_all(exp.Table):
            table_name = table.name
            if table_name:
                tables.append(table_name)
        
        return list(set(tables))  # Remove duplicates
    
    def extract_columns(self, ast) -> List[Dict]:
        """
        Extract all column references from an AST
        
        Args:
            ast: Parsed AST
            
        Returns:
            List of column dictionaries with name and table
        """
        columns = []
        
        # Find all Column nodes in the AST
        for column in ast.find_all(exp.Column):
            col_info = {
                'name': column.name,
                'table': column.table if hasattr(column, 'table') else None
            }
            columns.append(col_info)
        
        return columns
    
    def get_statement_summary(self, parsed_stmt: Dict) -> str:
        """
        Get a human-readable summary of a parsed statement
        
        Args:
            parsed_stmt: Parsed statement dictionary
            
        Returns:
            Summary string
        """
        if not parsed_stmt['parsed_successfully']:
            return f"Failed to parse: {parsed_stmt['error']}"
        
        ast = parsed_stmt['ast']
        stmt_type = self.get_statement_type(ast)
        tables = self.extract_tables(ast)
        
        summary = f"Type: {stmt_type}"
        if tables:
            summary += f", Tables: {', '.join(tables)}"
        
        return summary


# Example usage
if __name__ == "__main__":
    # Example SQL
    sample_sql = """
    CREATE TABLE customers (
        id INT PRIMARY KEY,
        name VARCHAR(100),
        email VARCHAR(100)
    );

    CREATE TABLE orders AS
    SELECT o.id, o.customer_id, o.amount from old_orders o;
    
    SELECT c.name, c.email 
    FROM customers c
    WHERE c.id > 100;
    """
    
    parser = SQLParser(SQLDialect.POSTGRES)
    statements = parser.parse_file(sample_sql)
    
    for stmt in statements:
        print(f"\nStatement {stmt['index']}:")
        print(f"Type: {parser.get_statement_type(stmt['ast'])}")
        print(f"Tables: {parser.extract_tables(stmt['ast'])}")
        print(f"Summary: {parser.get_statement_summary(stmt)}")