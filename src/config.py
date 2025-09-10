"""
Configuration Management
=======================
Centralized configuration for the Financial Market Data System
"""

import os
from typing import List, Dict, Any
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """
    Centralized configuration class for all system settings
    """
    
    # API Configuration
    ALPHA_VANTAGE_KEY: str = os.getenv('ALPHA_VANTAGE_KEY')
    NEWS_API_KEY: str = os.getenv('NEWS_API_KEY')
    
    # Snowflake Configuration
    SNOWFLAKE_ACCOUNT: str = os.getenv('SNOWFLAKE_ACCOUNT')
    SNOWFLAKE_USER: str = os.getenv('SNOWFLAKE_USER') 
    SNOWFLAKE_PASSWORD: str = os.getenv('SNOWFLAKE_PASSWORD')
    SNOWFLAKE_WAREHOUSE: str = os.getenv('SNOWFLAKE_WAREHOUSE', 'COMPUTE_WH')
    SNOWFLAKE_DATABASE: str = os.getenv('SNOWFLAKE_DATABASE', 'FINANCIAL_MARKET_DB')
    SNOWFLAKE_ROLE: str = os.getenv('SNOWFLAKE_ROLE', 'ACCOUNTADMIN')
    
    # Analysis Parameters
    DEFAULT_SYMBOLS: List[str] = os.getenv('DEFAULT_SYMBOLS', 'AAPL,GOOGL,MSFT,AMZN,TSLA').split(',')
    LOOKBACK_DAYS: int = int(os.getenv('LOOKBACK_DAYS', '30'))
    NEWS_LOOKBACK_DAYS: int = int(os.getenv('NEWS_LOOKBACK_DAYS', '7'))
    
    # API Rate Limiting
    ALPHA_VANTAGE_CALLS_PER_MINUTE: int = 5
    NEWS_API_CALLS_PER_HOUR: int = 1000
    
    # Technical Analysis Parameters
    TECHNICAL_INDICATORS = {
        'sma_periods': [5, 20, 50, 200],
        'ema_periods': [12, 26],
        'rsi_period': 14,
        'macd_fast': 12,
        'macd_slow': 26,
        'macd_signal': 9,
        'bollinger_period': 20,
        'bollinger_std': 2,
        'atr_period': 14
    }
    
    # Signal Generation Parameters
    SIGNAL_THRESHOLDS = {
        'rsi_overbought': 70,
        'rsi_oversold': 30,
        'sentiment_positive': 0.1,
        'sentiment_negative': -0.1,
        'volume_spike_threshold': 2.0,
        'price_change_threshold': 0.02
    }
    
    # Backtesting Parameters
    BACKTEST_CONFIG = {
        'initial_capital': 100000,
        'commission_rate': 0.001,
        'slippage_bps': 5,
        'max_position_size': 0.20,  # Max 20% per position
        'benchmark_symbol': 'SPY'
    }
    
    # Database Schema Configuration
    SCHEMAS = {
        'bronze': 'BRONZE',
        'silver': 'SILVER', 
        'gold': 'GOLD'
    }
    
    # Table Names
    TABLES = {
        'bronze_market_data': 'bronze_market_data_raw',
        'bronze_news': 'bronze_news_raw',
        'bronze_companies': 'bronze_company_universe',
        'silver_market_data': 'silver_market_data_quality',
        'silver_news': 'silver_news_enriched',
        'silver_indicators': 'silver_technical_indicators',
        'gold_signals': 'gold_trading_signals',
        'gold_portfolio': 'gold_portfolio_analytics',
        'gold_intelligence': 'gold_market_intelligence'
    }
    
    # Logging Configuration
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FORMAT: str = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    @classmethod
    def validate_config(cls) -> Dict[str, bool]:
        """
        Validate that all required configuration is present
        
        Returns:
            Dict with validation results
        """
        validations = {
            'alpha_vantage_key': cls.ALPHA_VANTAGE_KEY is not None and cls.ALPHA_VANTAGE_KEY != 'your_alpha_vantage_key_here',
            'news_api_key': cls.NEWS_API_KEY is not None and cls.NEWS_API_KEY != 'your_news_api_key_here',
            'snowflake_account': cls.SNOWFLAKE_ACCOUNT is not None and cls.SNOWFLAKE_ACCOUNT != 'your_account.gcp.snowflakecomputing.com',
            'snowflake_user': cls.SNOWFLAKE_USER is not None and cls.SNOWFLAKE_USER != 'your_username',
            'snowflake_password': cls.SNOWFLAKE_PASSWORD is not None and cls.SNOWFLAKE_PASSWORD != 'your_password'
        }
        
        return validations
    
    @classmethod
    def get_snowflake_connection_params(cls) -> Dict[str, Any]:
        """
        Get Snowflake connection parameters as a dictionary
        
        Returns:
            Connection parameters for Snowflake
        """
        return {
            'account': cls.SNOWFLAKE_ACCOUNT,
            'user': cls.SNOWFLAKE_USER,
            'password': cls.SNOWFLAKE_PASSWORD,
            'warehouse': cls.SNOWFLAKE_WAREHOUSE,
            'database': cls.SNOWFLAKE_DATABASE,
            'role': cls.SNOWFLAKE_ROLE
        }
    
    @classmethod
    def get_api_headers(cls) -> Dict[str, Dict[str, str]]:
        """
        Get API headers for external services
        
        Returns:
            Headers for different APIs
        """
        return {
            'alpha_vantage': {
                'User-Agent': 'Financial-Market-System/1.0'
            },
            'news_api': {
                'User-Agent': 'Financial-Market-System/1.0',
                'X-API-Key': cls.NEWS_API_KEY
            }
        }
    
    @classmethod
    def print_config_summary(cls) -> None:
        """
        Print a summary of the current configuration (without sensitive data)
        """
        print("🔧 Configuration Summary")
        print("=" * 50)
        print(f"📊 Symbols to analyze: {', '.join(cls.DEFAULT_SYMBOLS)}")
        print(f"📅 Lookback period: {cls.LOOKBACK_DAYS} days")
        print(f"📰 News lookback: {cls.NEWS_LOOKBACK_DAYS} days")
        print(f"🏦 Snowflake database: {cls.SNOWFLAKE_DATABASE}")
        print(f"💰 Initial capital: ${cls.BACKTEST_CONFIG['initial_capital']:,}")
        print(f"📈 Max position size: {cls.BACKTEST_CONFIG['max_position_size']*100}%")
        
        # Validation status
        validations = cls.validate_config()
        print("\n🔐 Configuration Status:")
        for key, is_valid in validations.items():
            status = "✅" if is_valid else "❌"
            print(f"  {status} {key.replace('_', ' ').title()}")
        
        all_valid = all(validations.values())
        if all_valid:
            print("\n🎉 All configurations are valid!")
        else:
            print("\n⚠️  Please update your .env file with valid credentials")

# Global config instance
config = Config()

# Validation on import
if __name__ == "__main__":
    config.print_config_summary()