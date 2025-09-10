"""
Financial Market Data System
===========================

A comprehensive financial data analysis system using:
- Alpha Vantage API for stock data
- News API for financial news  
- Snowflake for data warehouse
- Snowflake Cortex for AI-powered sentiment analysis
- Advanced analytics and backtesting

Author: Hackathon Team
Version: 1.0.0
"""

__version__ = "1.0.0"
__author__ = "Hackathon Team"

# Package imports for easy access
from .config import Config
from .data_ingestion import DataIngestion
from .snowflake_ops import SnowflakeOperations
from .analytics import TechnicalAnalytics
from .signals import SignalGenerator
from .backtesting import Backtester
from .visualization import Visualizer

__all__ = [
    'Config',
    'DataIngestion', 
    'SnowflakeOperations',
    'TechnicalAnalytics',
    'SignalGenerator',
    'Backtester',
    'Visualizer',
]
