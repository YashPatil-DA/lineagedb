"""
Metadata Extractor for Stored Procedures and Functions
Extracts parameters, variables, logic flow, and data operations
"""

import sqlglot
from sqlglot import exp
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
import re


class ParameterMode(Enum):
    """Parameter modes for procedures/functions"""
    IN = "IN"
    OUT = "OUT"
    INOUT = "INOUT"


class ProcedureOperationType(Enum):
    """Types of operations in procedures"""
    SELECT = "SELECT"
    INSERT = "INSERT"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    CURSOR = "CURSOR"
    LOOP = "LOOP"
    CONDITIONAL = "CONDITIONAL"
    ASSIGNMENT = "ASSIGNMENT"
    CALL = "CALL"  # Calling another procedure


@dataclass
class ParameterMetadata:
    """Metadata for procedure/function parameters"""
    name: str
    data_type: str
    mode: ParameterMode = ParameterMode.IN
    default_value: Optional[str] = None
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        data = asdict(self)
        data['mode'] = self.mode.value
        return data


@dataclass
class VariableMetadata:
    """Metadata for local variables"""
    name: str
    data_type: str
    initial_value: Optional[str] = None
    scope: str = "LOCAL"
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return asdict(self)


@dataclass
class ProcedureOperation:
    """Represents an operation within a procedure"""
    operation_type: ProcedureOperationType
    sequence: int  # Order of execution
    target_table: Optional[str] = None
    source_tables: List[str] = None
    affected_columns: List[str] = None
    condition: Optional[str] = None
    description: Optional[str] = None
    sql_snippet: Optional[str] = None
    
    def __post_init__(self):
        if self.source_tables is None:
            self.source_tables = []
        if self.affected_columns is None:
            self.affected_columns = []
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        data = asdict(self)
        data['operation_type'] = self.operation_type.value
        return data


@dataclass
class ProcedureMetadata:
    """Metadata for stored procedures and functions"""
    name: str
    type: str  # PROCEDURE or FUNCTION
    schema: Optional[str] = None
    parameters: List[ParameterMetadata] = None
    variables: List[VariableMetadata] = None
    operations: List[ProcedureOperation] = None
    return_type: Optional[str] = None  # For functions
    language: str = "SQL"
    description: Optional[str] = None
    
    def __post_init__(self):
        if self.parameters is None:
            self.parameters = []
        if self.variables is None:
            self.variables = []
        if self.operations is None:
            self.operations = []
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            'name': self.name,
            'type': self.type,
            'schema': self.schema,
            'parameters': [p.to_dict() for p in self.parameters],
            'variables': [v.to_dict() for v in self.variables],
            'operations': [o.to_dict() for o in self.operations],
            'return_type': self.return_type,
            'language': self.language,
            'description': self.description
        }
    
    def get_input_parameters(self) -> List[ParameterMetadata]:
        """Get all input parameters"""
        return [p for p in self.parameters if p.mode in [ParameterMode.IN, ParameterMode.INOUT]]
    
    def get_output_parameters(self) -> List[ParameterMetadata]:
        """Get all output parameters"""
        return [p for p in self.parameters if p.mode in [ParameterMode.OUT, ParameterMode.INOUT]]
    
    def get_tables_accessed(self) -> List[str]:
        """Get all tables accessed in the procedure"""
        tables = set()
        for operation in self.operations:
            if operation.target_table:
                tables.add(operation.target_table)
            tables.update(operation.source_tables)
        return list(tables)


class ProcedureFunctionExtractor:
    """
    Extracts metadata from stored procedures and functions
    """
    
    def __init__(self):
        self.procedures: Dict[str, ProcedureMetadata] = {}
    
    def extract_from_ast(self, ast, statement: str) -> Optional[ProcedureMetadata]:
        """
        Extract metadata from procedure/function AST
        
        Args:
            ast: Parsed sqlglot AST
            statement: Original SQL statement
            
        Returns:
            ProcedureMetadata object or None
        """
        if isinstance(ast, exp.Create):
            if ast.kind == "PROCEDURE":
                return self._extract_procedure(ast, statement)
            elif ast.kind == "FUNCTION":
                return self._extract_function(ast, statement)
        
        return None
    
    def _extract_procedure(self, ast: exp.Create, statement: str) -> Optional[ProcedureMetadata]:
        """
        Extract metadata from CREATE PROCEDURE statement
        
        Args:
            ast: CREATE PROCEDURE AST
            statement: Original SQL
            
        Returns:
            ProcedureMetadata object
        """
        # Get procedure name
        proc_name = None
        schema_name = None
        
        if ast.this:
            if isinstance(ast.this, exp.Schema):
                if ast.this.this and isinstance(ast.this.this, exp.Table):
                    proc_name = ast.this.this.name
                    if ast.this.this.db:
                        schema_name = ast.this.this.db
        
        if not proc_name:
            # Try to extract from statement directly
            proc_name = self._extract_name_from_statement(statement, "PROCEDURE")
        
        if not proc_name:
            return None
        
        proc_meta = ProcedureMetadata(
            name=proc_name,
            type="PROCEDURE",
            schema=schema_name
        )
        
        # Extract parameters
        proc_meta.parameters = self._extract_parameters(ast, statement)
        
        # Extract variables
        proc_meta.variables = self._extract_variables(statement)
        
        # Extract operations
        proc_meta.operations = self._extract_operations(statement)
        
        # Extract description from comments
        proc_meta.description = self._extract_description(statement)
        
        self.procedures[proc_name] = proc_meta
        return proc_meta
    
    def _extract_function(self, ast: exp.Create, statement: str) -> Optional[ProcedureMetadata]:
        """
        Extract metadata from CREATE FUNCTION statement
        
        Args:
            ast: CREATE FUNCTION AST
            statement: Original SQL
            
        Returns:
            ProcedureMetadata object
        """
        # Get function name
        func_name = self._extract_name_from_statement(statement, "FUNCTION")
        
        if not func_name:
            return None
        
        func_meta = ProcedureMetadata(
            name=func_name,
            type="FUNCTION",
        )
        
        # Extract return type
        func_meta.return_type = self._extract_return_type(statement)
        
        # Extract parameters
        func_meta.parameters = self._extract_parameters(ast, statement)
        
        # Extract variables
        func_meta.variables = self._extract_variables(statement)
        
        # Extract operations
        func_meta.operations = self._extract_operations(statement)
        
        # Extract description
        func_meta.description = self._extract_description(statement)
        
        self.procedures[func_name] = func_meta
        return func_meta
    
    def _extract_name_from_statement(self, statement: str, object_type: str) -> Optional[str]:
        """
        Extract procedure/function name from statement using regex
        
        Args:
            statement: SQL statement
            object_type: PROCEDURE or FUNCTION
            
        Returns:
            Name string or None
        """
        pattern = rf'CREATE\s+(?:OR\s+REPLACE\s+)?{object_type}\s+(?:\w+\.)?(\w+)'
        match = re.search(pattern, statement, re.IGNORECASE)
        if match:
            return match.group(1)
        return None
    
    def _extract_parameters(self, ast: exp.Create, statement: str) -> List[ParameterMetadata]:
        """
        Extract parameters from procedure/function
        
        Args:
            ast: AST
            statement: SQL statement
            
        Returns:
            List of ParameterMetadata objects
        """
        parameters = []
        
        # Try to extract from AST first
        if ast.this and isinstance(ast.this, exp.Schema):
            if ast.this.expressions:
                for expr in ast.this.expressions:
                    if isinstance(expr, exp.ColumnDef):
                        param = self._extract_parameter_from_columndef(expr)
                        if param:
                            parameters.append(param)
        
        # Fallback to regex parsing if AST doesn't work
        if not parameters:
            parameters = self._extract_parameters_regex(statement)
        
        return parameters
    
    def _extract_parameter_from_columndef(self, col_def: exp.ColumnDef) -> Optional[ParameterMetadata]:
        """
        Extract parameter from ColumnDef expression
        
        Args:
            col_def: ColumnDef expression
            
        Returns:
            ParameterMetadata object
        """
        param_name = col_def.this.name if col_def.this else None
        data_type = col_def.kind.sql() if col_def.kind else "UNKNOWN"
        
        # Determine parameter mode (IN/OUT/INOUT)
        mode = ParameterMode.IN  # Default
        
        # Check for default value
        default_value = None
        if col_def.constraints:
            for constraint in col_def.constraints:
                if isinstance(constraint, exp.DefaultColumnConstraint):
                    default_value = constraint.this.sql() if constraint.this else None
        
        if param_name:
            return ParameterMetadata(
                name=param_name,
                data_type=data_type,
                mode=mode,
                default_value=default_value
            )
        
        return None
    
    def _extract_parameters_regex(self, statement: str) -> List[ParameterMetadata]:
        """
        Extract parameters using regex (fallback method)
        
        Args:
            statement: SQL statement
            
        Returns:
            List of ParameterMetadata objects
        """
        parameters = []
        
        # Pattern for parameter definitions: (param_name data_type, ...)
        # This is a simplified pattern and may need adjustment for specific dialects
        param_pattern = r'\(([^)]+)\)'
        match = re.search(param_pattern, statement)
        
        if match:
            params_str = match.group(1)
            param_list = params_str.split(',')
            
            for param_str in param_list:
                param_str = param_str.strip()
                if not param_str:
                    continue
                
                # Parse: [IN|OUT|INOUT] param_name data_type [DEFAULT value]
                parts = param_str.split()
                if len(parts) >= 2:
                    mode = ParameterMode.IN
                    name_idx = 0
                    
                    # Check for mode keyword
                    if parts[0].upper() in ['IN', 'OUT', 'INOUT']:
                        mode = ParameterMode[parts[0].upper()]
                        name_idx = 1
                    
                    param_name = parts[name_idx] if len(parts) > name_idx else None
                    data_type = parts[name_idx + 1] if len(parts) > name_idx + 1 else "UNKNOWN"
                    
                    # Check for DEFAULT
                    default_value = None
                    if 'DEFAULT' in [p.upper() for p in parts]:
                        default_idx = [p.upper() for p in parts].index('DEFAULT')
                        if len(parts) > default_idx + 1:
                            default_value = parts[default_idx + 1]
                    
                    if param_name:
                        parameters.append(ParameterMetadata(
                            name=param_name,
                            data_type=data_type,
                            mode=mode,
                            default_value=default_value
                        ))
        
        return parameters
    
    def _extract_variables(self, statement: str) -> List[VariableMetadata]:
        """
        Extract local variable declarations
        
        Args:
            statement: SQL statement
            
        Returns:
            List of VariableMetadata objects
        """
        variables = []
        
        # Pattern for DECLARE statements
        # DECLARE var_name data_type [DEFAULT value];
        declare_pattern = r'DECLARE\s+(\w+)\s+([\w\(\)]+)(?:\s+DEFAULT\s+([^;]+))?'
        
        matches = re.finditer(declare_pattern, statement, re.IGNORECASE)
        for match in matches:
            var_name = match.group(1)
            data_type = match.group(2)
            initial_value = match.group(3).strip() if match.group(3) else None
            
            variables.append(VariableMetadata(
                name=var_name,
                data_type=data_type,
                initial_value=initial_value
            ))
        
        return variables
    
    def _extract_operations(self, statement: str) -> List[ProcedureOperation]:
        """
        Extract operations from procedure body
        
        Args:
            statement: SQL statement
            
        Returns:
            List of ProcedureOperation objects
        """
        operations = []
        sequence = 0
        
        # Extract SELECT operations
        select_pattern = r'SELECT\s+.+?\s+FROM\s+([\w\.]+)'
        for match in re.finditer(select_pattern, statement, re.IGNORECASE | re.DOTALL):
            source_table = match.group(1)
            operations.append(ProcedureOperation(
                operation_type=ProcedureOperationType.SELECT,
                sequence=sequence,
                source_tables=[source_table],
                sql_snippet=match.group(0)
            ))
            sequence += 1
        
        # Extract INSERT operations
        insert_pattern = r'INSERT\s+INTO\s+([\w\.]+)'
        for match in re.finditer(insert_pattern, statement, re.IGNORECASE):
            target_table = match.group(1)
            operations.append(ProcedureOperation(
                operation_type=ProcedureOperationType.INSERT,
                sequence=sequence,
                target_table=target_table,
                sql_snippet=match.group(0)
            ))
            sequence += 1
        
        # Extract UPDATE operations
        update_pattern = r'UPDATE\s+([\w\.]+)\s+SET'
        for match in re.finditer(update_pattern, statement, re.IGNORECASE):
            target_table = match.group(1)
            operations.append(ProcedureOperation(
                operation_type=ProcedureOperationType.UPDATE,
                sequence=sequence,
                target_table=target_table,
                sql_snippet=match.group(0)
            ))
            sequence += 1
        
        # Extract DELETE operations
        delete_pattern = r'DELETE\s+FROM\s+([\w\.]+)'
        for match in re.finditer(delete_pattern, statement, re.IGNORECASE):
            target_table = match.group(1)
            operations.append(ProcedureOperation(
                operation_type=ProcedureOperationType.DELETE,
                sequence=sequence,
                target_table=target_table,
                sql_snippet=match.group(0)
            ))
            sequence += 1
        
        # Extract IF/CASE conditionals
        if_pattern = r'IF\s+(.+?)\s+THEN'
        for match in re.finditer(if_pattern, statement, re.IGNORECASE):
            condition = match.group(1)
            operations.append(ProcedureOperation(
                operation_type=ProcedureOperationType.CONDITIONAL,
                sequence=sequence,
                condition=condition,
                sql_snippet=match.group(0)
            ))
            sequence += 1
        
        return operations
    
    def _extract_return_type(self, statement: str) -> Optional[str]:
        """
        Extract return type from function
        
        Args:
            statement: SQL statement
            
        Returns:
            Return type string
        """
        returns_pattern = r'RETURNS\s+([\w\(\)]+)'
        match = re.search(returns_pattern, statement, re.IGNORECASE)
        if match:
            return match.group(1)
        return None
    
    def _extract_description(self, statement: str) -> Optional[str]:
        """
        Extract description from comments
        
        Args:
            statement: SQL statement
            
        Returns:
            Description string
        """
        # Look for comment at the beginning
        comment_pattern = r'^\s*/\*\s*(.+?)\s*\*/'
        match = re.search(comment_pattern, statement, re.DOTALL)
        if match:
            return match.group(1).strip()
        
        # Look for line comment
        line_comment_pattern = r'--\s*(.+?)$'
        match = re.search(line_comment_pattern, statement, re.MULTILINE)
        if match:
            return match.group(1).strip()
        
        return None
    
    def get_all_procedures(self) -> List[ProcedureMetadata]:
        """Get all extracted procedure metadata"""
        return list(self.procedures.values())
    
    def get_procedure(self, name: str) -> Optional[ProcedureMetadata]:
        """Get procedure metadata by name"""
        return self.procedures.get(name)


# Example usage
if __name__ == "__main__":
    sample_procedure = """
    CREATE OR REPLACE PROCEDURE update_customer_status(
        IN p_customer_id INT,
        IN p_new_status VARCHAR(50),
        OUT p_result VARCHAR(100)
    )
    LANGUAGE SQL
    AS $$
    DECLARE
        v_old_status VARCHAR(50);
        v_order_count INT;
    BEGIN
        -- Get current status
        SELECT status INTO v_old_status
        FROM customers
        WHERE customer_id = p_customer_id;
        
        -- Count orders
        SELECT COUNT(*) INTO v_order_count
        FROM orders
        WHERE customer_id = p_customer_id;
        
        -- Update status
        UPDATE customers
        SET status = p_new_status,
            updated_at = CURRENT_TIMESTAMP
        WHERE customer_id = p_customer_id;
        
        -- Set result
        IF v_order_count > 10 THEN
            p_result := 'VIP customer status updated';
        ELSE
            p_result := 'Regular customer status updated';
        END IF;
    END;
    $$;
    """
    
    from sql_parser import SQLParser, SQLDialect
    
    parser = SQLParser(SQLDialect.POSTGRES)
    statements = parser.parse_file(sample_procedure)
    
    extractor = ProcedureFunctionExtractor()
    
    for stmt in statements:
        if stmt['parsed_successfully']:
            proc_meta = extractor.extract_from_ast(stmt['ast'], stmt['statement'])
            if proc_meta:
                print(f"\n{proc_meta.type}: {proc_meta.name}")
                print(f"\nParameters:")
                for param in proc_meta.parameters:
                    print(f"  {param.mode.value} {param.name}: {param.data_type}")
                
                print(f"\nVariables:")
                for var in proc_meta.variables:
                    print(f"  {var.name}: {var.data_type}")
                
                print(f"\nOperations:")
                for op in proc_meta.operations:
                    print(f"  {op.sequence}. {op.operation_type.value}")
                    if op.target_table:
                        print(f"     Target: {op.target_table}")
                    if op.source_tables:
                        print(f"     Sources: {', '.join(op.source_tables)}")
                
                print(f"\nTables Accessed: {proc_meta.get_tables_accessed()}")