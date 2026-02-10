"""
Comprehensive Example demonstrating the SQL RAG System
Creates sample SQL files and processes them
"""

import os
from pathlib import Path
import json
from metadata_orchestrator import SQLMetadataOrchestrator, SQLDialect


# Sample SQL Files
SAMPLE_DDL_CUSTOMERS = """
-- Customer table definition
CREATE TABLE customers (
    customer_id INT PRIMARY KEY AUTO_INCREMENT,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    phone VARCHAR(20),
    address VARCHAR(200),
    city VARCHAR(50),
    state VARCHAR(2),
    zip_code VARCHAR(10),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

CREATE INDEX idx_customer_email ON customers(email);
CREATE INDEX idx_customer_name ON customers(last_name, first_name);
"""

SAMPLE_DDL_ORDERS = """
-- Orders table definition
CREATE TABLE orders (
    order_id INT PRIMARY KEY AUTO_INCREMENT,
    customer_id INT NOT NULL,
    order_date DATE NOT NULL,
    ship_date DATE,
    total_amount DECIMAL(10,2) NOT NULL,
    status VARCHAR(20) DEFAULT 'PENDING',
    payment_method VARCHAR(20),
    shipping_address VARCHAR(200),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE INDEX idx_order_customer ON orders(customer_id);
CREATE INDEX idx_order_date ON orders(order_date);
"""

SAMPLE_DDL_ORDER_ITEMS = """
-- Order items table
CREATE TABLE order_items (
    order_item_id INT PRIMARY KEY AUTO_INCREMENT,
    order_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(10,2) NOT NULL,
    discount_amount DECIMAL(10,2) DEFAULT 0.00,
    line_total DECIMAL(10,2) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);
"""

SAMPLE_VIEW_CUSTOMER_SUMMARY = """
-- Customer summary view showing aggregated order information
CREATE OR REPLACE VIEW vw_customer_summary AS
SELECT 
    c.customer_id,
    c.first_name,
    c.last_name,
    c.email,
    COUNT(o.order_id) AS total_orders,
    SUM(o.total_amount) AS total_spent,
    AVG(o.total_amount) AS avg_order_value,
    MAX(o.order_date) AS last_order_date,
    CASE 
        WHEN SUM(o.total_amount) > 10000 THEN 'Platinum'
        WHEN SUM(o.total_amount) > 5000 THEN 'Gold'
        WHEN SUM(o.total_amount) > 1000 THEN 'Silver'
        ELSE 'Bronze'
    END AS customer_tier
FROM customers c
LEFT JOIN orders o ON c.customer_id = o.customer_id
GROUP BY c.customer_id, c.first_name, c.last_name, c.email;
"""

SAMPLE_QUERY_ORDER_ANALYSIS = """
-- Order analysis query showing customer purchasing patterns
SELECT 
    c.customer_id,
    CONCAT(c.first_name, ' ', c.last_name) AS customer_name,
    c.email,
    c.city,
    c.state,
    COUNT(DISTINCT o.order_id) AS order_count,
    SUM(oi.quantity) AS total_items_purchased,
    SUM(oi.line_total) AS total_revenue,
    AVG(oi.unit_price) AS avg_item_price,
    MAX(o.order_date) AS most_recent_order
FROM customers c
INNER JOIN orders o ON c.customer_id = o.customer_id
INNER JOIN order_items oi ON o.order_id = oi.order_id
WHERE o.status = 'COMPLETED'
    AND o.order_date >= DATE_SUB(CURRENT_DATE, INTERVAL 1 YEAR)
GROUP BY c.customer_id, c.first_name, c.last_name, c.email, c.city, c.state
HAVING COUNT(DISTINCT o.order_id) >= 3
ORDER BY total_revenue DESC;
"""

SAMPLE_PROCEDURE_UPDATE_CUSTOMER_TIER = """
-- Procedure to update customer tier based on total spending
CREATE OR REPLACE PROCEDURE sp_update_customer_tier(
    IN p_customer_id INT,
    OUT p_new_tier VARCHAR(20),
    OUT p_message VARCHAR(200)
)
LANGUAGE SQL
BEGIN
    DECLARE v_total_spent DECIMAL(10,2);
    DECLARE v_old_tier VARCHAR(20);
    DECLARE v_order_count INT;
    
    -- Get current customer spending
    SELECT 
        COALESCE(SUM(total_amount), 0),
        COUNT(*)
    INTO v_total_spent, v_order_count
    FROM orders
    WHERE customer_id = p_customer_id
        AND status = 'COMPLETED';
    
    -- Determine new tier
    IF v_total_spent > 10000 THEN
        SET p_new_tier = 'Platinum';
    ELSEIF v_total_spent > 5000 THEN
        SET p_new_tier = 'Gold';
    ELSEIF v_total_spent > 1000 THEN
        SET p_new_tier = 'Silver';
    ELSE
        SET p_new_tier = 'Bronze';
    END IF;
    
    -- Update customer record (assuming there's a tier column)
    UPDATE customers
    SET tier = p_new_tier,
        updated_at = CURRENT_TIMESTAMP
    WHERE customer_id = p_customer_id;
    
    -- Set result message
    SET p_message = CONCAT(
        'Customer tier updated to ', 
        p_new_tier, 
        ' based on $',
        v_total_spent,
        ' in ',
        v_order_count,
        ' completed orders'
    );
END;
"""

SAMPLE_FUNCTION_CALCULATE_DISCOUNT = """
-- Function to calculate customer discount based on tier
CREATE OR REPLACE FUNCTION fn_calculate_discount(
    p_customer_id INT,
    p_order_amount DECIMAL(10,2)
)
RETURNS DECIMAL(10,2)
LANGUAGE SQL
DETERMINISTIC
BEGIN
    DECLARE v_tier VARCHAR(20);
    DECLARE v_discount_rate DECIMAL(5,2);
    DECLARE v_discount_amount DECIMAL(10,2);
    
    -- Get customer tier
    SELECT tier INTO v_tier
    FROM customers
    WHERE customer_id = p_customer_id;
    
    -- Determine discount rate
    CASE v_tier
        WHEN 'Platinum' THEN SET v_discount_rate = 0.15;
        WHEN 'Gold' THEN SET v_discount_rate = 0.10;
        WHEN 'Silver' THEN SET v_discount_rate = 0.05;
        ELSE SET v_discount_rate = 0.00;
    END CASE;
    
    -- Calculate discount
    SET v_discount_amount = p_order_amount * v_discount_rate;
    
    -- Cap discount at $500
    IF v_discount_amount > 500 THEN
        SET v_discount_amount = 500;
    END IF;
    
    RETURN v_discount_amount;
END;
"""


def create_sample_sql_files(base_dir: str = "sample_sql_files"):
    """
    Create sample SQL files for testing
    
    Args:
        base_dir: Base directory to create files in
    """
    base_path = Path(base_dir)
    
    # Create directory structure
    (base_path / "ddl").mkdir(parents=True, exist_ok=True)
    (base_path / "views").mkdir(parents=True, exist_ok=True)
    (base_path / "queries").mkdir(parents=True, exist_ok=True)
    (base_path / "procedures").mkdir(parents=True, exist_ok=True)
    (base_path / "functions").mkdir(parents=True, exist_ok=True)
    
    # Write DDL files
    with open(base_path / "ddl" / "01_customers.sql", "w") as f:
        f.write(SAMPLE_DDL_CUSTOMERS)
    
    with open(base_path / "ddl" / "02_orders.sql", "w") as f:
        f.write(SAMPLE_DDL_ORDERS)
    
    with open(base_path / "ddl" / "03_order_items.sql", "w") as f:
        f.write(SAMPLE_DDL_ORDER_ITEMS)
    
    # Write view file
    with open(base_path / "views" / "vw_customer_summary.sql", "w") as f:
        f.write(SAMPLE_VIEW_CUSTOMER_SUMMARY)
    
    # Write query file
    with open(base_path / "queries" / "order_analysis.sql", "w") as f:
        f.write(SAMPLE_QUERY_ORDER_ANALYSIS)
    
    # Write procedure file
    with open(base_path / "procedures" / "sp_update_customer_tier.sql", "w") as f:
        f.write(SAMPLE_PROCEDURE_UPDATE_CUSTOMER_TIER)
    
    # Write function file
    with open(base_path / "functions" / "fn_calculate_discount.sql", "w") as f:
        f.write(SAMPLE_FUNCTION_CALCULATE_DISCOUNT)
    
    print(f"Sample SQL files created in: {base_path.absolute()}")
    return str(base_path.absolute())


def demonstrate_lineage_tracking():
    """
    Demonstrate the lineage tracking capabilities
    """
    print("\n" + "="*80)
    print("DEMONSTRATION: Column Lineage Tracking")
    print("="*80)
    
    print("\n📊 Example: Tracking 'customer_name' column lineage")
    print("\nScenario:")
    print("1. Source: customers.first_name and customers.last_name")
    print("2. Transformation: CONCAT(first_name, ' ', last_name) AS customer_name")
    print("3. Used in: order_analysis.sql query")
    print("4. Shows up in: Reports and dashboards")
    
    print("\n📊 Example: Tracking 'total_spent' column lineage")
    print("\nScenario:")
    print("1. Source: orders.total_amount")
    print("2. Transformation: SUM(total_amount) AS total_spent")
    print("3. Used in: vw_customer_summary view")
    print("4. Further used in: customer_tier calculation (CASE WHEN logic)")


def main():
    """
    Main execution function
    """
    print("="*80)
    print("SQL RAG System - Complete Example")
    print("="*80)
    
    # Step 1: Create sample SQL files
    print("\n[Step 1] Creating sample SQL files...")
    base_dir = create_sample_sql_files()
    
    # Step 2: Initialize orchestrator
    print("\n[Step 2] Initializing metadata orchestrator...")
    orchestrator = SQLMetadataOrchestrator(
        base_path=base_dir,
        dialect=SQLDialect.MYSQL  # Using MySQL dialect for this example
    )
    
    # Step 3: Process all files
    print("\n[Step 3] Processing all SQL files...")
    metadata = orchestrator.process_all(recursive=True)
    
    # Step 4: Save metadata
    print("\n[Step 4] Saving metadata...")
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    orchestrator.save_metadata("output/metadata.json")
    
    # Step 5: Demonstrate lineage queries
    print("\n[Step 5] Demonstrating lineage tracking...")
    
    # Get table lineage
    print("\n" + "-"*80)
    print("Table Lineage: customers")
    print("-"*80)
    customer_lineage = orchestrator.get_table_lineage("customers")
    print(json.dumps(customer_lineage, indent=2))
    
    print("\n" + "-"*80)
    print("Table Lineage: orders")
    print("-"*80)
    order_lineage = orchestrator.get_table_lineage("orders")
    print(json.dumps(order_lineage, indent=2))
    
    # Get column lineage
    print("\n" + "-"*80)
    print("Column Lineage: customers.first_name")
    print("-"*80)
    column_lineage = orchestrator.get_column_lineage("customers", "first_name")
    print(json.dumps(column_lineage, indent=2))
    
    # Additional demonstrations
    demonstrate_lineage_tracking()
    
    # Print summary statistics
    print("\n" + "="*80)
    print("EXTRACTION SUMMARY")
    print("="*80)
    stats = metadata['processing_stats']
    print(f"\nTotal Tables: {stats['tables_extracted']}")
    print(f"Total Queries: {stats['queries_extracted']}")
    print(f"Total Procedures/Functions: {stats['procedures_extracted']}")
    print(f"Total Relationships: {stats['relationships_extracted']}")
    
    print("\n" + "="*80)
    print("✅ Example Complete!")
    print("="*80)
    print(f"\nOutputs saved to: {output_dir.absolute()}")
    print(f"Sample SQL files in: {base_dir}")
    print("\nNext Steps:")
    print("1. Review the extracted metadata in output/metadata.json")
    print("2. Examine the lineage tracking results above")
    print("3. Move to Component 2: Lineage Graph Builder")
    print("4. Then integrate with Vector Database (Component 3)")
    

if __name__ == "__main__":
    main()
