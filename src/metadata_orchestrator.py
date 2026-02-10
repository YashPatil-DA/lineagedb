"""
Main Orchestrator for SQL Metadata Extraction
Integrates all extractors and processes SQL files end-to-end
"""

import json
from pathlib import Path
from typing import List, Dict, Optional, Any
from datetime import datetime

from file_reader import SQLFileReader, SQLFileType
from sql_parser import SQLParser, SQLDialect
from ddl_metadata_extractor import DDLMetadataExtractor, TableMetadata
from dml_metadata_extractor import DMLMetadataExtractor, QueryMetadata
from procedure_function_extractor import ProcedureFunctionExtractor, ProcedureMetadata


class SQLMetadataOrchestrator:
    """
    Main orchestrator that coordinates all metadata extraction
    """
    
    def __init__(self, base_path: str, dialect: SQLDialect = SQLDialect.GENERIC):
        """
        Initialize the orchestrator
        
        Args:
            base_path: Root directory containing SQL files
            dialect: SQL dialect to use for parsing
        """
        self.base_path = base_path
        self.dialect = dialect
        
        # Initialize components
        self.file_reader = SQLFileReader(base_path)
        self.parser = SQLParser(dialect)
        self.ddl_extractor = DDLMetadataExtractor()
        self.dml_extractor = DMLMetadataExtractor()
        self.proc_extractor = ProcedureFunctionExtractor()
        
        # Storage for all extracted metadata
        self.all_metadata = {
            'tables': [],
            'queries': [],
            'procedures': [],
            'relationships': [],
            'processing_stats': {}
        }
    
    def process_all(self, recursive: bool = True) -> Dict:
        """
        Process all SQL files in the directory
        
        Args:
            recursive: Whether to scan subdirectories
            
        Returns:
            Dictionary containing all extracted metadata
        """
        print("="*70)
        print("SQL RAG System - Metadata Extraction Pipeline")
        print("="*70)
        
        # Step 1: Scan and read files
        print("\n[Step 1/5] Scanning SQL files...")
        files = self.file_reader.scan_directory(recursive=recursive)
        self.file_reader.print_summary()
        
        # Step 2: Process each file type
        print("[Step 2/5] Processing DDL files...")
        self._process_ddl_files()
        
        print("[Step 3/5] Processing DML files...")
        self._process_dml_files()
        
        print("[Step 4/5] Processing Procedures/Functions...")
        self._process_procedure_files()
        
        # Step 5: Extract relationships
        print("[Step 5/5] Extracting relationships...")
        self._extract_relationships()
        
        # Compile statistics
        self._compile_statistics()
        
        print("\n" + "="*70)
        print("Processing Complete!")
        print("="*70)
        self._print_summary()
        
        return self.all_metadata
    
    def _process_ddl_files(self):
        """Process all DDL files"""
        ddl_files = self.file_reader.get_files_by_type(SQLFileType.DDL)
        
        for file_info in ddl_files:
            try:
                # Parse the file
                statements = self.parser.parse_file(file_info['content'])
                
                # Extract metadata from each statement
                for stmt in statements:
                    if stmt['parsed_successfully']:
                        table_meta = self.ddl_extractor.extract_from_ast(
                            stmt['ast'], 
                            stmt['statement']
                        )
                        
                        if table_meta:
                            self.all_metadata['tables'].append({
                                'metadata': table_meta.to_dict(),
                                'source_file': file_info['relative_path'],
                                'statement_index': stmt['index']
                            })
            
            except Exception as e:
                print(f"  Error processing {file_info['filename']}: {str(e)}")
        
        print(f"  Extracted {len(self.all_metadata['tables'])} table definitions")
    
    def _process_dml_files(self):
        """Process DML files and views"""
        dml_files = self.file_reader.get_files_by_type(SQLFileType.DML)
        view_files = self.file_reader.get_files_by_type(SQLFileType.VIEW)
        
        all_files = dml_files + view_files
        
        for file_info in all_files:
            try:
                # Parse the file
                statements = self.parser.parse_file(file_info['content'])
                
                # Extract metadata from each statement
                for stmt in statements:
                    if stmt['parsed_successfully']:
                        query_meta = self.dml_extractor.extract_from_ast(
                            stmt['ast'],
                            stmt['statement']
                        )
                        
                        if query_meta:
                            self.all_metadata['queries'].append({
                                'metadata': query_meta.to_dict(),
                                'source_file': file_info['relative_path'],
                                'statement_index': stmt['index']
                            })
            
            except Exception as e:
                print(f"  Error processing {file_info['filename']}: {str(e)}")
        
        print(f"  Extracted {len(self.all_metadata['queries'])} queries")
    
    def _process_procedure_files(self):
        """Process stored procedures and functions"""
        proc_files = self.file_reader.get_files_by_type(SQLFileType.PROCEDURE)
        func_files = self.file_reader.get_files_by_type(SQLFileType.FUNCTION)
        
        all_files = proc_files + func_files
        
        for file_info in all_files:
            try:
                # Parse the file
                statements = self.parser.parse_file(file_info['content'])
                
                # Extract metadata from each statement
                for stmt in statements:
                    if stmt['parsed_successfully']:
                        proc_meta = self.proc_extractor.extract_from_ast(
                            stmt['ast'],
                            stmt['statement']
                        )
                        
                        if proc_meta:
                            self.all_metadata['procedures'].append({
                                'metadata': proc_meta.to_dict(),
                                'source_file': file_info['relative_path'],
                                'statement_index': stmt['index']
                            })
            
            except Exception as e:
                print(f"  Error processing {file_info['filename']}: {str(e)}")
        
        print(f"  Extracted {len(self.all_metadata['procedures'])} procedures/functions")
    
    def _extract_relationships(self):
        """Extract all relationships between database objects"""
        
        # Extract foreign key relationships from tables
        fk_relationships = self.ddl_extractor.get_relationships()
        for rel in fk_relationships:
            self.all_metadata['relationships'].append({
                'type': 'FOREIGN_KEY',
                **rel
            })
        
        # Extract table dependencies from queries
        for query_info in self.all_metadata['queries']:
            query_meta = query_info['metadata']
            
            # Add query-to-table relationships
            for source_table in query_meta['source_tables']:
                self.all_metadata['relationships'].append({
                    'type': 'QUERY_READS',
                    'source': query_info['source_file'],
                    'target_table': source_table
                })
            
            if query_meta['target_table']:
                self.all_metadata['relationships'].append({
                    'type': 'QUERY_WRITES',
                    'source': query_info['source_file'],
                    'target_table': query_meta['target_table']
                })
        
        # Extract table dependencies from procedures
        for proc_info in self.all_metadata['procedures']:
            proc_meta = proc_info['metadata']
            tables_accessed = set()
            
            for operation in proc_meta['operations']:
                if operation['target_table']:
                    tables_accessed.add(operation['target_table'])
                tables_accessed.update(operation['source_tables'])
            
            for table in tables_accessed:
                self.all_metadata['relationships'].append({
                    'type': 'PROCEDURE_ACCESSES',
                    'source': proc_meta['name'],
                    'target_table': table
                })
        
        print(f"  Extracted {len(self.all_metadata['relationships'])} relationships")
    
    def _compile_statistics(self):
        """Compile processing statistics"""
        self.all_metadata['processing_stats'] = {
            'timestamp': datetime.now().isoformat(),
            'base_path': self.base_path,
            'dialect': self.dialect.value,
            'total_files_scanned': len(self.file_reader.sql_files),
            'tables_extracted': len(self.all_metadata['tables']),
            'queries_extracted': len(self.all_metadata['queries']),
            'procedures_extracted': len(self.all_metadata['procedures']),
            'relationships_extracted': len(self.all_metadata['relationships']),
            'file_type_distribution': self.file_reader.get_summary()
        }
    
    def _print_summary(self):
        """Print extraction summary"""
        stats = self.all_metadata['processing_stats']
        
        print(f"\nExtraction Summary:")
        print(f"  Total Files Scanned: {stats['total_files_scanned']}")
        print(f"  Tables Extracted: {stats['tables_extracted']}")
        print(f"  Queries Extracted: {stats['queries_extracted']}")
        print(f"  Procedures Extracted: {stats['procedures_extracted']}")
        print(f"  Relationships Extracted: {stats['relationships_extracted']}")
    
    def save_metadata(self, output_path: str):
        """
        Save extracted metadata to JSON file
        
        Args:
            output_path: Path to output JSON file
        """
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Convert enum values to strings for JSON serialization
        def convert_enums(obj):
            if isinstance(obj, dict):
                return {k: convert_enums(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_enums(item) for item in obj]
            elif hasattr(obj, 'value'):
                return obj.value
            else:
                return obj
        
        serializable_metadata = convert_enums(self.all_metadata)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(serializable_metadata, f, indent=2, ensure_ascii=False)
        
        print(f"\nMetadata saved to: {output_file}")
    
    def get_table_lineage(self, table_name: str) -> Dict:
        """
        Get lineage information for a specific table
        
        Args:
            table_name: Name of the table
            
        Returns:
            Dictionary containing upstream and downstream dependencies
        """
        lineage = {
            'table': table_name,
            'upstream_tables': [],  # Tables that this table depends on
            'downstream_tables': [],  # Tables that depend on this table
            'queries_reading': [],
            'queries_writing': [],
            'procedures_accessing': []
        }
        
        # Find relationships
        for rel in self.all_metadata['relationships']:
            if rel['type'] == 'FOREIGN_KEY':
                if rel['source_table'] == table_name:
                    lineage['upstream_tables'].append(rel['target_table'])
                if rel['target_table'] == table_name:
                    lineage['downstream_tables'].append(rel['source_table'])
            
            elif rel['type'] == 'QUERY_READS' and rel['target_table'] == table_name:
                lineage['queries_reading'].append(rel['source'])
            
            elif rel['type'] == 'QUERY_WRITES' and rel['target_table'] == table_name:
                lineage['queries_writing'].append(rel['source'])
            
            elif rel['type'] == 'PROCEDURE_ACCESSES' and rel['target_table'] == table_name:
                lineage['procedures_accessing'].append(rel['source'])
        
        # Remove duplicates
        lineage['upstream_tables'] = list(set(lineage['upstream_tables']))
        lineage['downstream_tables'] = list(set(lineage['downstream_tables']))
        lineage['queries_reading'] = list(set(lineage['queries_reading']))
        lineage['queries_writing'] = list(set(lineage['queries_writing']))
        lineage['procedures_accessing'] = list(set(lineage['procedures_accessing']))
        
        return lineage
    
    def get_column_lineage(self, table_name: str, column_name: str) -> Dict:
        """
        Get lineage information for a specific column
        
        Args:
            table_name: Name of the table
            column_name: Name of the column
            
        Returns:
            Dictionary containing column lineage information
        """
        lineage = {
            'table': table_name,
            'column': column_name,
            'source_columns': [],
            'transformations': [],
            'used_in_queries': []
        }
        
        # Search through queries for column transformations
        for query_info in self.all_metadata['queries']:
            query_meta = query_info['metadata']
            
            for transformation in query_meta['column_transformations']:
                # Check if this transformation targets our column
                target_matches = (
                    transformation['target_column'].lower() == column_name.lower() or
                    (transformation['target_alias'] and 
                     transformation['target_alias'].lower() == column_name.lower())
                )
                
                if target_matches:
                    lineage['transformations'].append({
                        'query_file': query_info['source_file'],
                        'transformation_type': transformation['transformation_type'],
                        'source_columns': transformation['source_columns'],
                        'expression': transformation['expression']
                    })
                
                # Check if our column is used as a source
                for source_col in transformation['source_columns']:
                    if (source_col.get('table') == table_name and 
                        source_col.get('column', '').lower() == column_name.lower()):
                        lineage['used_in_queries'].append({
                            'query_file': query_info['source_file'],
                            'target_column': transformation['target_column']
                        })
        
        return lineage


# Example usage
if __name__ == "__main__":
    # Initialize orchestrator
    orchestrator = SQLMetadataOrchestrator(
        base_path="/path/to/sql/files",
        dialect=SQLDialect.POSTGRES
    )
    
    # Process all files
    metadata = orchestrator.process_all(recursive=True)
    
    # Save metadata to file
    orchestrator.save_metadata("output/metadata.json")
    
    # Get lineage for a specific table
    customer_lineage = orchestrator.get_table_lineage("customers")
    print("\n" + "="*70)
    print("Customer Table Lineage:")
    print(json.dumps(customer_lineage, indent=2))
    
    # Get lineage for a specific column
    name_lineage = orchestrator.get_column_lineage("customers", "name")
    print("\n" + "="*70)
    print("Customer.name Column Lineage:")
    print(json.dumps(name_lineage, indent=2))