"""
Snowpark-Enhanced Backtesting Module
===================================
Advanced backtesting framework leveraging Snowpark for distributed computation
and advanced analytics with comprehensive performance metrics and risk analysis.
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any, Union
from dataclasses import dataclass, asdict
import json

# Snowpark imports
from snowflake.snowpark import Session
from snowflake.snowpark.functions import col, lit, when, avg, sum as sum_, count, max as max_, min as min_
from snowflake.snowpark.functions import stddev, var, corr, lag, lead, row_number, rank, dense_rank
from snowflake.snowpark.window import Window
from snowflake.snowpark.types import StructType, StructField, StringType, FloatType, IntegerType, TimestampType

from .config import Config
from .snowflake_ops import SnowflakeOperations

logger = logging.getLogger(__name__)

@dataclass
class BacktestConfiguration:
    """Comprehensive backtesting configuration"""
    start_date: datetime
    end_date: datetime
    initial_capital: float
    max_position_size: float  # as fraction of portfolio
    transaction_cost: float   # as fraction of trade value
    slippage: float          # as fraction of trade value
    min_trade_size: float    # minimum trade size in dollars
    
    # Risk management
    max_portfolio_risk: float      # max portfolio volatility
    max_drawdown_limit: float      # stop trading if exceeded
    position_sizing_method: str    # 'equal_weight', 'risk_parity', 'signal_strength'
    
    # Rebalancing
    rebalance_frequency: str       # 'daily', 'weekly', 'monthly'
    lookback_window: int          # days for rolling calculations
    
    # Advanced features
    use_snowpark_compute: bool     # leverage Snowpark for heavy computation
    enable_options_trading: bool   # include options strategies
    benchmark_symbol: str          # for performance comparison

@dataclass  
class AdvancedMetrics:
    """Advanced backtesting performance metrics"""
    # Core performance
    total_return: float
    annualized_return: float
    volatility: float
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float
    
    # Risk metrics
    max_drawdown: float
    var_95: float              # Value at Risk (95%)
    cvar_95: float             # Conditional VaR (95%)
    skewness: float
    kurtosis: float
    
    # Trading metrics
    hit_rate: float            # Percentage of profitable trades
    profit_factor: float       # Gross profit / Gross loss
    avg_trade_return: float
    trade_frequency: float     # Trades per year
    
    # Risk-adjusted metrics
    information_ratio: float   # vs benchmark
    treynor_ratio: float
    jensen_alpha: float
    beta: float
    
    # Advanced analytics
    rolling_sharpe: List[float]
    underwater_curve: List[float]
    monthly_returns: List[float]

class SnowparkBacktester:
    """
    Advanced backtesting engine using Snowpark for distributed computation
    """
    
    def __init__(self, snowflake_ops: SnowflakeOperations):
        self.config = Config()
        self.sf_ops = snowflake_ops
        self.session = snowflake_ops.snowpark_session
        
        # Default configuration
        self.backtest_config = BacktestConfiguration(
            start_date=datetime.now() - timedelta(days=365),
            end_date=datetime.now(),
            initial_capital=100000.0,
            max_position_size=0.2,
            transaction_cost=0.001,
            slippage=0.0005,
            min_trade_size=1000.0,
            max_portfolio_risk=0.15,
            max_drawdown_limit=0.2,
            position_sizing_method='signal_strength',
            rebalance_frequency='daily',
            lookback_window=252,
            use_snowpark_compute=True,
            enable_options_trading=False,
            benchmark_symbol='SPY'
        )
        
    def run_advanced_backtest(self, 
                            signals_df: pd.DataFrame,
                            market_data_df: pd.DataFrame,
                            config: Optional[BacktestConfiguration] = None) -> Dict[str, Any]:
        """
        Run comprehensive backtest using Snowpark for heavy computations
        """
        if config:
            self.backtest_config = config
            
        logger.info("🚀 Starting advanced Snowpark backtesting...")
        logger.info(f"📅 Period: {self.backtest_config.start_date.date()} to {self.backtest_config.end_date.date()}")
        logger.info(f"💰 Initial capital: ${self.backtest_config.initial_capital:,.2f}")
        
        try:
            # Step 1: Prepare data in Snowflake
            self._prepare_backtest_data(signals_df, market_data_df)
            
            # Step 2: Generate trading decisions using Snowpark
            trading_decisions = self._generate_trading_decisions_snowpark()
            
            # Step 3: Execute trades and calculate portfolio performance
            portfolio_performance = self._calculate_portfolio_performance_snowpark(trading_decisions)
            
            # Step 4: Calculate advanced metrics
            advanced_metrics = self._calculate_advanced_metrics(portfolio_performance)
            
            # Step 5: Risk analysis and attribution
            risk_analysis = self._perform_risk_analysis(portfolio_performance)
            
            # Step 6: Benchmark comparison
            benchmark_analysis = self._benchmark_analysis(portfolio_performance)
            
            # Compile comprehensive results
            results = {
                'config': asdict(self.backtest_config),
                'portfolio_performance': portfolio_performance,
                'advanced_metrics': asdict(advanced_metrics),
                'risk_analysis': risk_analysis,
                'benchmark_analysis': benchmark_analysis,
                'execution_summary': self._generate_execution_summary(portfolio_performance),
                'trade_analysis': self._analyze_individual_trades(trading_decisions),
                'attribution_analysis': self._perform_attribution_analysis(portfolio_performance)
            }
            
            logger.info("✅ Advanced backtesting completed successfully")
            return results
            
        except Exception as e:
            logger.error(f"❌ Advanced backtesting failed: {e}")
            raise
            
    def _prepare_backtest_data(self, signals_df: pd.DataFrame, market_data_df: pd.DataFrame):
        """Prepare and optimize data in Snowflake for backtesting"""
        logger.info("📊 Preparing backtest data in Snowflake...")
        
        # Create temporary tables for backtesting
        signals_table = f"{self.config.SCHEMAS['gold']}.TEMP_BACKTEST_SIGNALS"
        market_table = f"{self.config.SCHEMAS['gold']}.TEMP_BACKTEST_MARKET_DATA"
        
        # Upload data to Snowflake
        self.sf_ops.write_dataframe(signals_df, "TEMP_BACKTEST_SIGNALS", schema=self.config.SCHEMAS['gold'])
        self.sf_ops.write_dataframe(market_data_df, "TEMP_BACKTEST_MARKET_DATA", schema=self.config.SCHEMAS['gold'])
        
        # Create optimized view with all required calculations
        optimization_query = f"""
        CREATE OR REPLACE VIEW {self.config.SCHEMAS['gold']}.BACKTEST_DATA AS
        WITH market_enhanced AS (
            SELECT 
                symbol,
                data_timestamp,
                open_price,
                high_price,
                low_price,
                close_price,
                volume,
                -- Price returns
                (close_price / LAG(close_price) OVER (PARTITION BY symbol ORDER BY data_timestamp) - 1) as return_1d,
                -- Volatility (20-day rolling)
                STDDEV(LN(close_price / LAG(close_price) OVER (PARTITION BY symbol ORDER BY data_timestamp))) 
                    OVER (PARTITION BY symbol ORDER BY data_timestamp ROWS BETWEEN 19 PRECEDING AND CURRENT ROW) * SQRT(252) as volatility_20d,
                -- Average volume (20-day rolling)
                AVG(volume) OVER (PARTITION BY symbol ORDER BY data_timestamp ROWS BETWEEN 19 PRECEDING AND CURRENT ROW) as avg_volume_20d,
                -- Price momentum (20-day)
                (close_price / LAG(close_price, 20) OVER (PARTITION BY symbol ORDER BY data_timestamp) - 1) as momentum_20d
            FROM {market_table}
        ),
        signals_enhanced AS (
            SELECT 
                symbol,
                data_timestamp,
                signal_direction,
                signal_strength,
                -- Signal persistence (how long signal has been active)
                ROW_NUMBER() OVER (PARTITION BY symbol, signal_direction ORDER BY data_timestamp) as signal_persistence,
                -- Signal change detection
                CASE 
                    WHEN LAG(signal_direction) OVER (PARTITION BY symbol ORDER BY data_timestamp) != signal_direction 
                    THEN 1 ELSE 0 
                END as signal_change
            FROM {signals_table}
        )
        SELECT 
            m.*,
            s.signal_direction,
            s.signal_strength,
            s.signal_persistence,
            s.signal_change
        FROM market_enhanced m
        LEFT JOIN signals_enhanced s ON m.symbol = s.symbol AND m.data_timestamp = s.data_timestamp
        WHERE m.data_timestamp BETWEEN '{self.backtest_config.start_date}' AND '{self.backtest_config.end_date}'
        """
        
        self.session.sql(optimization_query).collect()
        logger.info("✅ Backtest data prepared and optimized")
        
    def _generate_trading_decisions_snowpark(self) -> pd.DataFrame:
        """Generate trading decisions using Snowpark distributed computation"""
        logger.info("🎯 Generating trading decisions using Snowpark...")
        
        # Position sizing based on configuration
        if self.backtest_config.position_sizing_method == 'equal_weight':
            position_size_logic = "0.2"  # Equal 20% allocation
        elif self.backtest_config.position_sizing_method == 'signal_strength':
            position_size_logic = f"LEAST(signal_strength * {self.backtest_config.max_position_size}, {self.backtest_config.max_position_size})"
        else:  # risk_parity
            position_size_logic = f"{self.backtest_config.max_position_size} / GREATEST(volatility_20d, 0.1)"
            
        trading_query = f"""
        WITH position_sizing AS (
            SELECT *,
                CASE 
                    WHEN signal_direction > 0.1 AND signal_change = 1 
                    THEN {position_size_logic}
                    WHEN signal_direction < -0.1 AND signal_change = 1 
                    THEN -{position_size_logic}
                    ELSE 0
                END as target_position_size,
                
                -- Calculate transaction costs
                CASE 
                    WHEN signal_change = 1 
                    THEN ABS({position_size_logic}) * {self.backtest_config.transaction_cost}
                    ELSE 0
                END as transaction_cost
                
            FROM {self.config.SCHEMAS['gold']}.BACKTEST_DATA
        ),
        
        trade_decisions AS (
            SELECT *,
                -- Actual trade size considering minimum trade size
                CASE 
                    WHEN ABS(target_position_size * {self.backtest_config.initial_capital}) >= {self.backtest_config.min_trade_size}
                    THEN target_position_size
                    ELSE 0
                END as actual_position_size,
                
                -- Entry/exit prices with slippage
                CASE 
                    WHEN target_position_size > 0 
                    THEN close_price * (1 + {self.backtest_config.slippage})
                    WHEN target_position_size < 0 
                    THEN close_price * (1 - {self.backtest_config.slippage})
                    ELSE close_price
                END as execution_price
                
            FROM position_sizing
        )
        
        SELECT * FROM trade_decisions
        ORDER BY data_timestamp, symbol
        """
        
        trading_decisions_snowpark = self.session.sql(trading_query)
        trading_decisions_df = trading_decisions_snowpark.to_pandas()
        
        logger.info(f"✅ Generated {len(trading_decisions_df)} trading decisions")
        return trading_decisions_df
        
    def _calculate_portfolio_performance_snowpark(self, trading_decisions_df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate portfolio performance using Snowpark aggregations"""
        logger.info("💼 Calculating portfolio performance using Snowpark...")
        
        # Upload trading decisions back to Snowflake for complex aggregations
        self.sf_ops.write_dataframe(trading_decisions_df, "TEMP_TRADING_DECISIONS", schema=self.config.SCHEMAS['gold'])
        
        # Portfolio performance calculation query
        performance_query = f"""
        WITH daily_positions AS (
            SELECT 
                data_timestamp,
                symbol,
                actual_position_size,
                execution_price,
                return_1d,
                transaction_cost,
                -- Calculate position value
                actual_position_size * {self.backtest_config.initial_capital} as position_value,
                -- Calculate daily P&L
                actual_position_size * {self.backtest_config.initial_capital} * return_1d as daily_pnl,
                LAG(actual_position_size) OVER (PARTITION BY symbol ORDER BY data_timestamp) as prev_position_size
            FROM {self.config.SCHEMAS['gold']}.TEMP_TRADING_DECISIONS
        ),
        
        portfolio_daily AS (
            SELECT 
                data_timestamp,
                -- Portfolio-level aggregations
                SUM(position_value) as total_position_value,
                SUM(daily_pnl) as daily_portfolio_pnl,
                SUM(transaction_cost * {self.backtest_config.initial_capital}) as daily_transaction_costs,
                COUNT(DISTINCT symbol) as num_positions,
                
                -- Risk metrics
                STDDEV(daily_pnl) as daily_portfolio_volatility,
                MIN(daily_pnl) as worst_daily_loss,
                MAX(daily_pnl) as best_daily_gain
                
            FROM daily_positions
            GROUP BY data_timestamp
        ),
        
        portfolio_cumulative AS (
            SELECT *,
                -- Calculate cumulative portfolio value
                {self.backtest_config.initial_capital} + 
                SUM(daily_portfolio_pnl - daily_transaction_costs) 
                OVER (ORDER BY data_timestamp ROWS UNBOUNDED PRECEDING) as portfolio_value,
                
                -- Calculate drawdown
                MAX({self.backtest_config.initial_capital} + 
                    SUM(daily_portfolio_pnl - daily_transaction_costs) 
                    OVER (ORDER BY data_timestamp ROWS UNBOUNDED PRECEDING))
                OVER (ORDER BY data_timestamp ROWS UNBOUNDED PRECEDING) as peak_value
                
            FROM portfolio_daily
        )
        
        SELECT *,
            (portfolio_value - peak_value) / peak_value as drawdown,
            portfolio_value / {self.backtest_config.initial_capital} - 1 as total_return
        FROM portfolio_cumulative
        ORDER BY data_timestamp
        """
        
        portfolio_performance_snowpark = self.session.sql(performance_query)
        portfolio_df = portfolio_performance_snowpark.to_pandas()
        
        # Calculate summary statistics
        final_value = portfolio_df['portfolio_value'].iloc[-1]
        total_return = (final_value / self.backtest_config.initial_capital) - 1
        max_drawdown = portfolio_df['drawdown'].min()
        
        # Calculate Sharpe ratio
        daily_returns = portfolio_df['daily_portfolio_pnl'] / self.backtest_config.initial_capital
        sharpe_ratio = (daily_returns.mean() * 252) / (daily_returns.std() * np.sqrt(252)) if daily_returns.std() > 0 else 0
        
        performance_summary = {
            'timeline': portfolio_df.to_dict('records'),
            'final_value': final_value,
            'total_return': total_return,
            'max_drawdown': max_drawdown,
            'sharpe_ratio': sharpe_ratio,
            'total_trades': len(trading_decisions_df[trading_decisions_df['actual_position_size'] != 0]),
            'avg_positions': portfolio_df['num_positions'].mean(),
            'total_transaction_costs': portfolio_df['daily_transaction_costs'].sum()
        }
        
        logger.info(f"✅ Portfolio performance calculated - Final return: {total_return:.2%}")
        return performance_summary
        
    def _calculate_advanced_metrics(self, portfolio_performance: Dict[str, Any]) -> AdvancedMetrics:
        """Calculate comprehensive performance metrics"""
        logger.info("📈 Calculating advanced performance metrics...")
        
        timeline_df = pd.DataFrame(portfolio_performance['timeline'])
        
        # Daily returns
        daily_returns = timeline_df['daily_portfolio_pnl'] / self.backtest_config.initial_capital
        
        # Core performance metrics
        total_return = portfolio_performance['total_return']
        days = len(timeline_df)
        annualized_return = (1 + total_return) ** (252/days) - 1
        volatility = daily_returns.std() * np.sqrt(252)
        
        # Risk-adjusted metrics
        sharpe_ratio = portfolio_performance['sharpe_ratio']
        negative_returns = daily_returns[daily_returns < 0]
        sortino_ratio = (daily_returns.mean() * 252) / (negative_returns.std() * np.sqrt(252)) if len(negative_returns) > 0 else 0
        calmar_ratio = annualized_return / abs(portfolio_performance['max_drawdown']) if portfolio_performance['max_drawdown'] != 0 else 0
        
        # Risk metrics
        var_95 = daily_returns.quantile(0.05)
        cvar_95 = daily_returns[daily_returns <= var_95].mean()
        skewness = daily_returns.skew()
        kurtosis = daily_returns.kurtosis()
        
        # Trading metrics
        total_trades = portfolio_performance['total_trades']
        hit_rate = len(daily_returns[daily_returns > 0]) / len(daily_returns) if len(daily_returns) > 0 else 0
        
        profit_days = daily_returns[daily_returns > 0].sum()
        loss_days = abs(daily_returns[daily_returns < 0].sum())
        profit_factor = profit_days / loss_days if loss_days > 0 else np.inf
        
        avg_trade_return = daily_returns.mean()
        trade_frequency = total_trades / (days / 252) if days > 0 else 0
        
        # Advanced analytics
        rolling_window = min(60, len(daily_returns) // 4)  # 60-day rolling or 1/4 of period
        if rolling_window > 30:
            rolling_sharpe = daily_returns.rolling(rolling_window).apply(
                lambda x: (x.mean() * 252) / (x.std() * np.sqrt(252)) if x.std() > 0 else 0
            ).dropna().tolist()
        else:
            rolling_sharpe = []
            
        underwater_curve = timeline_df['drawdown'].tolist()
        
        # Monthly returns
        timeline_df['date'] = pd.to_datetime(timeline_df['data_timestamp'])
        monthly_returns = timeline_df.set_index('date')['daily_portfolio_pnl'].resample('M').sum().tolist()
        
        return AdvancedMetrics(
            total_return=total_return,
            annualized_return=annualized_return,
            volatility=volatility,
            sharpe_ratio=sharpe_ratio,
            sortino_ratio=sortino_ratio,
            calmar_ratio=calmar_ratio,
            max_drawdown=portfolio_performance['max_drawdown'],
            var_95=var_95,
            cvar_95=cvar_95,
            skewness=skewness,
            kurtosis=kurtosis,
            hit_rate=hit_rate,
            profit_factor=profit_factor,
            avg_trade_return=avg_trade_return,
            trade_frequency=trade_frequency,
            information_ratio=0.0,  # Requires benchmark
            treynor_ratio=0.0,     # Requires benchmark
            jensen_alpha=0.0,      # Requires benchmark
            beta=0.0,              # Requires benchmark
            rolling_sharpe=rolling_sharpe,
            underwater_curve=underwater_curve,
            monthly_returns=monthly_returns
        )
        
    def _perform_risk_analysis(self, portfolio_performance: Dict[str, Any]) -> Dict[str, Any]:
        """Perform comprehensive risk analysis"""
        logger.info("⚠️ Performing risk analysis...")
        
        timeline_df = pd.DataFrame(portfolio_performance['timeline'])
        daily_returns = timeline_df['daily_portfolio_pnl'] / self.backtest_config.initial_capital
        
        risk_analysis = {
            'risk_metrics': {
                'portfolio_volatility': daily_returns.std() * np.sqrt(252),
                'max_daily_loss': daily_returns.min(),
                'max_daily_gain': daily_returns.max(),
                'downside_deviation': daily_returns[daily_returns < 0].std() * np.sqrt(252),
                'up_capture': len(daily_returns[daily_returns > 0]) / len(daily_returns),
                'down_capture': len(daily_returns[daily_returns < 0]) / len(daily_returns)
            },
            'concentration_risk': {
                'avg_positions': portfolio_performance.get('avg_positions', 0),
                'max_single_position': self.backtest_config.max_position_size,
                'diversification_ratio': 1.0 / max(portfolio_performance.get('avg_positions', 1), 1)
            },
            'liquidity_risk': {
                'avg_trade_size': self.backtest_config.initial_capital * self.backtest_config.max_position_size,
                'min_trade_size': self.backtest_config.min_trade_size,
                'transaction_cost_impact': portfolio_performance.get('total_transaction_costs', 0) / self.backtest_config.initial_capital
            }
        }
        
        return risk_analysis
        
    def _benchmark_analysis(self, portfolio_performance: Dict[str, Any]) -> Dict[str, Any]:
        """Compare performance against benchmark"""
        logger.info("📊 Performing benchmark analysis...")
        
        # This would fetch benchmark data and compare
        # For now, return placeholder analysis
        benchmark_analysis = {
            'benchmark_symbol': self.backtest_config.benchmark_symbol,
            'portfolio_return': portfolio_performance['total_return'],
            'benchmark_return': 0.08,  # Placeholder
            'active_return': portfolio_performance['total_return'] - 0.08,
            'information_ratio': 0.0,  # Would calculate with actual benchmark data
            'tracking_error': 0.0,
            'beta': 1.0,
            'alpha': 0.0
        }
        
        return benchmark_analysis
        
    def _generate_execution_summary(self, portfolio_performance: Dict[str, Any]) -> Dict[str, Any]:
        """Generate execution summary"""
        return {
            'backtest_period': f"{self.backtest_config.start_date.date()} to {self.backtest_config.end_date.date()}",
            'initial_capital': self.backtest_config.initial_capital,
            'final_value': portfolio_performance['final_value'],
            'total_return': f"{portfolio_performance['total_return']:.2%}",
            'max_drawdown': f"{portfolio_performance['max_drawdown']:.2%}",
            'sharpe_ratio': f"{portfolio_performance['sharpe_ratio']:.2f}",
            'total_trades': portfolio_performance['total_trades'],
            'transaction_costs': f"${portfolio_performance.get('total_transaction_costs', 0):,.2f}"
        }
        
    def _analyze_individual_trades(self, trading_decisions_df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze individual trade performance"""
        trades = trading_decisions_df[trading_decisions_df['actual_position_size'] != 0]
        
        return {
            'total_trades': len(trades),
            'long_trades': len(trades[trades['actual_position_size'] > 0]),
            'short_trades': len(trades[trades['actual_position_size'] < 0]),
            'avg_position_size': trades['actual_position_size'].abs().mean(),
            'symbols_traded': trades['symbol'].nunique(),
            'most_traded_symbol': trades['symbol'].value_counts().index[0] if len(trades) > 0 else None
        }
        
    def _perform_attribution_analysis(self, portfolio_performance: Dict[str, Any]) -> Dict[str, Any]:
        """Perform return attribution analysis"""
        return {
            'sector_attribution': {},  # Would break down by sectors
            'signal_attribution': {},  # Performance by signal type
            'timing_attribution': {},  # Performance by entry/exit timing
            'security_selection': {}   # Individual stock contribution
        }
        
    def cleanup_temp_tables(self):
        """Clean up temporary tables created during backtesting"""
        temp_tables = [
            "TEMP_BACKTEST_SIGNALS",
            "TEMP_BACKTEST_MARKET_DATA", 
            "TEMP_TRADING_DECISIONS",
            "BACKTEST_DATA"
        ]
        
        for table in temp_tables:
            try:
                self.session.sql(f"DROP TABLE IF EXISTS {self.config.SCHEMAS['gold']}.{table}").collect()
                self.session.sql(f"DROP VIEW IF EXISTS {self.config.SCHEMAS['gold']}.{table}").collect()
            except:
                pass  # Ignore errors if tables don't exist