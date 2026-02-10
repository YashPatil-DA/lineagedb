# SQL RAG System - Component 1: SQL Parser & Metadata Extractor

## Overview

This is the first component of a comprehensive RAG (Retrieval-Augmented Generation) system designed to analyze SQL codebases, extract metadata, track data lineage, and enable intelligent querying about your database schema and data flows.

**Component 1** focuses on parsing SQL files and extracting detailed metadata including:
- Table definitions (DDL)
- Query patterns and data flows (DML)
- Stored procedures and functions
- Column-level lineage and transformations
- Table relationships and dependencies

## Architecture

```
sql_rag_system/
├── file_reader.py                    # Scans and categorizes SQL files
├── sql_parser.py                     # Parses SQL using sqlglot
├── ddl_metadata_extractor.py         # Extracts table definitions
├── dml_metadata_extractor.py         # Extracts query metadata
├── procedure_function_extractor.py   # Extracts procedure/function metadata
├── metadata_orchestrator.py          # Main orchestrator
├── example_usage.py                  # Complete working example
└── requirements.txt                  # Dependencies
```

## Components Breakdown

### 1. File Reader (`file_reader.py`)

**Purpose**: Scan directories and identify different types of SQL files

**Features**:
- Recursive directory scanning
- Automatic file type detection (DDL, DML, Procedure, Function, View, Trigger)
- Pattern-based and content-based classification
- File metadata collection

**Key Classes**:
- `SQLFileType`: Enum of SQL file types
- `SQLFileReader`: Main file scanning class

**Usage**:
```python
from file_reader import SQLFileReader, SQLFileType

reader = SQLFileReader("/path/to/sql/files")
files = reader.scan_directory(recursive=True)
reader.print_summary()

# Get specific file types
ddl_files = reader.get_files_by_type(SQLFileType.DDL)
```

### 2. SQL Parser (`sql_parser.py`)

**Purpose**: Parse SQL statements into Abstract Syntax Trees (ASTs) for analysis

**Features**:
- Multi-dialect support (PostgreSQL, MySQL, Oracle, SQL Server)
- Statement splitting and parsing
- Comment removal
- Error handling for unparseable SQL

**Key Classes**:
- `SQLDialect`: Enum of supported SQL dialects
- `SQLParser`: Main parsing class

**Usage**:
```python
from sql_parser import SQLParser, SQLDialect

parser = SQLParser(SQLDialect.POSTGRES)
statements = parser.parse_file(sql_content)

for stmt in statements:
    if stmt['parsed_successfully']:
        tables = parser.extract_tables(stmt['ast'])
        columns = parser.extract_columns(stmt['ast'])
```

### 3. DDL Metadata Extractor (`ddl_metadata_extractor.py`)

**Purpose**: Extract comprehensive metadata from CREATE TABLE and ALTER TABLE statements

**Features**:
- Column definitions (name, type, constraints)
- Primary keys, foreign keys, unique constraints
- Table relationships
- Default values and auto-increment
- Schema information

**Key Classes**:
- `ColumnMetadata`: Column definition data
- `ConstraintMetadata`: Constraint information
- `TableMetadata`: Complete table metadata
- `DDLMetadataExtractor`: Main extraction class

**Usage**:
```python
from ddl_metadata_extractor import DDLMetadataExtractor

extractor = DDLMetadataExtractor()
table_meta = extractor.extract_from_ast(ast, statement)

print(f"Table: {table_meta.name}")
print(f"Columns: {len(table_meta.columns)}")
print(f"Primary Keys: {table_meta.get_primary_key_columns()}")
print(f"Foreign Keys: {table_meta.get_foreign_keys()}")
```

### 4. DML Metadata Extractor (`dml_metadata_extractor.py`)

**Purpose**: Extract data flow and transformation metadata from SELECT, INSERT, UPDATE queries

**Features**:
- Column-level lineage tracking
- Transformation type detection (aggregation, calculation, concatenation, CASE WHEN)
- JOIN relationship extraction
- CTE (Common Table Expression) support
- WHERE, GROUP BY, HAVING, ORDER BY clause extraction

**Key Classes**:
- `TransformationType`: Types of column transformations
- `ColumnTransformation`: Column lineage with transformations
- `JoinRelationship`: JOIN metadata
- `QueryMetadata`: Complete query metadata
- `DMLMetadataExtractor`: Main extraction class

**Usage**:
```python
from dml_metadata_extractor import DMLMetadataExtractor

extractor = DMLMetadataExtractor()
query_meta = extractor.extract_from_ast(ast, statement)

print(f"Source Tables: {query_meta.source_tables}")
for trans in query_meta.column_transformations:
    print(f"{trans.target_column}: {trans.transformation_type}")
    print(f"  Sources: {trans.source_columns}")
```

### 5. Procedure/Function Extractor (`procedure_function_extractor.py`)

**Purpose**: Extract metadata from stored procedures and functions

**Features**:
- Parameter extraction (IN, OUT, INOUT)
- Variable declarations
- Operation sequencing
- Table access patterns
- Return type detection (for functions)

**Key Classes**:
- `ParameterMetadata`: Parameter information
- `VariableMetadata`: Local variable information
- `ProcedureOperation`: Operation metadata
- `ProcedureMetadata`: Complete procedure/function metadata
- `ProcedureFunctionExtractor`: Main extraction class

**Usage**:
```python
from procedure_function_extractor import ProcedureFunctionExtractor

extractor = ProcedureFunctionExtractor()
proc_meta = extractor.extract_from_ast(ast, statement)

print(f"Procedure: {proc_meta.name}")
print(f"Parameters: {len(proc_meta.parameters)}")
print(f"Tables Accessed: {proc_meta.get_tables_accessed()}")
```

### 6. Metadata Orchestrator (`metadata_orchestrator.py`)

**Purpose**: Coordinate all extractors and provide unified interface

**Features**:
- End-to-end processing pipeline
- Relationship extraction across all objects
- Table and column lineage queries
- JSON export of all metadata
- Processing statistics

**Key Classes**:
- `SQLMetadataOrchestrator`: Main orchestration class

**Usage**:
```python
from metadata_orchestrator import SQLMetadataOrchestrator, SQLDialect

# Initialize
orchestrator = SQLMetadataOrchestrator(
    base_path="/path/to/sql/files",
    dialect=SQLDialect.POSTGRES
)

# Process all files
metadata = orchestrator.process_all(recursive=True)

# Save metadata
orchestrator.save_metadata("output/metadata.json")

# Get lineage
table_lineage = orchestrator.get_table_lineage("customers")
column_lineage = orchestrator.get_column_lineage("customers", "email")
```

## Installation

### Prerequisites
- Python 3.8 or higher
- pip package manager

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Main Dependencies
- `sqlglot>=20.0.0`: SQL parsing and AST generation

## Quick Start

### 1. Run the Example

```bash
python example_usage.py
```

This will:
1. Create sample SQL files in `sample_sql_files/`
2. Process all files and extract metadata
3. Save results to `output/metadata.json`
4. Display lineage tracking examples

### 2. Use with Your Own SQL Files

```python
from metadata_orchestrator import SQLMetadataOrchestrator, SQLDialect

# Initialize with your SQL directory
orchestrator = SQLMetadataOrchestrator(
    base_path="/path/to/your/sql/files",
    dialect=SQLDialect.POSTGRES  # or MYSQL, ORACLE, SQLSERVER
)

# Process all files
metadata = orchestrator.process_all(recursive=True)

# Save results
orchestrator.save_metadata("output/metadata.json")

# Query lineage
table_lineage = orchestrator.get_table_lineage("your_table")
column_lineage = orchestrator.get_column_lineage("your_table", "your_column")
```

## Use Cases

### 1. Data Lineage Tracking

Track where a column comes from and how it flows through your database:

```python
# Find all transformations of a column
lineage = orchestrator.get_column_lineage("orders", "total_amount")

# Shows:
# - Source tables and columns
# - Transformation types (SUM, AVG, CASE WHEN, etc.)
# - Queries that use this column
# - Expression details
```

### 2. Impact Analysis

Understand what will be affected if you change a table:

```python
# Get all dependencies of a table
lineage = orchestrator.get_table_lineage("customers")

# Shows:
# - Tables that depend on this table (via foreign keys)
# - Queries that read from this table
# - Procedures that access this table
# - Downstream tables
```

### 3. Schema Documentation

Auto-generate comprehensive schema documentation:

```python
# Extract all metadata
metadata = orchestrator.process_all()

# Contains:
# - All table definitions with columns and constraints
# - All relationships between tables
# - All queries and their data flows
# - All procedures and their operations
```

### 4. Query Optimization

Identify complex transformations and joins:

```python
# Find queries with multiple joins
for query in metadata['queries']:
    if len(query['metadata']['join_relationships']) > 3:
        print(f"Complex query in: {query['source_file']}")
        print(f"Joins: {query['metadata']['join_relationships']}")
```

## Output Format

### Metadata JSON Structure

```json
{
  "tables": [
    {
      "metadata": {
        "name": "customers",
        "schema": null,
        "columns": [
          {
            "name": "customer_id",
            "data_type": "INT",
            "nullable": false,
            "primary_key": true,
            "position": 0
          }
        ],
        "constraints": [...]
      },
      "source_file": "ddl/customers.sql",
      "statement_index": 0
    }
  ],
  "queries": [
    {
      "metadata": {
        "query_type": "SELECT",
        "source_tables": ["customers", "orders"],
        "column_transformations": [
          {
            "target_column": "customer_name",
            "transformation_type": "CONCATENATION",
            "source_columns": [
              {"table": "customers", "column": "first_name"},
              {"table": "customers", "column": "last_name"}
            ],
            "expression": "CONCAT(first_name, ' ', last_name)"
          }
        ],
        "join_relationships": [...]
      },
      "source_file": "queries/customer_orders.sql"
    }
  ],
  "procedures": [...],
  "relationships": [
    {
      "type": "FOREIGN_KEY",
      "source_table": "orders",
      "source_columns": ["customer_id"],
      "target_table": "customers",
      "target_columns": ["customer_id"]
    }
  ],
  "processing_stats": {
    "timestamp": "2026-01-28T10:00:00",
    "tables_extracted": 10,
    "queries_extracted": 25,
    "procedures_extracted": 5,
    "relationships_extracted": 50
  }
}
```

## Supported SQL Dialects

- **PostgreSQL**: Full support
- **MySQL**: Full support
- **Oracle**: Full support (including PL/SQL)
- **SQL Server**: Full support (T-SQL)
- **Generic**: Fallback for other dialects

## Limitations & Known Issues

1. **Complex Dynamic SQL**: Dynamic SQL within stored procedures may not be fully parsed
2. **Vendor-Specific Features**: Some vendor-specific syntax may require custom handling
3. **Recursive CTEs**: Deep recursion in CTEs may need special handling
4. **Encrypted Procedures**: Cannot parse encrypted stored procedures

## Next Steps

After completing Component 1, you can proceed to:

### Component 2: Lineage Graph Builder
- Build directed graph of data flow
- Visualize relationships
- Query graph for complex lineage

### Component 3: Vector Database Integration
- Generate embeddings for semantic search
- Store in Pinecone, Chroma, or Qdrant
- Enable natural language queries

### Component 4: RAG Query Engine
- Integrate with LLMs (OpenAI, Anthropic)
- Build retrieval system
- Answer natural language questions about your schema

## Contributing

To extend this system:

1. **Add New SQL Dialect**: Extend `SQLDialect` enum and add dialect-specific parsing logic
2. **Add New Extractors**: Create new extractor classes following existing patterns
3. **Enhance Lineage**: Add more transformation types in `TransformationType`
4. **Improve Parsing**: Handle edge cases in SQL parsing

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=html
```

## License

MIT License

## Support

For issues or questions, please refer to the project documentation or create an issue in the repository.

---

**Status**: Component 1 Complete ✅  
**Next**: Component 2 - Lineage Graph Builder 🚧
