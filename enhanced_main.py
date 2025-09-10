#!/usr/bin/env python3
"""
Enhanced Financial Market System - Main Orchestration Script
============================================================
Advanced real-time financial analytics system with explainable AI signals,
distributed Snowpark backtesting, and comprehensive market intelligence.

New Features:
- Real-time data streaming with WebSocket connections
- Signal explainability with event linking and attribution
- Advanced Snowpark-powered backtesting with risk analytics
- Comprehensive performance attribution and risk management
- Interactive dashboards with drill-down capabilities

Usage:
    python enhanced_main.py --mode [real-time|explainable-signals|advanced-backtest|full-enhanced]
    python enhanced_main.py --real-time --symbols AAPL,GOOGL,MSFT
    python enhanced_main.py --explain-signals --backtest-days 90
"""

import argparse
import sys
import os
import time
import logging
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import pandas as pd
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings('ignore')

# Add src to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

# Enhanced imports
from src import (
    Config, 
    DataIngestion, 
    SnowflakeOperations, 
    TechnicalAnalytics, 
    SignalGenerator,
    Backtester, 
    Visualizer
)

# New enhanced modules
from src.real_time_ingestion import RealTimeDataStream, MarketEvent, NewsEvent
from src.signal_explainability import SignalExplainer, SignalExplanation
from src.snowpark_backtesting import SnowparkBacktester, BacktestConfiguration, AdvancedMetrics

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('enhanced_financial_system.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

class EnhancedFinancialSystemOrchestrator:
    """
    Advanced orchestrator with real-time capabilities, explainable AI, and 
    distributed backtesting powered by Snowpark
    """
    
    def __init__(self, config_override: Dict[str, Any] = None):
        """Initialize the enhanced financial system"""
        self.config = Config()
        
        # Apply configuration overrides
        if config_override:
            for key, value in config_override.items():
                if hasattr(self.config, key):
                    setattr(self.config, key, value)
        
        # Initialize core components
        self.data_ingestion = None
        self.snowflake_ops = None
        self.analytics = None
        self.signal_generator = None
        self.backtester = None
        self.visualizer = None
        
        # Initialize enhanced components
        self.real_time_stream = None
        self.signal_explainer = None
        self.snowpark_backtester = None
        
        # Data storage
        self.market_data = pd.DataFrame()
        self.news_data = pd.DataFrame()
        self.signals_data = pd.DataFrame()
        self.backtest_results = {}
        self.signal_explanations = pd.DataFrame()
        
        logger.info("🚀 Enhanced Financial System Orchestrator initialized")
    
    def initialize_components(self) -> bool:
        """Initialize all system components including enhanced features"""
        try:
            logger.info("🔧 Initializing enhanced system components...")
            
            # Validate configuration
            validations = self.config.validate_config()
            missing_configs = [k for k, v in validations.items() if not v]
            
            if missing_configs:
                logger.error(f"❌ Missing configurations: {missing_configs}")
                return False
            
            # Initialize core components
            self.data_ingestion = DataIngestion()
            logger.info("✅ Data ingestion component initialized")
            
            self.snowflake_ops = SnowflakeOperations()
            if not self.snowflake_ops.connect():
                logger.error("❌ Failed to connect to Snowflake")
                return False
            logger.info("✅ Snowflake operations initialized")
            
            self.analytics = TechnicalAnalytics(self.snowflake_ops)
            self.signal_generator = SignalGenerator(self.snowflake_ops)
            self.backtester = Backtester(self.snowflake_ops)
            self.visualizer = Visualizer()
            
            # Initialize enhanced components
            self.real_time_stream = RealTimeDataStream(self.snowflake_ops)
            self.signal_explainer = SignalExplainer(self.snowflake_ops)
            self.snowpark_backtester = SnowparkBacktester(self.snowflake_ops)
            
            logger.info("✅ All enhanced components initialized successfully!")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error initializing components: {e}")
            return False
    
    async def run_real_time_mode(self, symbols: List[str] = None, duration_minutes: int = 60):
        """Run real-time data processing mode"""
        logger.info("🌐 Starting real-time processing mode...")
        
        if symbols is None:
            symbols = self.config.DEFAULT_SYMBOLS
            
        # Set up real-time callbacks
        def on_market_events(events: List[MarketEvent]):
            logger.info(f"📈 Processed {len(events)} market events")
            # Trigger signal generation for affected symbols
            affected_symbols = list(set([event.symbol for event in events]))
            self._trigger_real_time_signal_update(affected_symbols)
        
        def on_news_events(events: List[NewsEvent]):
            logger.info(f"📰 Processed {len(events)} news events")
            # Trigger sentiment analysis and signal updates
            affected_symbols = []
            for event in events:
                affected_symbols.extend(event.symbols)
            self._trigger_real_time_signal_update(list(set(affected_symbols)))
        
        def on_signals_generated(signals: Dict[str, Any]):
            logger.info("🎯 New signals generated - updating dashboards")
            # Update real-time dashboards
            self._update_real_time_dashboards(signals)
        
        # Register callbacks
        self.real_time_stream.add_market_callback(on_market_events)
        self.real_time_stream.add_news_callback(on_news_events)
        self.real_time_stream.add_signal_callback(on_signals_generated)
        
        # Start streaming for specified duration
        logger.info(f"⏱️ Running real-time mode for {duration_minutes} minutes...")
        
        try:
            # Create timeout task
            async def timeout_handler():
                await asyncio.sleep(duration_minutes * 60)
                await self.real_time_stream.stop_streaming()
                
            # Run both streaming and timeout
            await asyncio.gather(
                self.real_time_stream.start_streaming(),
                timeout_handler()
            )
            
        except KeyboardInterrupt:
            logger.info("🛑 Real-time mode interrupted by user")
            await self.real_time_stream.stop_streaming()
        
        logger.info("✅ Real-time processing completed")
    
    def _trigger_real_time_signal_update(self, symbols: List[str]):
        """Trigger incremental signal generation for specific symbols"""
        try:
            # Get recent market data for affected symbols
            recent_data_query = f"""
            SELECT * FROM {self.config.SCHEMAS['bronze']}.{self.config.TABLES['bronze_market_data']}
            WHERE symbol IN ('{"','".join(symbols)}')
            AND ingestion_timestamp >= DATEADD('minute', -30, CURRENT_TIMESTAMP())
            ORDER BY data_timestamp DESC
            """
            
            recent_data = self.snowflake_ops.execute_query(recent_data_query)
            
            if not recent_data.empty:
                # Generate signals for recent data
                new_signals = self.signal_generator.generate_technical_signals(recent_data)
                
                # Generate explanations for new signals
                if not new_signals.empty:
                    explanations = self.signal_explainer.explain_signals_batch(
                        new_signals, recent_data, self.news_data
                    )
                    
                    # Save to Snowflake
                    if not explanations.empty:
                        self.signal_explainer.save_explanations(explanations)
                        
        except Exception as e:
            logger.error(f"❌ Real-time signal update failed: {e}")
    
    def _update_real_time_dashboards(self, signals: Dict[str, Any]):
        """Update real-time dashboards with new signals"""
        try:
            # Create real-time dashboard updates
            # This would integrate with a web dashboard framework
            logger.debug("🎛️ Dashboard update triggered")
            
        except Exception as e:
            logger.error(f"❌ Dashboard update failed: {e}")
    
    def run_explainable_signals_mode(self, symbols: List[str] = None, lookback_days: int = 30) -> bool:
        """Run explainable signals generation mode"""
        logger.info("🔍 Starting explainable signals mode...")
        
        try:
            # Get recent data
            if not self.run_data_ingestion(symbols):
                return False
                
            if not self.run_technical_analysis(symbols):
                return False
                
            if not self.run_signal_generation():
                return False
            
            # Generate comprehensive explanations
            logger.info("📋 Generating signal explanations...")
            
            if not self.signals_data.empty:
                self.signal_explanations = self.signal_explainer.explain_signals_batch(
                    self.signals_data,
                    self.market_data, 
                    self.news_data
                )
                
                # Save explanations
                self.signal_explainer.save_explanations(self.signal_explanations)
                
                # Generate explainability report
                self._generate_explainability_report()
                
                logger.info(f"✅ Generated explanations for {len(self.signal_explanations)} signals")
                return True
            else:
                logger.warning("⚠️ No signals to explain")
                return False
                
        except Exception as e:
            logger.error(f"❌ Explainable signals mode failed: {e}")
            return False
    
    def run_advanced_backtest_mode(self, 
                                 symbols: List[str] = None, 
                                 backtest_days: int = 252,
                                 use_snowpark: bool = True) -> bool:
        """Run advanced backtesting with comprehensive analytics"""
        logger.info("🎯 Starting advanced backtesting mode...")
        
        try:
            # Ensure we have data and signals
            if not self.run_data_ingestion(symbols):
                return False
                
            if not self.run_technical_analysis(symbols):
                return False
                
            if not self.run_signal_generation():
                return False
            
            if self.signals_data.empty or self.market_data.empty:
                logger.error("❌ No data available for backtesting")
                return False
            
            # Configure advanced backtesting
            backtest_config = BacktestConfiguration(
                start_date=datetime.now() - timedelta(days=backtest_days),
                end_date=datetime.now(),
                initial_capital=self.config.BACKTEST_CONFIG['initial_capital'],
                max_position_size=self.config.BACKTEST_CONFIG.get('max_position_size', 0.2),
                transaction_cost=0.001,  # 0.1% transaction cost
                slippage=0.0005,         # 0.05% slippage
                min_trade_size=1000.0,
                max_portfolio_risk=0.15,
                max_drawdown_limit=0.2,
                position_sizing_method='signal_strength',
                rebalance_frequency='daily',
                lookback_window=252,
                use_snowpark_compute=use_snowpark,
                enable_options_trading=False,
                benchmark_symbol='SPY'
            )
            
            # Run advanced backtest
            if use_snowpark:
                logger.info("🚀 Using Snowpark for distributed backtesting...")
                self.backtest_results = self.snowpark_backtester.run_advanced_backtest(
                    self.signals_data, self.market_data, backtest_config
                )
            else:
                logger.info("📊 Using traditional backtesting...")
                self.backtest_results = self.backtester.run_backtest(
                    self.signals_data, self.market_data
                )
            
            # Generate comprehensive report
            self._generate_advanced_backtest_report()
            
            # Clean up temporary tables if using Snowpark
            if use_snowpark:
                self.snowpark_backtester.cleanup_temp_tables()
                
            logger.info("✅ Advanced backtesting completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Advanced backtesting failed: {e}")
            return False
    
    def run_full_enhanced_pipeline(self, 
                                  symbols: List[str] = None,
                                  backtest_days: int = 252,
                                  real_time_duration: int = 30) -> bool:
        """Run the complete enhanced pipeline"""
        logger.info("🚀 Starting FULL ENHANCED PIPELINE...")
        start_time = time.time()
        
        try:
            # Step 1: Traditional pipeline
            if not self.run_data_ingestion(symbols):
                return False
                
            if not self.run_technical_analysis(symbols):
                return False
                
            if not self.run_signal_generation():
                return False
            
            # Step 2: Enhanced explainable signals
            if not self.run_explainable_signals_mode(symbols):
                logger.warning("⚠️ Explainable signals generation had issues")
            
            # Step 3: Advanced backtesting
            if not self.run_advanced_backtest_mode(symbols, backtest_days, use_snowpark=True):
                logger.warning("⚠️ Advanced backtesting had issues")
            
            # Step 4: Create enhanced dashboards
            if not self.create_enhanced_dashboards():
                logger.warning("⚠️ Enhanced dashboard creation had issues")
            
            # Step 5: Brief real-time demonstration
            logger.info(f"🌐 Starting {real_time_duration}-minute real-time demo...")
            try:
                asyncio.run(self.run_real_time_mode(symbols, real_time_duration))
            except Exception as e:
                logger.warning(f"⚠️ Real-time demo had issues: {e}")
            
            # Pipeline completed
            end_time = time.time()
            duration = end_time - start_time
            
            logger.info("🎉 FULL ENHANCED PIPELINE COMPLETED!")
            logger.info(f"⏱️ Total execution time: {duration:.2f} seconds")
            
            self.print_enhanced_system_summary()
            return True
            
        except Exception as e:
            logger.error(f"❌ Enhanced pipeline failed: {e}")
            return False
    
    def _generate_explainability_report(self):
        """Generate comprehensive explainability report"""
        logger.info("📋 Generating explainability report...")
        
        if self.signal_explanations.empty:
            return
            
        report_lines = [
            "=" * 80,
            "SIGNAL EXPLAINABILITY REPORT",
            "=" * 80
        ]
        
        # Summary statistics
        total_signals = len(self.signal_explanations)
        avg_confidence = self.signal_explanations['overall_confidence'].mean()
        high_confidence = len(self.signal_explanations[self.signal_explanations['overall_confidence'] > 0.7])
        
        report_lines.extend([
            f"\n📊 SUMMARY",
            f"Total Signals Analyzed: {total_signals}",
            f"Average Confidence: {avg_confidence:.1%}",
            f"High Confidence Signals (>70%): {high_confidence} ({high_confidence/total_signals:.1%})",
        ])
        
        # Risk analysis
        risk_distribution = self.signal_explanations['risk_level'].value_counts()
        report_lines.extend([
            f"\n⚠️ RISK ANALYSIS",
            f"Low Risk: {risk_distribution.get('LOW', 0)}",
            f"Medium Risk: {risk_distribution.get('MEDIUM', 0)}",
            f"High Risk: {risk_distribution.get('HIGH', 0)}",
        ])
        
        # Top explanations
        top_signals = self.signal_explanations.nlargest(5, 'overall_confidence')
        report_lines.extend([
            f"\n🔍 TOP 5 HIGHEST CONFIDENCE SIGNALS",
            "-" * 50
        ])
        
        for idx, signal in top_signals.iterrows():
            report_lines.append(
                f"{signal['symbol']} - {signal['overall_confidence']:.1%} confidence: "
                f"{signal['explanation_text'][:100]}..."
            )
        
        report_lines.append("=" * 80)
        
        # Log the report
        for line in report_lines:
            logger.info(line)
    
    def _generate_advanced_backtest_report(self):
        """Generate comprehensive advanced backtest report"""
        logger.info("📈 Generating advanced backtest report...")
        
        if not self.backtest_results:
            return
            
        # Extract metrics (handling both traditional and Snowpark results)
        if 'advanced_metrics' in self.backtest_results:
            # Snowpark results
            metrics = self.backtest_results['advanced_metrics']
            config = self.backtest_results['config']
            
            report_lines = [
                "=" * 80,
                "ADVANCED BACKTESTING REPORT (Snowpark-Powered)",
                "=" * 80,
                f"\n🎯 CONFIGURATION",
                f"Period: {config['start_date']} to {config['end_date']}",
                f"Initial Capital: ${config['initial_capital']:,.2f}",
                f"Position Sizing: {config['position_sizing_method']}",
                f"Transaction Cost: {config['transaction_cost']:.3%}",
                f"\n📊 CORE PERFORMANCE",
                f"Total Return: {metrics['total_return']:.2%}",
                f"Annualized Return: {metrics['annualized_return']:.2%}",
                f"Volatility: {metrics['volatility']:.2%}",
                f"Sharpe Ratio: {metrics['sharpe_ratio']:.2f}",
                f"\n⚠️ RISK METRICS",
                f"Max Drawdown: {metrics['max_drawdown']:.2%}",
                f"VaR (95%): {metrics['var_95']:.2%}",
                f"CVaR (95%): {metrics['cvar_95']:.2%}",
                f"Sortino Ratio: {metrics['sortino_ratio']:.2f}",
                f"Calmar Ratio: {metrics['calmar_ratio']:.2f}",
                f"\n💼 TRADING METRICS",
                f"Hit Rate: {metrics['hit_rate']:.1%}",
                f"Profit Factor: {metrics['profit_factor']:.2f}",
                f"Trade Frequency: {metrics['trade_frequency']:.1f} trades/year",
            ]
            
        else:
            # Traditional backtest results
            perf = self.backtest_results.get('performance_summary', {})
            risk = self.backtest_results.get('risk_metrics', {})
            
            report_lines = [
                "=" * 80,
                "BACKTESTING REPORT (Traditional)",
                "=" * 80,
                f"\n📊 PERFORMANCE",
                f"Total Return: {perf.get('total_return', 0):.2%}",
                f"Sharpe Ratio: {risk.get('sharpe_ratio', 0):.2f}",
                f"Max Drawdown: {risk.get('max_drawdown', 0):.2%}",
            ]
        
        report_lines.append("=" * 80)
        
        # Log the report
        for line in report_lines:
            logger.info(line)
    
    def create_enhanced_dashboards(self) -> bool:
        """Create enhanced dashboards with explainability features"""
        logger.info("🎛️ Creating enhanced dashboards...")
        
        try:
            # Create traditional dashboards first
            self.create_dashboards(export_charts=True)
            
            # Create explainability dashboard
            if not self.signal_explanations.empty:
                logger.info("🔍 Creating signal explainability dashboard...")
                explainability_fig = self.visualizer.create_comprehensive_dashboard(
                    self.market_data,
                    self.signals_data,
                    self.news_data,
                    self.backtest_results
                )
                
                self.visualizer.save_chart(
                    explainability_fig,
                    "output/enhanced_explainability_dashboard",
                    'html'
                )
            
            logger.info("✅ Enhanced dashboards created successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Enhanced dashboard creation failed: {e}")
            return False
    
    def print_enhanced_system_summary(self):
        """Print comprehensive enhanced system summary"""
        logger.info("=" * 80)
        logger.info("🚀 ENHANCED FINANCIAL SYSTEM EXECUTION SUMMARY")
        logger.info("=" * 80)
        
        # Data summary
        if not self.market_data.empty:
            logger.info(f"📊 Market Data: {len(self.market_data)} records")
            logger.info(f"🏢 Symbols: {', '.join(self.market_data['symbol'].unique())}")
        
        if not self.news_data.empty:
            logger.info(f"📰 News Articles: {len(self.news_data)} articles")
        
        # Signals summary
        if not self.signals_data.empty:
            latest_signals = self.signals_data.groupby('symbol').last()
            logger.info(f"🎯 Trading Signals: {len(latest_signals)} symbols")
        
        # Explainability summary
        if not self.signal_explanations.empty:
            avg_confidence = self.signal_explanations['overall_confidence'].mean()
            logger.info(f"🔍 Signal Explanations: {len(self.signal_explanations)} with {avg_confidence:.1%} avg confidence")
        
        # Backtest summary
        if self.backtest_results:
            if 'advanced_metrics' in self.backtest_results:
                metrics = self.backtest_results['advanced_metrics']
                logger.info(f"📈 Enhanced Backtest Return: {metrics['total_return']:.2%}")
                logger.info(f"⚠️ Max Drawdown: {metrics['max_drawdown']:.2%}")
            else:
                perf = self.backtest_results.get('performance_summary', {})
                logger.info(f"📈 Backtest Return: {perf.get('total_return', 0):.2%}")
        
        logger.info("=" * 80)
    
    # Include all original methods for compatibility
    def run_data_ingestion(self, symbols: List[str] = None, ingest_news: bool = True) -> bool:
        """Run data ingestion (original method)"""
        # ... (use existing implementation from main.py)
        try:
            logger.info("📡 Starting data ingestion pipeline...")
            
            if symbols is None:
                symbols = self.config.DEFAULT_SYMBOLS
            
            # Fetch stock data
            stock_data = self.data_ingestion.fetch_batch_stock_data(symbols)
            
            if not stock_data.empty:
                success = self.snowflake_ops.write_dataframe(
                    stock_data, 
                    self.config.TABLES['bronze_market_data'], 
                    schema=self.config.SCHEMAS['bronze']
                )
                
                if success:
                    self.market_data = stock_data
                else:
                    return False
            
            # Fetch news data
            if ingest_news:
                news_data = self.data_ingestion.fetch_financial_news_batch(symbols)
                
                if not news_data.empty:
                    success = self.snowflake_ops.write_dataframe(
                        news_data,
                        self.config.TABLES['bronze_news'],
                        schema=self.config.SCHEMAS['bronze']
                    )
                    
                    if success:
                        self.snowflake_ops.process_news_with_cortex()
                        self.news_data = news_data
            
            logger.info("✅ Data ingestion completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Data ingestion failed: {e}")
            return False
    
    def run_technical_analysis(self, symbols: List[str] = None) -> bool:
        """Run technical analysis (original method)"""
        try:
            logger.info("📊 Starting technical analysis...")
            
            if self.market_data.empty:
                query = f"""
                SELECT * FROM {self.config.SCHEMAS['bronze']}.{self.config.TABLES['bronze_market_data']}
                WHERE ingestion_timestamp >= DATEADD('day', -{self.config.LOOKBACK_DAYS}, CURRENT_TIMESTAMP())
                ORDER BY symbol, data_timestamp
                """
                self.market_data = self.snowflake_ops.execute_query(query)
            
            if self.market_data.empty:
                return False
            
            indicators_data = self.analytics.calculate_technical_indicators(self.market_data)
            
            if not indicators_data.empty:
                self.market_data = indicators_data.copy()
                
                db_indicators = self.analytics._prepare_for_database_schema(
                    indicators_data, 'data_timestamp'
                )
                
                self.snowflake_ops.write_dataframe(
                    db_indicators,
                    self.config.TABLES['silver_indicators'],
                    schema=self.config.SCHEMAS['silver']
                )
            
            logger.info("✅ Technical analysis completed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Technical analysis failed: {e}")
            return False
    
    def run_signal_generation(self) -> bool:
        """Run signal generation (original method)"""
        try:
            logger.info("🎯 Starting signal generation...")
            
            technical_signals = self.signal_generator.generate_technical_signals(self.market_data)
            
            if not self.news_data.empty:
                combined_signals = self.signal_generator.generate_sentiment_signals(
                    technical_signals, self.news_data
                )
            else:
                technical_signals['sentiment_signal'] = 0.0
                technical_signals['sentiment_strength'] = 0.0
                combined_signals = technical_signals
            
            final_signals = self.signal_generator.generate_combined_signals(combined_signals)
            
            if not final_signals.empty:
                db_signals = self.signal_generator.prepare_signals_for_database(final_signals)
                
                self.snowflake_ops.write_dataframe(
                    db_signals,
                    self.config.TABLES['gold_signals'],
                    schema=self.config.SCHEMAS['gold']
                )
                
                self.signals_data = final_signals
            
            logger.info("✅ Signal generation completed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Signal generation failed: {e}")
            return False
    
    def create_dashboards(self, export_charts: bool = False, output_dir: str = "output") -> bool:
        """Create dashboards (original method)"""
        try:
            logger.info("📊 Creating dashboards...")
            
            if export_charts:
                os.makedirs(output_dir, exist_ok=True)
            
            # Create comprehensive dashboard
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
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Dashboard creation failed: {e}")
            return False
    
    def cleanup(self):
        """Clean up resources"""
        try:
            if self.snowflake_ops:
                self.snowflake_ops.close()
            if hasattr(self, 'snowpark_backtester') and self.snowpark_backtester:
                self.snowpark_backtester.cleanup_temp_tables()
            logger.info("🧹 Resources cleaned up successfully")
        except Exception as e:
            logger.warning(f"⚠️ Cleanup warning: {e}")

def main():
    """Enhanced main entry point"""
    parser = argparse.ArgumentParser(
        description='Enhanced Financial Market Data System',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Enhanced Examples:
    python enhanced_main.py --mode real-time --symbols AAPL,GOOGL --duration 30
    python enhanced_main.py --mode explainable-signals --symbols AAPL --days 7  
    python enhanced_main.py --mode advanced-backtest --backtest-days 180
    python enhanced_main.py --mode full-enhanced --symbols AAPL,GOOGL,MSFT
        """
    )
    
    # Enhanced mode options
    parser.add_argument(
        '--mode',
        choices=['real-time', 'explainable-signals', 'advanced-backtest', 'full-enhanced', 
                'ingest', 'analyze', 'signals', 'backtest', 'dashboard', 'full'],
        default='full-enhanced',
        help='Execution mode (default: full-enhanced)'
    )
    
    parser.add_argument('--symbols', type=str, help='Comma-separated list of symbols')
    parser.add_argument('--days', type=int, default=30, help='Number of days to look back')
    parser.add_argument('--backtest-days', type=int, default=252, help='Backtesting period in days')
    parser.add_argument('--duration', type=int, default=60, help='Real-time mode duration in minutes')
    parser.add_argument('--export-charts', action='store_true', help='Export charts to HTML files')
    parser.add_argument('--output-dir', type=str, default='output', help='Output directory for charts')
    parser.add_argument('--no-news', action='store_true', help='Skip news data ingestion')
    parser.add_argument('--verbose', action='store_true', help='Enable verbose logging')
    parser.add_argument('--use-traditional-backtest', action='store_true', help='Use traditional instead of Snowpark backtesting')
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    symbols = None
    if args.symbols:
        symbols = [s.strip().upper() for s in args.symbols.split(',')]
    
    config_override = {'LOOKBACK_DAYS': args.days}
    
    # Initialize enhanced system
    system = EnhancedFinancialSystemOrchestrator(config_override)
    
    try:
        if not system.initialize_components():
            logger.error("❌ Failed to initialize system components")
            sys.exit(1)
        
        system.config.print_config_summary()
        
        success = False
        
        # Enhanced modes
        if args.mode == 'real-time':
            success = asyncio.run(system.run_real_time_mode(symbols, args.duration)) is not False
            
        elif args.mode == 'explainable-signals':
            success = system.run_explainable_signals_mode(symbols, args.days)
            
        elif args.mode == 'advanced-backtest':
            success = system.run_advanced_backtest_mode(
                symbols, args.backtest_days, not args.use_traditional_backtest
            )
            
        elif args.mode == 'full-enhanced':
            success = system.run_full_enhanced_pipeline(symbols, args.backtest_days, args.duration)
            
        # Original modes (for compatibility)
        elif args.mode == 'ingest':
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
                      system.run_advanced_backtest_mode(symbols, args.backtest_days))
        elif args.mode == 'dashboard':
            success = system.create_dashboards(args.export_charts, args.output_dir)
        elif args.mode == 'full':
            success = system.run_full_enhanced_pipeline(symbols, args.backtest_days, 10)  # 10 min demo
        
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