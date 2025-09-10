"""
Financial Market Data System - Main Orchestration Script
======================================================
Complete end-to-end financial analytics system with real-time data processing,
AI-powered sentiment analysis, signal generation, and backtesting.

Usage:
    python main.py --mode [ingest|analyze|backtest|dashboard|full]
    python main.py --symbols AAPL,GOOGL,MSFT --days 30
    python main.py --full --export-charts
"""

import argparse
import sys
import os
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import pandas as pd
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings('ignore')

# Add src to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

# Import our modules
from src import (
    Config, 
    DataIngestion, 
    SnowflakeOperations, 
    TechnicalAnalytics, 
    SignalGenerator,
    Backtester, 
    Visualizer
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('financial_system.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

class FinancialSystemOrchestrator:
    """
    Main orchestrator for the complete financial system
    """
    
    def __init__(self, config_override: Dict[str, Any] = None):
        """
        Initialize the financial system
        
        Args:
            config_override: Optional configuration overrides
        """
        self.config = Config()
        
        # Apply any configuration overrides
        if config_override:
            for key, value in config_override.items():
                if hasattr(self.config, key):
                    setattr(self.config, key, value)
        
        # Initialize components
        self.data_ingestion = None
        self.snowflake_ops = None
        self.analytics = None
        self.signal_generator = None
        self.backtester = None
        self.visualizer = None
        
        # Data storage
        self.market_data = pd.DataFrame()
        self.news_data = pd.DataFrame()
        self.signals_data = pd.DataFrame()
        self.backtest_results = {}
        
        logger.info("🚀 Financial System Orchestrator initialized")
    
    def initialize_components(self) -> bool:
        """
        Initialize all system components
        
        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info("🔧 Initializing system components...")
            
            # Validate configuration
            validations = self.config.validate_config()
            missing_configs = [k for k, v in validations.items() if not v]
            
            if missing_configs:
                logger.error(f"❌ Missing configurations: {missing_configs}")
                logger.error("Please update your .env file with valid credentials")
                return False
            
            # Initialize data ingestion
            self.data_ingestion = DataIngestion()
            logger.info("✅ Data ingestion component initialized")
            
            # Initialize Snowflake operations
            self.snowflake_ops = SnowflakeOperations()
            if not self.snowflake_ops.connect():
                logger.error("❌ Failed to connect to Snowflake")
                return False
            logger.info("✅ Snowflake operations initialized")
            
            # Initialize analytics
            self.analytics = TechnicalAnalytics(self.snowflake_ops)
            logger.info("✅ Technical analytics initialized")
            
            # Initialize signal generator
            self.signal_generator = SignalGenerator(self.snowflake_ops)
            logger.info("✅ Signal generator initialized")
            
            # Initialize backtester
            self.backtester = Backtester(self.snowflake_ops)
            logger.info("✅ Backtester initialized")
            
            # Initialize visualizer
            self.visualizer = Visualizer()
            logger.info("✅ Visualizer initialized")
            
            logger.info("🎉 All components initialized successfully!")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error initializing components: {e}")
            return False
    
    def run_data_ingestion(self, symbols: List[str] = None, 
                          ingest_news: bool = True) -> bool:
        """
        Run complete data ingestion pipeline
        
        Args:
            symbols: List of symbols to fetch (uses config default if None)
            ingest_news: Whether to ingest news data
            
        Returns:
            True if successful
        """
        try:
            logger.info("📡 Starting data ingestion pipeline...")
            
            if symbols is None:
                symbols = self.config.DEFAULT_SYMBOLS
            
            # Fetch stock data
            logger.info(f"📈 Fetching stock data for: {', '.join(symbols)}")
            stock_data = self.data_ingestion.fetch_batch_stock_data(symbols)
            
            if not stock_data.empty:
                # Write to Snowflake
                success = self.snowflake_ops.write_dataframe(
                    stock_data, 
                    self.config.TABLES['bronze_market_data'], 
                    schema=self.config.SCHEMAS['bronze']
                )
                
                if success:
                    logger.info(f"✅ Loaded {len(stock_data)} stock records to Snowflake")
                    self.market_data = stock_data
                else:
                    logger.error("❌ Failed to load stock data to Snowflake")
                    return False
            else:
                logger.warning("⚠️ No stock data retrieved")
            
            # Fetch news data
            if ingest_news:
                logger.info("📰 Fetching news data...")
                news_data = self.data_ingestion.fetch_financial_news_batch(symbols)
                
                if not news_data.empty:
                    # Write to Snowflake
                    success = self.snowflake_ops.write_dataframe(
                        news_data,
                        self.config.TABLES['bronze_news'],
                        schema=self.config.SCHEMAS['bronze']
                    )
                    
                    if success:
                        logger.info(f"✅ Loaded {len(news_data)} news articles to Snowflake")
                        
                        # Process with Cortex
                        self.snowflake_ops.process_news_with_cortex()
                        self.news_data = news_data
                    else:
                        logger.error("❌ Failed to load news data to Snowflake")
                        return False
                else:
                    logger.warning("⚠️ No news data retrieved")
            
            logger.info("✅ Data ingestion completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Data ingestion failed: {e}")
            return False
    
    def run_technical_analysis(self, symbols: List[str] = None) -> bool:
        """
        Run technical analysis and feature engineering
        
        Args:
            symbols: List of symbols to analyze
            
        Returns:
            True if successful
        """
        try:
            logger.info("📊 Starting technical analysis...")
            
            # Get data from Snowflake if not already loaded
            if self.market_data.empty:
                query = f"""
                SELECT * FROM {self.config.SCHEMAS['bronze']}.{self.config.TABLES['bronze_market_data']}
                WHERE ingestion_timestamp >= DATEADD('day', -{self.config.LOOKBACK_DAYS}, CURRENT_TIMESTAMP())
                """
                
                if symbols:
                    symbols_str = "', '".join(symbols)
                    query += f" AND symbol IN ('{symbols_str}')"
                
                query += " ORDER BY symbol, data_timestamp"
                
                self.market_data = self.snowflake_ops.execute_query(query)
            
            if self.market_data.empty:
                logger.error("❌ No market data available for analysis")
                return False
            
            # Calculate technical indicators
            logger.info("🔢 Calculating technical indicators...")
            indicators_data = self.analytics.calculate_technical_indicators(
                self.market_data,
                symbol_col='SYMBOL',
                price_col='CLOSE_PRICE', 
                volume_col='VOLUME',
                high_col='HIGH_PRICE',
                low_col='LOW_PRICE',
                timestamp_col='DATA_TIMESTAMP'
            )
            
            if not indicators_data.empty:
                # Keep full data for signal generation (before schema preparation)
                self.market_data = indicators_data.copy()
                
                # Create database-specific version for Snowflake
                # The _prepare_for_database_schema method is called within calculate_technical_indicators
                # So indicators_data already has the correct schema, but let's get the DB version
                db_indicators = self.analytics._prepare_for_database_schema(
                    indicators_data, 'DATA_TIMESTAMP'
                )
                
                # Write only the database schema to Snowflake
                success = self.snowflake_ops.write_dataframe(
                    db_indicators,
                    self.config.TABLES['silver_indicators'],
                    schema=self.config.SCHEMAS['silver']
                )
                
                if success:
                    logger.info(f"✅ Calculated indicators for {len(indicators_data)} records")
                else:
                    logger.error("❌ Failed to save indicators to Snowflake")
            
            logger.info("✅ Technical analysis completed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Technical analysis failed: {e}")
            return False
    
    def run_signal_generation(self) -> bool:
        """
        Run signal generation combining technical and sentiment analysis
        
        Returns:
            True if successful
        """
        try:
            logger.info("🎯 Starting signal generation...")
            
            # Get processed news data
            if self.news_data.empty:
                news_query = f"""
                SELECT * FROM {self.config.SCHEMAS['silver']}.{self.config.TABLES['silver_news']}
                WHERE processed_timestamp >= DATEADD('day', -{self.config.NEWS_LOOKBACK_DAYS}, CURRENT_TIMESTAMP())
                ORDER BY published_timestamp DESC
                """
                self.news_data = self.snowflake_ops.execute_query(news_query)
            
            # Generate technical signals
            logger.info("🔧 Generating technical signals...")
            technical_signals = self.signal_generator.generate_technical_signals(self.market_data)
            
            # Add sentiment signals
            if not self.news_data.empty:
                logger.info("📰 Adding sentiment signals...")
                combined_signals = self.signal_generator.generate_sentiment_signals(
                    technical_signals, self.news_data
                )
            else:
                logger.warning("⚠️ No news data available, using technical signals only")
                # Add default sentiment columns for the combined signals method
                technical_signals['sentiment_signal'] = 0.0  # Neutral sentiment
                technical_signals['sentiment_strength'] = 0.0  # No confidence in sentiment
                combined_signals = technical_signals
            
            # Generate final combined signals
            logger.info("🎲 Combining all signals...")
            final_signals = self.signal_generator.generate_combined_signals(combined_signals)
            
            if not final_signals.empty:
                # Prepare signals for database schema
                db_signals = self.signal_generator.prepare_signals_for_database(final_signals)
                
                # Write signals to Snowflake
                success = self.snowflake_ops.write_dataframe(
                    db_signals,
                    self.config.TABLES['gold_signals'],
                    schema=self.config.SCHEMAS['gold']
                )
                
                if success:
                    logger.info(f"✅ Generated {len(final_signals)} trading signals")
                    self.signals_data = final_signals
                    
                    # Generate signal summary
                    signal_summary = self.signal_generator.get_signal_summary(final_signals)
                    logger.info("📋 Signal Summary:")
                    for key, value in signal_summary.items():
                        if isinstance(value, (int, float)):
                            logger.info(f"  {key}: {value}")
                        elif isinstance(value, dict) and len(value) < 10:
                            logger.info(f"  {key}: {value}")
                
                else:
                    logger.error("❌ Failed to save signals to Snowflake")
                    return False
            
            logger.info("✅ Signal generation completed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Signal generation failed: {e}")
            return False
    
    def run_backtesting(self, start_date: str = None, end_date: str = None) -> bool:
        """
        Run backtesting on generated signals
        
        Args:
            start_date: Start date for backtest (YYYY-MM-DD)
            end_date: End date for backtest (YYYY-MM-DD)
            
        Returns:
            True if successful
        """
        try:
            logger.info("🔄 Starting backtesting...")
            
            if self.signals_data.empty:
                logger.error("❌ No signals available for backtesting")
                return False
            
            # Run backtest
            self.backtest_results = self.backtester.run_backtest(
                self.signals_data,
                self.market_data,
                start_date=start_date,
                end_date=end_date
            )
            
            if self.backtest_results:
                logger.info("✅ Backtesting completed")
                
                # Generate and display report
                report = self.backtester.generate_backtest_report(self.backtest_results)
                logger.info("📊 BACKTESTING REPORT")
                logger.info("=" * 50)
                for line in report.split('\n'):
                    logger.info(line)
                
                # Save results to Snowflake
                if 'portfolio_timeline' in self.backtest_results:
                    portfolio_df = pd.DataFrame(self.backtest_results['portfolio_timeline'])
                    self.snowflake_ops.write_dataframe(
                        portfolio_df,
                        self.config.TABLES['gold_portfolio'],
                        schema=self.config.SCHEMAS['gold']
                    )
                
                return True
            else:
                logger.error("❌ Backtesting failed")
                return False
                
        except Exception as e:
            logger.error(f"❌ Backtesting failed: {e}")
            return False
    
    def create_dashboards(self, export_charts: bool = False, 
                         output_dir: str = "output") -> bool:
        """
        Create comprehensive dashboards and visualizations
        
        Args:
            export_charts: Whether to export charts to files
            output_dir: Directory to save exported charts
            
        Returns:
            True if successful
        """
        try:
            logger.info("📊 Creating dashboards and visualizations...")
            
            # Create output directory if exporting
            if export_charts:
                os.makedirs(output_dir, exist_ok=True)
            
            # 1. Price charts for each symbol
            for symbol in self.config.DEFAULT_SYMBOLS:
                if not self.market_data.empty:
                    symbol_data = self.market_data[self.market_data['symbol'] == symbol]
                    if not symbol_data.empty:
                        logger.info(f"📈 Creating price chart for {symbol}")
                        price_fig = self.visualizer.create_price_chart(
                            self.market_data, 
                            symbol=symbol,
                            show_indicators=True,
                            show_volume=True
                        )
                        
                        if export_charts:
                            self.visualizer.save_chart(
                                price_fig, 
                                f"{output_dir}/{symbol}_price_analysis",
                                'html'
                            )
            
            # 2. Sentiment analysis dashboard
            if not self.news_data.empty:
                logger.info("📰 Creating sentiment analysis dashboard")
                sentiment_fig = self.visualizer.create_sentiment_analysis_chart(self.news_data)
                
                if export_charts:
                    self.visualizer.save_chart(
                        sentiment_fig,
                        f"{output_dir}/sentiment_analysis",
                        'html'
                    )
            
            # 3. Portfolio performance dashboard
            if self.backtest_results:
                logger.info("💼 Creating portfolio performance dashboard")
                portfolio_fig = self.visualizer.create_portfolio_performance_chart(self.backtest_results)
                
                if export_charts:
                    self.visualizer.save_chart(
                        portfolio_fig,
                        f"{output_dir}/portfolio_performance",
                        'html'
                    )
            
            # 4. Signal analysis dashboard
            if not self.signals_data.empty:
                logger.info("🎯 Creating signal analysis dashboard")
                signals_fig = self.visualizer.create_signal_analysis_chart(self.signals_data)
                
                if export_charts:
                    self.visualizer.save_chart(
                        signals_fig,
                        f"{output_dir}/signal_analysis",
                        'html'
                    )
            
            # 5. Risk metrics dashboard
            if self.backtest_results:
                logger.info("⚠️ Creating risk metrics dashboard")
                risk_fig = self.visualizer.create_risk_metrics_dashboard(self.backtest_results)
                
                if export_charts:
                    self.visualizer.save_chart(
                        risk_fig,
                        f"{output_dir}/risk_analysis",
                        'html'
                    )
            
            # 6. Correlation heatmap
            if not self.market_data.empty and len(self.market_data['symbol'].unique()) > 1:
                logger.info("🔥 Creating correlation heatmap")
                corr_fig = self.visualizer.create_correlation_heatmap(self.market_data)
                
                if export_charts:
                    self.visualizer.save_chart(
                        corr_fig,
                        f"{output_dir}/correlation_matrix",
                        'html'
                    )
            
            # 7. Executive summary dashboard
            if self.backtest_results and not self.signals_data.empty:
                logger.info("👔 Creating executive summary dashboard")
                signal_summary = self.signal_generator.get_signal_summary(self.signals_data)
                exec_fig = self.visualizer.create_executive_summary_dashboard(
                    self.backtest_results,
                    signal_summary,
                    self.market_data
                )
                
                if export_charts:
                    self.visualizer.save_chart(
                        exec_fig,
                        f"{output_dir}/executive_dashboard",
                        'html'
                    )
            
            # 8. Comprehensive dashboard
            logger.info("🎛️ Creating comprehensive dashboard")
            comprehensive_fig = self.visualizer.create_comprehensive_dashboard(
                self.market_data,
                self.signals_data,
                self.news_data,
                self.backtest_results
            )
            
            if export_charts:
                self.visualizer.save_chart(
                    comprehensive_fig,
                    f"{output_dir}/comprehensive_dashboard",
                    'html'
                )
            
            logger.info("✅ All dashboards created successfully")
            
            if export_charts:
                logger.info(f"📁 Charts exported to: {os.path.abspath(output_dir)}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Dashboard creation failed: {e}")
            return False
    
    def run_full_pipeline(self, symbols: List[str] = None, 
                         export_charts: bool = False) -> bool:
        """
        Run the complete end-to-end pipeline
        
        Args:
            symbols: List of symbols to analyze
            export_charts: Whether to export visualization charts
            
        Returns:
            True if successful
        """
        try:
            logger.info("🚀 Starting FULL PIPELINE execution...")
            start_time = time.time()
            
            # Step 1: Data Ingestion
            if not self.run_data_ingestion(symbols):
                logger.error("❌ Pipeline failed at data ingestion")
                return False
            
            # Step 2: Technical Analysis
            if not self.run_technical_analysis(symbols):
                logger.error("❌ Pipeline failed at technical analysis")
                return False
            
            # Step 3: Signal Generation
            if not self.run_signal_generation():
                logger.error("❌ Pipeline failed at signal generation")
                return False
            
            # Step 4: Backtesting
            if not self.run_backtesting():
                logger.error("❌ Pipeline failed at backtesting")
                return False
            
            # Step 5: Dashboard Creation
            if not self.create_dashboards(export_charts):
                logger.error("❌ Pipeline failed at dashboard creation")
                return False
            
            # Pipeline completed successfully
            end_time = time.time()
            duration = end_time - start_time
            
            logger.info("🎉 FULL PIPELINE COMPLETED SUCCESSFULLY!")
            logger.info(f"⏱️ Total execution time: {duration:.2f} seconds")
            
            # Print summary
            self.print_system_summary()
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Full pipeline failed: {e}")
            return False
    
    def print_system_summary(self):
        """Print comprehensive system summary"""
        logger.info("=" * 60)
        logger.info("📈 FINANCIAL SYSTEM EXECUTION SUMMARY")
        logger.info("=" * 60)
        
        # Data summary
        if not self.market_data.empty:
            logger.info(f"📊 Market Data: {len(self.market_data)} records")
            logger.info(f"📅 Date Range: {self.market_data['data_timestamp'].min()} to {self.market_data['data_timestamp'].max()}")
            logger.info(f"🏢 Symbols: {', '.join(self.market_data['symbol'].unique())}")
        
        if not self.news_data.empty:
            logger.info(f"📰 News Articles: {len(self.news_data)} articles")
        
        if not self.signals_data.empty:
            latest_signals = self.signals_data.groupby('symbol').last()
            signal_counts = latest_signals['signal_direction'].value_counts()
            logger.info(f"🎯 Trading Signals: {len(latest_signals)} total")
            for direction, count in signal_counts.items():
                logger.info(f"   {direction}: {count}")
        
        # Backtest summary
        if self.backtest_results:
            perf = self.backtest_results.get('performance_summary', {})
            risk = self.backtest_results.get('risk_metrics', {})
            
            logger.info("💼 Portfolio Performance:")
            logger.info(f"   Total Return: {perf.get('total_return', 0):.2%}")
            logger.info(f"   Sharpe Ratio: {risk.get('sharpe_ratio', 0):.2f}")
            logger.info(f"   Max Drawdown: {risk.get('max_drawdown', 0):.2%}")
        
        logger.info("=" * 60)
    
    def cleanup(self):
        """Clean up resources"""
        try:
            if self.snowflake_ops:
                self.snowflake_ops.close()
            logger.info("🧹 Resources cleaned up successfully")
        except Exception as e:
            logger.warning(f"⚠️ Cleanup warning: {e}")

def main():
    """Main entry point with command line interface"""
    parser = argparse.ArgumentParser(
        description='Financial Market Data System',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python main.py --mode full --symbols AAPL,GOOGL,MSFT
    python main.py --mode ingest --symbols AAPL --days 7
    python main.py --mode backtest --export-charts
    python main.py --mode dashboard --output-dir results
        """
    )
    
    parser.add_argument(
        '--mode',
        choices=['ingest', 'analyze', 'signals', 'backtest', 'dashboard', 'full'],
        default='full',
        help='Execution mode (default: full)'
    )
    
    parser.add_argument(
        '--symbols',
        type=str,
        help='Comma-separated list of symbols (e.g., AAPL,GOOGL,MSFT)'
    )
    
    parser.add_argument(
        '--days',
        type=int,
        default=30,
        help='Number of days to look back (default: 30)'
    )
    
    parser.add_argument(
        '--export-charts',
        action='store_true',
        help='Export charts to HTML files'
    )
    
    parser.add_argument(
        '--output-dir',
        type=str,
        default='output',
        help='Output directory for charts (default: output)'
    )
    
    parser.add_argument(
        '--no-news',
        action='store_true',
        help='Skip news data ingestion'
    )
    
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose logging'
    )
    
    args = parser.parse_args()
    
    # Configure logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Parse symbols
    symbols = None
    if args.symbols:
        symbols = [s.strip().upper() for s in args.symbols.split(',')]
    
    # Configuration overrides
    config_override = {
        'LOOKBACK_DAYS': args.days
    }
    
    # Initialize system
    system = FinancialSystemOrchestrator(config_override)
    
    try:
        # Initialize components
        if not system.initialize_components():
            logger.error("❌ Failed to initialize system components")
            sys.exit(1)
        
        # Print configuration summary
        system.config.print_config_summary()
        
        # Execute based on mode
        success = False
        
        if args.mode == 'ingest':
            success = system.run_data_ingestion(symbols, not args.no_news)
            
        elif args.mode == 'analyze':
            success = system.run_technical_analysis(symbols)
            
        elif args.mode == 'signals':
            success = (system.run_data_ingestion(symbols, not args.no_news) and
                      system.run_technical_analysis(symbols) and
                      system.run_signal_generation())
            
        elif args.mode == 'backtest':
            success = (system.run_data_ingestion(symbols, not args.no_news) and
                      system.run_technical_analysis(symbols) and
                      system.run_signal_generation() and
                      system.run_backtesting())
            
        elif args.mode == 'dashboard':
            success = system.create_dashboards(args.export_charts, args.output_dir)
            
        elif args.mode == 'full':
            success = system.run_full_pipeline(symbols, args.export_charts)
        
        if success:
            logger.info("🎉 Execution completed successfully!")
            sys.exit(0)
        else:
            logger.error("❌ Execution failed!")
            sys.exit(1)
            
    except KeyboardInterrupt:
        logger.info("⏹️ Execution interrupted by user")
        sys.exit(1)
        
    except Exception as e:
        logger.error(f"❌ Unexpected error: {e}")
        sys.exit(1)
        
    finally:
        system.cleanup()

if __name__ == "__main__":
    main()