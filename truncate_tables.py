#!/usr/bin/env python3
"""
Script to truncate all tables in the Financial Market System Snowflake database
"""

import sys
import os
import logging

# Add src to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from src import Config, SnowflakeOperations

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

def truncate_all_tables():
    """
    Truncate all tables in the financial system
    """
    try:
        logger.info("🗑️ Starting table truncation process...")
        
        # Initialize Snowflake connection
        snowflake_ops = SnowflakeOperations()
        if not snowflake_ops.connect():
            logger.error("❌ Failed to connect to Snowflake")
            return False
        
        config = Config()
        
        # Get all tables from configuration
        tables_to_truncate = []
        
        # Bronze schema tables
        for table_key, table_name in config.TABLES.items():
            if table_key.startswith('bronze'):
                schema = config.SCHEMAS['bronze']
                tables_to_truncate.append((schema, table_name))
            elif table_key.startswith('silver'):
                schema = config.SCHEMAS['silver']
                tables_to_truncate.append((schema, table_name))
            elif table_key.startswith('gold'):
                schema = config.SCHEMAS['gold']
                tables_to_truncate.append((schema, table_name))
        
        logger.info(f"📋 Found {len(tables_to_truncate)} tables to truncate")
        
        # Truncate each table
        success_count = 0
        for schema, table_name in tables_to_truncate:
            try:
                # Check if table exists first
                check_query = f"""
                SELECT COUNT(*) as table_count 
                FROM INFORMATION_SCHEMA.TABLES 
                WHERE TABLE_SCHEMA = '{schema}' 
                AND TABLE_NAME = '{table_name.upper()}'
                """
                
                result = snowflake_ops.execute_query(check_query)
                
                if not result.empty and result.iloc[0]['TABLE_COUNT'] > 0:
                    # Table exists, truncate it
                    truncate_query = f"TRUNCATE TABLE {schema}.{table_name}"
                    
                    # Get row count before truncation
                    count_query = f"SELECT COUNT(*) as row_count FROM {schema}.{table_name}"
                    count_result = snowflake_ops.execute_query(count_query)
                    row_count = count_result.iloc[0]['ROW_COUNT'] if not count_result.empty else 0
                    
                    # Execute truncate
                    snowflake_ops.execute_query(truncate_query)
                    logger.info(f"✅ Truncated {schema}.{table_name} ({row_count:,} rows removed)")
                    success_count += 1
                else:
                    logger.info(f"⏭️  Skipped {schema}.{table_name} (table does not exist)")
                    
            except Exception as e:
                logger.error(f"❌ Failed to truncate {schema}.{table_name}: {e}")
        
        logger.info(f"🎉 Truncation completed! Successfully truncated {success_count} tables")
        
        # Close connection
        snowflake_ops.close()
        return True
        
    except Exception as e:
        logger.error(f"❌ Truncation process failed: {e}")
        return False

if __name__ == "__main__":
    logger.info("🚀 Financial System Table Truncation Utility")
    logger.info("=" * 60)
    
    # Confirm with user
    confirm = input("⚠️  This will DELETE ALL DATA from all tables. Are you sure? (yes/no): ")
    if confirm.lower() != 'yes':
        logger.info("❌ Operation cancelled by user")
        sys.exit(0)
    
    success = truncate_all_tables()
    
    if success:
        logger.info("✅ All done! Tables have been truncated successfully.")
        sys.exit(0)
    else:
        logger.error("❌ Truncation process failed!")
        sys.exit(1)