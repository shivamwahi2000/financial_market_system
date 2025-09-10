"""
Snowflake Operations Module
==========================
Handles all Snowflake database operations including data loading and Cortex AI
"""

import pandas as pd
import numpy as np
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas
import snowflake.snowpark as snowpark
from snowflake.snowpark import Session
from snowflake.snowpark.functions import col, lit, when, avg, sum as sum_, count, max as max_, min as min_
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any, Union
from .config import Config

# Set up logging
logging.basicConfig(level=getattr(logging, Config.LOG_LEVEL), format=Config.LOG_FORMAT)
logger = logging.getLogger(__name__)

class SnowflakeOperations:
    """
    Comprehensive Snowflake operations manager with Cortex AI integration
    """
    
    def __init__(self):
        self.config = Config()
        self.connection = None
        self.session = None
        
        # Validate Snowflake configuration
        validations = self.config.validate_config()
        required_fields = ['snowflake_account', 'snowflake_user', 'snowflake_password']
        
        missing_fields = [field for field in required_fields if not validations[field]]
        if missing_fields:
            logger.error(f"❌ Missing Snowflake configuration: {missing_fields}")
            raise ValueError(f"Missing required Snowflake configuration: {missing_fields}")
    
    def connect(self) -> bool:
        """
        Establish connection to Snowflake
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Create standard connection
            connection_params = self.config.get_snowflake_connection_params()
            self.connection = snowflake.connector.connect(**connection_params)
            
            # Create Snowpark session
            self.session = Session.builder.configs(connection_params).create()
            
            logger.info("✅ Successfully connected to Snowflake")
            
            # Test connection with a simple query
            test_result = self.execute_query("SELECT CURRENT_VERSION() as version")
            if not test_result.empty:
                version = test_result.iloc[0]['VERSION']
                logger.info(f"🏔️ Snowflake version: {version}")
            
            # Test Cortex availability
            self._test_cortex_availability()
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to connect to Snowflake: {e}")
            self.connection = None
            self.session = None
            return False
    
    def _test_cortex_availability(self) -> bool:
        """
        Test if Snowflake Cortex is available and working
        
        Returns:
            True if Cortex is available
        """
        try:
            test_query = "SELECT SNOWFLAKE.CORTEX.SENTIMENT('This is great news!') as test_sentiment"
            result = self.execute_query(test_query)
            
            if not result.empty:
                sentiment_score = result.iloc[0]['TEST_SENTIMENT']
                logger.info(f"✅ Cortex AI is available! Test sentiment: {sentiment_score}")
                return True
            else:
                logger.warning("⚠️ Cortex test returned empty result")
                return False
                
        except Exception as e:
            logger.warning(f"⚠️ Cortex AI may not be available: {e}")
            return False
    
    def execute_query(self, query: str, params: Optional[Dict] = None) -> pd.DataFrame:
        """
        Execute a SQL query and return results as DataFrame
        
        Args:
            query: SQL query to execute
            params: Optional parameters for the query
            
        Returns:
            DataFrame with query results
        """
        if not self.connection:
            logger.error("❌ No Snowflake connection available")
            return pd.DataFrame()
        
        try:
            cursor = self.connection.cursor()
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            # Fetch results
            results = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            
            cursor.close()
            
            df = pd.DataFrame(results, columns=columns)
            logger.debug(f"📊 Query returned {len(df)} rows")
            
            return df
            
        except Exception as e:
            logger.error(f"❌ Query execution failed: {e}")
            logger.debug(f"Query was: {query[:200]}...")
            return pd.DataFrame()
    
    def write_dataframe(self, df: pd.DataFrame, table_name: str, 
                       schema: str = None, overwrite: bool = False, 
                       chunk_size: int = 10000) -> bool:
        """
        Write DataFrame to Snowflake table
        
        Args:
            df: DataFrame to write
            table_name: Target table name
            schema: Target schema (defaults to BRONZE)
            overwrite: Whether to overwrite existing data
            chunk_size: Number of rows per chunk
            
        Returns:
            True if successful
        """
        if df.empty:
            logger.warning(f"⚠️ No data to write to {table_name}")
            return False
        
        if not self.connection:
            logger.error("❌ No Snowflake connection available")
            return False
        
        # Default schema
        if schema is None:
            schema = self.config.SCHEMAS['bronze']
        
        try:
            logger.info(f"📤 Writing {len(df)} rows to {schema}.{table_name}")
            
            # Prepare DataFrame for Snowflake
            df_clean = self._prepare_dataframe_for_snowflake(df, table_name)
            
            # Write data in chunks if large
            if len(df_clean) > chunk_size:
                logger.info(f"📦 Writing data in chunks of {chunk_size}")
                
                success_count = 0
                total_chunks = len(df_clean) // chunk_size + (1 if len(df_clean) % chunk_size else 0)
                
                for i in range(0, len(df_clean), chunk_size):
                    chunk = df_clean.iloc[i:i + chunk_size]
                    chunk_num = i // chunk_size + 1
                    
                    logger.info(f"📦 Writing chunk {chunk_num}/{total_chunks}")
                    
                    success, nchunks, nrows, _ = write_pandas(
                        conn=self.connection,
                        df=chunk,
                        table_name=table_name,
                        database=self.config.SNOWFLAKE_DATABASE,
                        schema=schema,
                        auto_create_table=False,
                        overwrite=(overwrite and i == 0),  # Only overwrite on first chunk
                        quote_identifiers=False
                    )
                    
                    if success:
                        success_count += 1
                    else:
                        logger.error(f"❌ Failed to write chunk {chunk_num}")
                
                if success_count == total_chunks:
                    logger.info(f"✅ Successfully wrote all {len(df_clean)} rows to {schema}.{table_name}")
                    return True
                else:
                    logger.error(f"❌ Only {success_count}/{total_chunks} chunks written successfully")
                    return False
            
            else:
                # Write all data at once
                success, nchunks, nrows, _ = write_pandas(
                    conn=self.connection,
                    df=df_clean,
                    table_name=table_name,
                    database=self.config.SNOWFLAKE_DATABASE,
                    schema=schema,
                    auto_create_table=False,
                    overwrite=overwrite,
                    quote_identifiers=False
                )
                
                if success:
                    logger.info(f"✅ Successfully wrote {nrows} rows to {schema}.{table_name}")
                    return True
                else:
                    logger.error(f"❌ Failed to write data to {schema}.{table_name}")
                    return False
                    
        except Exception as e:
            logger.error(f"❌ Error writing DataFrame to Snowflake: {e}")
            return False
    
    def _prepare_dataframe_for_snowflake(self, df: pd.DataFrame, table_name: str) -> pd.DataFrame:
        """
        Prepare DataFrame for Snowflake ingestion
        
        Args:
            df: Original DataFrame
            table_name: Target table name
            
        Returns:
            Cleaned DataFrame ready for Snowflake
        """
        df_clean = df.copy()
        
        # Handle different table types
        if 'market_data' in table_name.lower():
            # Handle stock market data
            numeric_columns = ['open_price', 'high_price', 'low_price', 'close_price', 'volume']
            for col in numeric_columns:
                if col in df_clean.columns:
                    df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce')
            
            # Handle timestamps - convert to string format for Snowflake TIMESTAMP_NTZ
            timestamp_columns = ['data_timestamp', 'ingestion_timestamp']
            for col in timestamp_columns:
                if col in df_clean.columns:
                    # Convert to datetime first, then floor to seconds (remove microseconds)
                    df_clean[col] = pd.to_datetime(df_clean[col], errors='coerce')
                    # Floor to seconds to avoid microsecond precision issues
                    df_clean[col] = df_clean[col].dt.floor('s')
                    # Convert to string format that Snowflake can handle
                    df_clean[col] = df_clean[col].dt.strftime('%Y-%m-%d %H:%M:%S')
        
        elif 'news' in table_name.lower():
            # Handle news data
            text_columns = ['headline', 'summary', 'full_content']
            for col in text_columns:
                if col in df_clean.columns:
                    # Limit text length and clean
                    max_lengths = {'headline': 1000, 'summary': 2000, 'full_content': 5000}
                    max_len = max_lengths.get(col, 1000)
                    
                    df_clean[col] = df_clean[col].astype(str).apply(
                        lambda x: x[:max_len] if len(x) > max_len else x
                    )
            
            # Handle news timestamps
            news_timestamp_columns = ['published_timestamp', 'ingestion_timestamp']
            for col in news_timestamp_columns:
                if col in df_clean.columns:
                    # Convert to datetime first, then floor to seconds (remove microseconds)
                    df_clean[col] = pd.to_datetime(df_clean[col], errors='coerce')
                    # Floor to seconds to avoid microsecond precision issues
                    df_clean[col] = df_clean[col].dt.floor('s')
                    # Convert to string format that Snowflake can handle
                    df_clean[col] = df_clean[col].dt.strftime('%Y-%m-%d %H:%M:%S')
            
            # Convert array columns to JSON strings
            array_columns = ['mentioned_symbols']
            for col in array_columns:
                if col in df_clean.columns:
                    df_clean[col] = df_clean[col].apply(
                        lambda x: x if isinstance(x, str) else json.dumps(x) if x else "[]"
                    )
        
        # Handle NaN values
        df_clean = df_clean.replace({np.nan: None})
        
        # Ensure date columns are properly formatted
        date_columns = ['ingestion_date', 'published_date']
        for col in date_columns:
            if col in df_clean.columns:
                df_clean[col] = pd.to_datetime(df_clean[col], errors='coerce').dt.date
        
        return df_clean
    
    def process_news_with_cortex(self, batch_size: int = 100) -> bool:
        """
        Process news articles using Snowflake Cortex for sentiment analysis
        
        Args:
            batch_size: Number of articles to process at once
            
        Returns:
            True if successful
        """
        logger.info("🤖 Processing news with Cortex sentiment analysis")
        
        try:
            # Process news with Cortex in batches
            process_query = f"""
            INSERT INTO {self.config.SCHEMAS['silver']}.{self.config.TABLES['silver_news']} (
                article_id, headline_clean, overall_sentiment, sentiment_label, confidence_score,
                affected_symbols, published_timestamp, source_article_id, processed_timestamp
            )
            SELECT 
                article_id,
                headline,
                SNOWFLAKE.CORTEX.SENTIMENT(
                    headline || ' ' || COALESCE(summary, '')
                ) as sentiment_score,
                CASE 
                    WHEN SNOWFLAKE.CORTEX.SENTIMENT(headline || ' ' || COALESCE(summary, '')) > {self.config.SIGNAL_THRESHOLDS['sentiment_positive']} THEN 'POSITIVE'
                    WHEN SNOWFLAKE.CORTEX.SENTIMENT(headline || ' ' || COALESCE(summary, '')) < {self.config.SIGNAL_THRESHOLDS['sentiment_negative']} THEN 'NEGATIVE'
                    ELSE 'NEUTRAL'
                END as sentiment_label,
                ABS(SNOWFLAKE.CORTEX.SENTIMENT(headline || ' ' || COALESCE(summary, ''))) as confidence_score,
                mentioned_symbols,
                published_timestamp,
                article_id,
                CURRENT_TIMESTAMP() as processed_timestamp
            FROM {self.config.SCHEMAS['bronze']}.{self.config.TABLES['bronze_news']}
            WHERE article_id NOT IN (
                SELECT source_article_id 
                FROM {self.config.SCHEMAS['silver']}.{self.config.TABLES['silver_news']}
                WHERE source_article_id IS NOT NULL
            )
            AND headline IS NOT NULL
            AND LENGTH(headline) > 10
            LIMIT {batch_size}
            """
            
            result = self.execute_query(process_query)
            
            # Check how many rows were processed
            count_query = f"""
            SELECT COUNT(*) as processed_count
            FROM {self.config.SCHEMAS['silver']}.{self.config.TABLES['silver_news']}
            WHERE processed_timestamp >= DATEADD('minute', -5, CURRENT_TIMESTAMP())
            """
            
            count_result = self.execute_query(count_query)
            if not count_result.empty:
                processed_count = count_result.iloc[0]['PROCESSED_COUNT']
                logger.info(f"✅ Processed {processed_count} articles with Cortex")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error processing news with Cortex: {e}")
            return False
    
    def calculate_technical_indicators(self, symbols: List[str] = None, 
                                     lookback_days: int = None) -> bool:
        """
        Calculate technical indicators using SQL
        
        Args:
            symbols: List of symbols to process (None for all)
            lookback_days: Number of days to look back
            
        Returns:
            True if successful
        """
        if lookback_days is None:
            lookback_days = self.config.LOOKBACK_DAYS
        
        logger.info(f"📊 Calculating technical indicators for {lookback_days} days")
        
        try:
            # Build symbol filter
            symbol_filter = ""
            if symbols:
                symbols_str = "', '".join(symbols)
                symbol_filter = f"AND symbol IN ('{symbols_str}')"
            
            # Calculate technical indicators using SQL
            indicators_query = f"""
            INSERT INTO {self.config.SCHEMAS['silver']}.{self.config.TABLES['silver_indicators']} (
                calculation_id, symbol, calculation_timestamp,
                sma_5, sma_20, sma_50, ema_12, ema_26,
                rsi_14, macd_line, macd_signal, macd_histogram,
                bollinger_upper, bollinger_middle, bollinger_lower, atr_14,
                volume_sma_20, volume_ratio, trend_direction, calculation_date
            )
            WITH price_data AS (
                SELECT 
                    symbol,
                    data_timestamp,
                    close_price,
                    high_price,
                    low_price,
                    volume,
                    ROW_NUMBER() OVER (PARTITION BY symbol ORDER BY data_timestamp) as rn
                FROM {self.config.SCHEMAS['bronze']}.{self.config.TABLES['bronze_market_data']}
                WHERE data_timestamp >= DATEADD('day', -{lookback_days}, CURRENT_DATE())
                {symbol_filter}
                ORDER BY symbol, data_timestamp
            ),
            indicators AS (
                SELECT 
                    UUID_STRING() as calculation_id,
                    symbol,
                    data_timestamp as calculation_timestamp,
                    
                    -- Simple Moving Averages
                    AVG(close_price) OVER (
                        PARTITION BY symbol ORDER BY data_timestamp 
                        ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
                    ) as sma_5,
                    AVG(close_price) OVER (
                        PARTITION BY symbol ORDER BY data_timestamp 
                        ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
                    ) as sma_20,
                    AVG(close_price) OVER (
                        PARTITION BY symbol ORDER BY data_timestamp 
                        ROWS BETWEEN 49 PRECEDING AND CURRENT ROW
                    ) as sma_50,
                    
                    -- Exponential Moving Averages (approximated)
                    AVG(close_price) OVER (
                        PARTITION BY symbol ORDER BY data_timestamp 
                        ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
                    ) as ema_12,
                    AVG(close_price) OVER (
                        PARTITION BY symbol ORDER BY data_timestamp 
                        ROWS BETWEEN 25 PRECEDING AND CURRENT ROW
                    ) as ema_26,
                    
                    -- RSI components (simplified)
                    AVG(CASE WHEN close_price > LAG(close_price) OVER (PARTITION BY symbol ORDER BY data_timestamp) 
                         THEN close_price - LAG(close_price) OVER (PARTITION BY symbol ORDER BY data_timestamp) 
                         ELSE 0 END) OVER (
                        PARTITION BY symbol ORDER BY data_timestamp 
                        ROWS BETWEEN 13 PRECEDING AND CURRENT ROW
                    ) as avg_gain,
                    AVG(CASE WHEN close_price < LAG(close_price) OVER (PARTITION BY symbol ORDER BY data_timestamp) 
                         THEN LAG(close_price) OVER (PARTITION BY symbol ORDER BY data_timestamp) - close_price 
                         ELSE 0 END) OVER (
                        PARTITION BY symbol ORDER BY data_timestamp 
                        ROWS BETWEEN 13 PRECEDING AND CURRENT ROW
                    ) as avg_loss,
                    
                    -- Bollinger Bands
                    AVG(close_price) OVER (
                        PARTITION BY symbol ORDER BY data_timestamp 
                        ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
                    ) as bb_middle,
                    STDDEV(close_price) OVER (
                        PARTITION BY symbol ORDER BY data_timestamp 
                        ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
                    ) as bb_std,
                    
                    -- Volume indicators
                    AVG(volume) OVER (
                        PARTITION BY symbol ORDER BY data_timestamp 
                        ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
                    ) as volume_sma_20,
                    
                    -- True Range for ATR
                    GREATEST(
                        high_price - low_price,
                        ABS(high_price - LAG(close_price) OVER (PARTITION BY symbol ORDER BY data_timestamp)),
                        ABS(low_price - LAG(close_price) OVER (PARTITION BY symbol ORDER BY data_timestamp))
                    ) as true_range
                    
                FROM price_data
                WHERE rn >= 50  -- Need enough data for calculations
            ),
            final_indicators AS (
                SELECT 
                    calculation_id,
                    symbol,
                    calculation_timestamp,
                    sma_5,
                    sma_20,
                    sma_50,
                    ema_12,
                    ema_26,
                    
                    -- Calculate RSI
                    CASE 
                        WHEN avg_loss = 0 THEN 100
                        WHEN avg_gain = 0 THEN 0
                        ELSE 100 - (100 / (1 + (avg_gain / avg_loss)))
                    END as rsi_14,
                    
                    -- MACD calculations
                    (ema_12 - ema_26) as macd_line,
                    AVG(ema_12 - ema_26) OVER (
                        PARTITION BY symbol ORDER BY calculation_timestamp 
                        ROWS BETWEEN 8 PRECEDING AND CURRENT ROW
                    ) as macd_signal,
                    (ema_12 - ema_26) - AVG(ema_12 - ema_26) OVER (
                        PARTITION BY symbol ORDER BY calculation_timestamp 
                        ROWS BETWEEN 8 PRECEDING AND CURRENT ROW
                    ) as macd_histogram,
                    
                    -- Bollinger Bands
                    bb_middle + (2 * bb_std) as bollinger_upper,
                    bb_middle as bollinger_middle,
                    bb_middle - (2 * bb_std) as bollinger_lower,
                    
                    -- ATR
                    AVG(true_range) OVER (
                        PARTITION BY symbol ORDER BY calculation_timestamp 
                        ROWS BETWEEN 13 PRECEDING AND CURRENT ROW
                    ) as atr_14,
                    
                    volume_sma_20,
                    CASE 
                        WHEN volume_sma_20 = 0 THEN 0
                        ELSE volume / volume_sma_20
                    END as volume_ratio,
                    
                    -- Trend direction
                    CASE 
                        WHEN sma_5 > sma_20 AND sma_20 > sma_50 THEN 'BULLISH'
                        WHEN sma_5 < sma_20 AND sma_20 < sma_50 THEN 'BEARISH'
                        ELSE 'SIDEWAYS'
                    END as trend_direction,
                    
                    DATE(calculation_timestamp) as calculation_date
                    
                FROM indicators
            )
            SELECT * FROM final_indicators
            WHERE calculation_id NOT IN (
                SELECT calculation_id 
                FROM {self.config.SCHEMAS['silver']}.{self.config.TABLES['silver_indicators']}
            )
            """
            
            result = self.execute_query(indicators_query)
            
            # Check results
            count_query = f"""
            SELECT COUNT(*) as indicator_count
            FROM {self.config.SCHEMAS['silver']}.{self.config.TABLES['silver_indicators']}
            WHERE calculation_date >= CURRENT_DATE() - {lookback_days}
            """
            
            count_result = self.execute_query(count_query)
            if not count_result.empty:
                indicator_count = count_result.iloc[0]['INDICATOR_COUNT']
                logger.info(f"✅ Calculated {indicator_count} technical indicator records")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error calculating technical indicators: {e}")
            return False
    
    def get_data_summary(self) -> Dict[str, Any]:
        """
        Get a summary of all data in the system
        
        Returns:
            Dictionary with data counts and statistics
        """
        try:
            summary = {}
            
            # Bronze layer counts
            bronze_queries = {
                'stock_records': f"SELECT COUNT(*) as count FROM {self.config.SCHEMAS['bronze']}.{self.config.TABLES['bronze_market_data']}",
                'news_articles': f"SELECT COUNT(*) as count FROM {self.config.SCHEMAS['bronze']}.{self.config.TABLES['bronze_news']}",
                'unique_symbols': f"SELECT COUNT(DISTINCT symbol) as count FROM {self.config.SCHEMAS['bronze']}.{self.config.TABLES['bronze_market_data']}"
            }
            
            for key, query in bronze_queries.items():
                result = self.execute_query(query)
                summary[key] = result.iloc[0]['COUNT'] if not result.empty else 0
            
            # Silver layer counts
            silver_queries = {
                'processed_news': f"SELECT COUNT(*) as count FROM {self.config.SCHEMAS['silver']}.{self.config.TABLES['silver_news']}",
                'technical_indicators': f"SELECT COUNT(*) as count FROM {self.config.SCHEMAS['silver']}.{self.config.TABLES['silver_indicators']}"
            }
            
            for key, query in silver_queries.items():
                result = self.execute_query(query)
                summary[key] = result.iloc[0]['COUNT'] if not result.empty else 0
            
            # Data freshness
            freshness_query = f"""
            SELECT 
                MAX(ingestion_timestamp) as latest_stock_data,
                MAX(published_timestamp) as latest_news
            FROM {self.config.SCHEMAS['bronze']}.{self.config.TABLES['bronze_market_data']} 
            CROSS JOIN {self.config.SCHEMAS['bronze']}.{self.config.TABLES['bronze_news']}
            """
            
            freshness_result = self.execute_query(freshness_query)
            if not freshness_result.empty:
                summary['latest_stock_data'] = freshness_result.iloc[0]['LATEST_STOCK_DATA']
                summary['latest_news'] = freshness_result.iloc[0]['LATEST_NEWS']
            
            logger.info("✅ Generated data summary")
            return summary
            
        except Exception as e:
            logger.error(f"❌ Error generating data summary: {e}")
            return {}
    
    def close(self):
        """Close Snowflake connections"""
        try:
            if self.connection:
                self.connection.close()
                logger.info("🔒 Snowflake connection closed")
            
            if self.session:
                self.session.close()
                logger.info("🔒 Snowpark session closed")
                
        except Exception as e:
            logger.warning(f"⚠️ Error closing connections: {e}")

# Example usage and testing
if __name__ == "__main__":
    # Test Snowflake operations
    sf_ops = SnowflakeOperations()
    
    if sf_ops.connect():
        # Test basic query
        result = sf_ops.execute_query("SELECT CURRENT_TIMESTAMP() as current_time")
        print("✅ Connection test successful")
        print(result)
        
        # Test data summary
        summary = sf_ops.get_data_summary()
        print("\n📊 Data Summary:")
        for key, value in summary.items():
            print(f"  {key}: {value}")
        
        sf_ops.close()
    else:
        print("❌ Connection test failed")