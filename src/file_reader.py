"""
SQL File Reader Component
Scans directories and identifies different types of SQL files
"""

import os
from pathlib import Path
from typing import List, Dict, Tuple
from enum import Enum
import re


class SQLFileType(Enum):
    """Enumeration of SQL file types"""
    DDL = "DDL"  # Data Definition Language (CREATE TABLE, ALTER TABLE, etc.)
    DML = "DML"  # Data Manipulation Language (INSERT, UPDATE, DELETE)
    PROCEDURE = "PROCEDURE"  # Stored Procedures
    FUNCTION = "FUNCTION"  # Functions
    PACKAGE = "PACKAGE"  # Oracle Packages
    VIEW = "VIEW"  # Views
    TRIGGER = "TRIGGER"  # Triggers
    UNKNOWN = "UNKNOWN"


class SQLFileReader:
    """
    Reads and categorizes SQL files from directories
    """
    
    def __init__(self, base_path: str):
        """
        Initialize the file reader
        
        Args:
            base_path: Root directory to scan for SQL files
        """
        self.base_path = Path(base_path)
        self.sql_files: List[Dict] = []
        
    def scan_directory(self, recursive: bool = True) -> List[Dict]:
        """
        Scan directory for SQL files
        
        Args:
            recursive: Whether to scan subdirectories recursively
            
        Returns:
            List of dictionaries containing file information
        """
        if recursive:
            sql_file_paths = list(self.base_path.rglob("*.sql"))
        else:
            sql_file_paths = list(self.base_path.glob("*.sql"))
        
        self.sql_files = []
        for file_path in sql_file_paths:
            file_info = self._process_file(file_path)
            self.sql_files.append(file_info)
        
        print(f"Found {len(self.sql_files)} SQL files")
        return self.sql_files
    
    def _process_file(self, file_path: Path) -> Dict:
        """
        Process a single SQL file and extract basic information
        
        Args:
            file_path: Path to the SQL file
            
        Returns:
            Dictionary containing file metadata
        """
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        file_type = self._identify_file_type(content, file_path)
        
        return {
            'path': str(file_path),
            'filename': file_path.name,
            'relative_path': str(file_path.relative_to(self.base_path)),
            'file_type': file_type,
            'content': content,
            'size_bytes': file_path.stat().st_size,
            'line_count': content.count('\n') + 1
        }
    
    def _identify_file_type(self, content: str, file_path: Path) -> SQLFileType:
        """
        Identify the type of SQL file based on content and naming
        
        Args:
            content: File content
            file_path: Path to the file
            
        Returns:
            SQLFileType enum value
        """
        # Convert to uppercase for case-insensitive matching
        content_upper = content.upper()
        filename_lower = file_path.name.lower()
        
        # Check filename patterns first
        if 'proc' in filename_lower or 'procedure' in filename_lower:
            return SQLFileType.PROCEDURE
        if 'func' in filename_lower or 'function' in filename_lower:
            return SQLFileType.FUNCTION
        if 'pkg' in filename_lower or 'package' in filename_lower:
            return SQLFileType.PACKAGE
        if 'view' in filename_lower or 'vw_' in filename_lower:
            return SQLFileType.VIEW
        if 'trigger' in filename_lower or 'trg_' in filename_lower:
            return SQLFileType.TRIGGER
        if 'ddl' in filename_lower or 'schema' in filename_lower:
            return SQLFileType.DDL
        
        # Check content patterns
        # DDL patterns
        if re.search(r'\bCREATE\s+TABLE\b', content_upper):
            return SQLFileType.DDL
        if re.search(r'\bALTER\s+TABLE\b', content_upper):
            return SQLFileType.DDL
        if re.search(r'\bDROP\s+TABLE\b', content_upper):
            return SQLFileType.DDL
        
        # Procedure patterns
        if re.search(r'\bCREATE\s+(OR\s+REPLACE\s+)?PROCEDURE\b', content_upper):
            return SQLFileType.PROCEDURE
        
        # Function patterns
        if re.search(r'\bCREATE\s+(OR\s+REPLACE\s+)?FUNCTION\b', content_upper):
            return SQLFileType.FUNCTION
        
        # Package patterns (Oracle)
        if re.search(r'\bCREATE\s+(OR\s+REPLACE\s+)?PACKAGE\b', content_upper):
            return SQLFileType.PACKAGE
        
        # View patterns
        if re.search(r'\bCREATE\s+(OR\s+REPLACE\s+)?VIEW\b', content_upper):
            return SQLFileType.VIEW
        
        # Trigger patterns
        if re.search(r'\bCREATE\s+(OR\s+REPLACE\s+)?TRIGGER\b', content_upper):
            return SQLFileType.TRIGGER
        
        # DML patterns
        if re.search(r'\b(INSERT|UPDATE|DELETE)\s+', content_upper):
            return SQLFileType.DML
        
        return SQLFileType.UNKNOWN
    
    def get_files_by_type(self, file_type: SQLFileType) -> List[Dict]:
        """
        Get all files of a specific type
        
        Args:
            file_type: Type of SQL file to filter
            
        Returns:
            List of file dictionaries matching the type
        """
        return [f for f in self.sql_files if f['file_type'] == file_type]
    
    def get_summary(self) -> Dict:
        """
        Get summary statistics of scanned files
        
        Returns:
            Dictionary with file type counts
        """
        summary = {file_type: 0 for file_type in SQLFileType}
        
        for file_info in self.sql_files:
            file_type = file_info['file_type']
            summary[file_type] += 1
        
        return summary
    
    def print_summary(self):
        """Print a formatted summary of scanned files"""
        summary = self.get_summary()
        print("\n" + "="*50)
        print("SQL Files Summary")
        print("="*50)
        for file_type, count in summary.items():
            if count > 0:
                print(f"{file_type.value:15} : {count:3} files")
        print("="*50 + "\n")


# Example usage
if __name__ == "__main__":
    # Example usage
    reader = SQLFileReader("/path/to/sql/files")
    files = reader.scan_directory(recursive=True)
    reader.print_summary()
    
    # Get all DDL files
    ddl_files = reader.get_files_by_type(SQLFileType.DDL)
    print(f"Found {len(ddl_files)} DDL files")