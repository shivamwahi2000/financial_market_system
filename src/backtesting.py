"""
Backtesting Module
=================
Comprehensive backtesting framework for trading strategies
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any, Union
from .config import Config
from .snowflake_ops import SnowflakeOperations

# Set up logging
logging.basicConfig(level=getattr(logging, Config.LOG_LEVEL), format=Config.LOG_FORMAT)
logger = logging.getLogger(__name__)

class Backtester:
    """
    Advanced backtesting framework for trading strategies
    """
    
    def __init__(self, snowflake_ops: Optional[SnowflakeOperations] = None):
        self.config = Config()
        self.sf_ops = snowflake_ops
        
        # Backtesting state
        self.portfolio = {}
        self.trades = []
        self.portfolio_history = []
        self.cash = self.config.BACKTEST_CONFIG['initial_capital']
        self.initial_capital = self.config.BACKTEST_CONFIG['initial_capital']
        
    def run_backtest(self, signals_df: pd.DataFrame, 
                     price_data: pd.DataFrame,
                     start_date: Optional[str] = None,
                     end_date: Optional[str] = None) -> Dict[str, Any]:
        """
        Run comprehensive backtest on signals
        
        Args:
            signals_df: DataFrame with trading signals
            price_data: DataFrame with price data for execution
            start_date: Start date for backtest (YYYY-MM-DD)
            end_date: End date for backtest (YYYY-MM-DD)
            
        Returns:
            Comprehensive backtest results
        """
        logger.info("🔄 Starting comprehensive backtest")
        
        # Reset state
        self._reset_backtest_state()
        
        # Prepare data
        backtest_data = self._prepare_backtest_data(signals_df, price_data, start_date, end_date)
        
        if backtest_data.empty:
            logger.error("❌ No data available for backtesting")
            return {}
        
        # Sort by timestamp
        backtest_data = backtest_data.sort_values(['data_timestamp', 'symbol']).reset_index(drop=True)
        
        logger.info(f"📊 Backtesting on {len(backtest_data)} data points")
        logger.info(f"📅 Date range: {backtest_data['data_timestamp'].min()} to {backtest_data['data_timestamp'].max()}")
        logger.info(f"💰 Initial capital: ${self.initial_capital:,.2f}")
        
        # Run simulation
        self._run_simulation(backtest_data)
        
        # Calculate performance metrics
        results = self._calculate_performance_metrics(backtest_data)
        
        # Calculate benchmark comparison
        results['benchmark_comparison'] = self._calculate_benchmark_comparison(backtest_data)
        
        # Risk analysis
        results['risk_analysis'] = self._calculate_risk_metrics()
        
        # Trade analysis
        results['trade_analysis'] = self._analyze_trades()
        
        logger.info("✅ Backtest completed successfully")
        return results
    
    def _reset_backtest_state(self):
        """Reset backtesting state for new run"""
        self.portfolio = {}
        self.trades = []
        self.portfolio_history = []
        self.cash = self.initial_capital
    
    def _prepare_backtest_data(self, signals_df: pd.DataFrame, 
                              price_data: pd.DataFrame,
                              start_date: Optional[str] = None,
                              end_date: Optional[str] = None) -> pd.DataFrame:
        """Prepare and merge data for backtesting"""
        
        # Check required columns exist
        required_price_cols = ['symbol', 'data_timestamp', 'close_price', 'volume']
        missing_cols = [col for col in required_price_cols if col not in price_data.columns]
        
        if missing_cols:
            logger.error(f"❌ Missing required price columns: {missing_cols}")
            logger.error(f"Available columns: {list(price_data.columns)}")
            return pd.DataFrame()
        
        # Select available columns (high_price and low_price are optional)
        price_cols = ['symbol', 'data_timestamp', 'close_price', 'volume']
        if 'high_price' in price_data.columns:
            price_cols.append('high_price')
        if 'low_price' in price_data.columns:
            price_cols.append('low_price')
            
        logger.info(f"📊 Using price columns: {price_cols}")
        
        # Merge signals with price data
        merged_data = pd.merge(
            signals_df,
            price_data[price_cols],
            on=['symbol', 'data_timestamp'],
            how='inner'
        )
        
        # Filter by date range if specified
        if start_date:
            merged_data = merged_data[merged_data['data_timestamp'] >= start_date]
        
        if end_date:
            merged_data = merged_data[merged_data['data_timestamp'] <= end_date]
        
        # Add required columns for backtesting
        merged_data['executed_trade'] = False
        merged_data['trade_price'] = merged_data['close_price']
        merged_data['trade_size'] = 0
        merged_data['portfolio_value'] = 0.0
        
        return merged_data
    
    def _run_simulation(self, backtest_data: pd.DataFrame):
        """Run the main simulation loop"""
        
        for timestamp in backtest_data['data_timestamp'].unique():
            timestamp_data = backtest_data[backtest_data['data_timestamp'] == timestamp]
            
            # Process trades for this timestamp
            self._process_timestamp(timestamp, timestamp_data)
            
            # Record portfolio state
            self._record_portfolio_state(timestamp, timestamp_data)
    
    def _process_timestamp(self, timestamp: pd.Timestamp, data: pd.DataFrame):
        """Process all signals for a given timestamp"""
        
        for _, row in data.iterrows():
            symbol = row['symbol']
            signal_direction = row.get('signal_direction', 'HOLD')
            signal_strength = row.get('combined_signal', 0)
            confidence = row.get('combined_confidence', 0)
            price = row['close_price']
            
            # Skip if no clear signal
            if signal_direction == 'HOLD' or confidence < 0.3:
                continue
            
            # Execute trades based on signals
            if signal_direction in ['BUY', 'STRONG_BUY']:
                self._execute_buy_order(symbol, price, signal_strength, confidence, timestamp)
            elif signal_direction in ['SELL', 'STRONG_SELL']:
                self._execute_sell_order(symbol, price, signal_strength, confidence, timestamp)
            
            # Check stop losses and take profits
            self._check_stop_loss_take_profit(symbol, price, timestamp)
    
    def _execute_buy_order(self, symbol: str, price: float, signal_strength: float, 
                          confidence: float, timestamp: pd.Timestamp):
        """Execute a buy order"""
        
        # Calculate position size based on confidence and available cash
        max_position_value = self.cash * self.config.BACKTEST_CONFIG['max_position_size']
        
        # Adjust size based on confidence
        position_value = max_position_value * confidence
        
        # Account for commission
        commission_rate = self.config.BACKTEST_CONFIG['commission_rate']
        shares = int((position_value * (1 - commission_rate)) / price)
        
        if shares <= 0 or shares * price > self.cash:
            return  # Insufficient funds
        
        # Calculate actual cost
        gross_cost = shares * price
        commission = gross_cost * commission_rate
        slippage = gross_cost * (self.config.BACKTEST_CONFIG['slippage_bps'] / 10000)
        total_cost = gross_cost + commission + slippage
        
        # Execute trade
        if total_cost <= self.cash:
            self.cash -= total_cost
            
            if symbol in self.portfolio:
                # Add to existing position
                old_shares = self.portfolio[symbol]['shares']
                old_avg_price = self.portfolio[symbol]['avg_price']
                
                new_shares = old_shares + shares
                new_avg_price = ((old_shares * old_avg_price) + gross_cost) / new_shares
                
                self.portfolio[symbol]['shares'] = new_shares
                self.portfolio[symbol]['avg_price'] = new_avg_price
            else:
                # New position
                self.portfolio[symbol] = {
                    'shares': shares,
                    'avg_price': price,
                    'entry_date': timestamp,
                    'stop_loss': price * (1 + self._get_stop_loss_pct(signal_strength)),
                    'take_profit': price * (1 + self._get_take_profit_pct(signal_strength))
                }
            
            # Record trade
            self._record_trade('BUY', symbol, shares, price, commission, slippage, timestamp, signal_strength)
    
    def _execute_sell_order(self, symbol: str, price: float, signal_strength: float,
                           confidence: float, timestamp: pd.Timestamp):
        """Execute a sell order"""
        
        if symbol not in self.portfolio or self.portfolio[symbol]['shares'] <= 0:
            return  # No position to sell
        
        shares = self.portfolio[symbol]['shares']
        avg_price = self.portfolio[symbol]['avg_price']
        
        # Calculate proceeds
        gross_proceeds = shares * price
        commission_rate = self.config.BACKTEST_CONFIG['commission_rate']
        commission = gross_proceeds * commission_rate
        slippage = gross_proceeds * (self.config.BACKTEST_CONFIG['slippage_bps'] / 10000)
        net_proceeds = gross_proceeds - commission - slippage
        
        # Execute trade
        self.cash += net_proceeds
        
        # Calculate P&L
        total_cost = shares * avg_price
        pnl = net_proceeds - total_cost
        
        # Remove from portfolio
        del self.portfolio[symbol]
        
        # Record trade
        self._record_trade('SELL', symbol, shares, price, commission, slippage, timestamp, signal_strength, pnl)
    
    def _check_stop_loss_take_profit(self, symbol: str, current_price: float, timestamp: pd.Timestamp):
        """Check and execute stop loss or take profit orders"""
        
        if symbol not in self.portfolio:
            return
        
        position = self.portfolio[symbol]
        
        # Check stop loss
        if current_price <= position['stop_loss']:
            self._execute_sell_order(symbol, current_price, -1.0, 1.0, timestamp)
            logger.debug(f"🛑 Stop loss triggered for {symbol} at ${current_price:.2f}")
        
        # Check take profit
        elif current_price >= position['take_profit']:
            self._execute_sell_order(symbol, current_price, 1.0, 1.0, timestamp)
            logger.debug(f"🎯 Take profit triggered for {symbol} at ${current_price:.2f}")
    
    def _get_stop_loss_pct(self, signal_strength: float) -> float:
        """Get stop loss percentage based on signal strength"""
        base_stop_loss = -0.05  # 5% base stop loss
        # Tighter stops for weaker signals
        return base_stop_loss * (1 + (1 - abs(signal_strength)))
    
    def _get_take_profit_pct(self, signal_strength: float) -> float:
        """Get take profit percentage based on signal strength"""
        base_take_profit = 0.10  # 10% base take profit
        # Higher targets for stronger signals
        return base_take_profit * (1 + abs(signal_strength))
    
    def _record_trade(self, action: str, symbol: str, shares: int, price: float,
                     commission: float, slippage: float, timestamp: pd.Timestamp,
                     signal_strength: float, pnl: float = 0.0):
        """Record trade details"""
        
        trade = {
            'trade_id': f"{action}_{symbol}_{timestamp.strftime('%Y%m%d_%H%M%S')}",
            'timestamp': timestamp,
            'action': action,
            'symbol': symbol,
            'shares': shares,
            'price': price,
            'gross_amount': shares * price,
            'commission': commission,
            'slippage': slippage,
            'net_amount': shares * price - commission - slippage if action == 'BUY' else shares * price - commission - slippage,
            'signal_strength': signal_strength,
            'pnl': pnl,
            'cash_after': self.cash
        }
        
        self.trades.append(trade)
    
    def _record_portfolio_state(self, timestamp: pd.Timestamp, data: pd.DataFrame):
        """Record portfolio state at timestamp"""
        
        # Calculate portfolio value
        portfolio_value = self.cash
        positions = {}
        
        for symbol, position in self.portfolio.items():
            # Get current price for this symbol
            symbol_data = data[data['symbol'] == symbol]
            if not symbol_data.empty:
                current_price = symbol_data.iloc[0]['close_price']
                position_value = position['shares'] * current_price
                portfolio_value += position_value
                
                positions[symbol] = {
                    'shares': position['shares'],
                    'avg_price': position['avg_price'],
                    'current_price': current_price,
                    'market_value': position_value,
                    'unrealized_pnl': position_value - (position['shares'] * position['avg_price'])
                }
        
        state = {
            'timestamp': timestamp,
            'cash': self.cash,
            'portfolio_value': portfolio_value,
            'total_return': (portfolio_value / self.initial_capital) - 1,
            'positions': positions,
            'num_positions': len(positions)
        }
        
        self.portfolio_history.append(state)
    
    def _calculate_performance_metrics(self, backtest_data: pd.DataFrame) -> Dict[str, Any]:
        """Calculate comprehensive performance metrics"""
        
        if not self.portfolio_history:
            return {}
        
        # Convert portfolio history to DataFrame
        portfolio_df = pd.DataFrame(self.portfolio_history)
        portfolio_df['daily_return'] = portfolio_df['total_return'].pct_change()
        
        # Basic metrics
        final_value = portfolio_df['portfolio_value'].iloc[-1]
        total_return = (final_value / self.initial_capital) - 1
        
        # Time-based metrics
        start_date = portfolio_df['timestamp'].iloc[0]
        end_date = portfolio_df['timestamp'].iloc[-1]
        days = (end_date - start_date).days
        years = days / 365.25
        
        annualized_return = (final_value / self.initial_capital) ** (1/years) - 1 if years > 0 else 0
        
        # Risk metrics
        daily_returns = portfolio_df['daily_return'].dropna()
        volatility = daily_returns.std() * np.sqrt(252) if len(daily_returns) > 1 else 0
        sharpe_ratio = (annualized_return - 0.02) / volatility if volatility > 0 else 0  # Assuming 2% risk-free rate
        
        # Drawdown calculation
        portfolio_df['cumulative_max'] = portfolio_df['portfolio_value'].cummax()
        portfolio_df['drawdown'] = (portfolio_df['portfolio_value'] / portfolio_df['cumulative_max']) - 1
        max_drawdown = portfolio_df['drawdown'].min()
        
        # Sortino ratio (downside deviation)
        negative_returns = daily_returns[daily_returns < 0]
        downside_deviation = negative_returns.std() * np.sqrt(252) if len(negative_returns) > 1 else 0
        sortino_ratio = (annualized_return - 0.02) / downside_deviation if downside_deviation > 0 else 0
        
        # Calmar ratio
        calmar_ratio = annualized_return / abs(max_drawdown) if max_drawdown < 0 else 0
        
        return {
            'performance_summary': {
                'initial_capital': self.initial_capital,
                'final_value': final_value,
                'total_return': total_return,
                'annualized_return': annualized_return,
                'total_days': days,
                'total_years': years
            },
            'risk_metrics': {
                'volatility': volatility,
                'max_drawdown': max_drawdown,
                'sharpe_ratio': sharpe_ratio,
                'sortino_ratio': sortino_ratio,
                'calmar_ratio': calmar_ratio,
                'downside_deviation': downside_deviation
            },
            'portfolio_timeline': portfolio_df.to_dict('records')
        }
    
    def _calculate_benchmark_comparison(self, backtest_data: pd.DataFrame) -> Dict[str, Any]:
        """Calculate performance vs benchmark"""
        
        benchmark_symbol = self.config.BACKTEST_CONFIG['benchmark_symbol']
        
        # Get benchmark data
        benchmark_data = backtest_data[backtest_data['symbol'] == benchmark_symbol]
        
        if benchmark_data.empty:
            return {'error': f'No benchmark data available for {benchmark_symbol}'}
        
        # Calculate benchmark returns
        benchmark_data = benchmark_data.sort_values('data_timestamp')
        benchmark_start = benchmark_data['close_price'].iloc[0]
        benchmark_end = benchmark_data['close_price'].iloc[-1]
        benchmark_return = (benchmark_end / benchmark_start) - 1
        
        # Portfolio return
        portfolio_return = (self.portfolio_history[-1]['portfolio_value'] / self.initial_capital) - 1
        
        # Active return
        active_return = portfolio_return - benchmark_return
        
        # Calculate correlation and beta
        portfolio_df = pd.DataFrame(self.portfolio_history)
        portfolio_returns = portfolio_df['total_return'].pct_change().dropna()
        
        benchmark_returns = benchmark_data['close_price'].pct_change().dropna()
        
        # Align time series
        if len(portfolio_returns) == len(benchmark_returns):
            correlation = portfolio_returns.corr(benchmark_returns)
            
            # Beta calculation
            covariance = portfolio_returns.cov(benchmark_returns)
            benchmark_variance = benchmark_returns.var()
            beta = covariance / benchmark_variance if benchmark_variance > 0 else 1
            
            # Alpha calculation (simplified)
            alpha = portfolio_return - beta * benchmark_return
        else:
            correlation = np.nan
            beta = np.nan
            alpha = np.nan
        
        return {
            'benchmark_symbol': benchmark_symbol,
            'benchmark_return': benchmark_return,
            'portfolio_return': portfolio_return,
            'active_return': active_return,
            'correlation': correlation,
            'beta': beta,
            'alpha': alpha,
            'outperformed': active_return > 0
        }
    
    def _calculate_risk_metrics(self) -> Dict[str, Any]:
        """Calculate additional risk metrics"""
        
        if not self.portfolio_history:
            return {}
        
        portfolio_df = pd.DataFrame(self.portfolio_history)
        returns = portfolio_df['total_return'].pct_change().dropna()
        
        if len(returns) < 2:
            return {'error': 'Insufficient data for risk calculations'}
        
        # Value at Risk (VaR) - 95% confidence
        var_95 = returns.quantile(0.05)
        
        # Expected Shortfall (Conditional VaR)
        es_95 = returns[returns <= var_95].mean() if (returns <= var_95).any() else var_95
        
        # Maximum consecutive losses
        portfolio_df['is_loss'] = portfolio_df['portfolio_value'].diff() < 0
        portfolio_df['loss_streak'] = portfolio_df['is_loss'].groupby((portfolio_df['is_loss'] != portfolio_df['is_loss'].shift()).cumsum()).cumsum()
        max_consecutive_losses = portfolio_df['loss_streak'].max()
        
        # Recovery time from drawdowns
        portfolio_df['cumulative_max'] = portfolio_df['portfolio_value'].cummax()
        portfolio_df['drawdown'] = (portfolio_df['portfolio_value'] / portfolio_df['cumulative_max']) - 1
        portfolio_df['in_drawdown'] = portfolio_df['drawdown'] < 0
        
        # Time to recovery (simplified)
        recovery_times = []
        in_drawdown = False
        drawdown_start = None
        
        for i, row in portfolio_df.iterrows():
            if row['in_drawdown'] and not in_drawdown:
                in_drawdown = True
                drawdown_start = i
            elif not row['in_drawdown'] and in_drawdown:
                in_drawdown = False
                if drawdown_start is not None:
                    recovery_times.append(i - drawdown_start)
        
        avg_recovery_time = np.mean(recovery_times) if recovery_times else 0
        
        return {
            'var_95': var_95,
            'expected_shortfall_95': es_95,
            'max_consecutive_losses': max_consecutive_losses,
            'avg_recovery_time_periods': avg_recovery_time,
            'total_drawdown_periods': len(recovery_times)
        }
    
    def _analyze_trades(self) -> Dict[str, Any]:
        """Analyze trade performance"""
        
        if not self.trades:
            return {'error': 'No trades executed'}
        
        trades_df = pd.DataFrame(self.trades)
        
        # Separate buy and sell trades
        buy_trades = trades_df[trades_df['action'] == 'BUY']
        sell_trades = trades_df[trades_df['action'] == 'SELL']
        
        # Trade statistics
        total_trades = len(trades_df)
        total_buy_trades = len(buy_trades)
        total_sell_trades = len(sell_trades)
        
        # P&L analysis
        total_pnl = sell_trades['pnl'].sum()
        winning_trades = sell_trades[sell_trades['pnl'] > 0]
        losing_trades = sell_trades[sell_trades['pnl'] <= 0]
        
        win_rate = len(winning_trades) / len(sell_trades) if len(sell_trades) > 0 else 0
        avg_win = winning_trades['pnl'].mean() if len(winning_trades) > 0 else 0
        avg_loss = losing_trades['pnl'].mean() if len(losing_trades) > 0 else 0
        
        profit_factor = abs(winning_trades['pnl'].sum() / losing_trades['pnl'].sum()) if len(losing_trades) > 0 and losing_trades['pnl'].sum() != 0 else np.inf
        
        # Commission and slippage costs
        total_commission = trades_df['commission'].sum()
        total_slippage = trades_df['slippage'].sum()
        total_costs = total_commission + total_slippage
        
        # Trade duration analysis (for closed positions)
        if len(buy_trades) > 0 and len(sell_trades) > 0:
            # This is simplified - in practice you'd match specific buy/sell pairs
            avg_hold_time = 'Not calculated (simplified version)'
        else:
            avg_hold_time = 'No completed round trips'
        
        # Symbol analysis
        symbol_performance = sell_trades.groupby('symbol')['pnl'].agg(['sum', 'count', 'mean']).round(2)
        
        return {
            'trade_counts': {
                'total_trades': total_trades,
                'buy_trades': total_buy_trades,
                'sell_trades': total_sell_trades,
                'completed_round_trips': min(total_buy_trades, total_sell_trades)
            },
            'pnl_analysis': {
                'total_pnl': total_pnl,
                'winning_trades': len(winning_trades),
                'losing_trades': len(losing_trades),
                'win_rate': win_rate,
                'avg_win': avg_win,
                'avg_loss': avg_loss,
                'profit_factor': profit_factor
            },
            'cost_analysis': {
                'total_commission': total_commission,
                'total_slippage': total_slippage,
                'total_costs': total_costs,
                'costs_as_pct_of_capital': total_costs / self.initial_capital
            },
            'symbol_performance': symbol_performance.to_dict('index') if not symbol_performance.empty else {},
            'avg_hold_time': avg_hold_time
        }
    
    def generate_backtest_report(self, results: Dict[str, Any]) -> str:
        """Generate a formatted backtest report"""
        
        if not results:
            return "No backtest results available"
        
        report = []
        report.append("=" * 60)
        report.append("TRADING STRATEGY BACKTEST REPORT")
        report.append("=" * 60)
        
        # Performance Summary
        if 'performance_summary' in results:
            perf = results['performance_summary']
            report.append("\n📊 PERFORMANCE SUMMARY")
            report.append("-" * 30)
            report.append(f"Initial Capital:     ${perf['initial_capital']:,.2f}")
            report.append(f"Final Value:         ${perf['final_value']:,.2f}")
            report.append(f"Total Return:        {perf['total_return']:.2%}")
            report.append(f"Annualized Return:   {perf['annualized_return']:.2%}")
            report.append(f"Duration:            {perf['total_days']} days ({perf['total_years']:.1f} years)")
        
        # Risk Metrics
        if 'risk_metrics' in results:
            risk = results['risk_metrics']
            report.append("\n⚠️  RISK METRICS")
            report.append("-" * 30)
            report.append(f"Volatility:          {risk['volatility']:.2%}")
            report.append(f"Max Drawdown:        {risk['max_drawdown']:.2%}")
            report.append(f"Sharpe Ratio:        {risk['sharpe_ratio']:.2f}")
            report.append(f"Sortino Ratio:       {risk['sortino_ratio']:.2f}")
            report.append(f"Calmar Ratio:        {risk['calmar_ratio']:.2f}")
        
        # Benchmark Comparison
        if 'benchmark_comparison' in results:
            bench = results['benchmark_comparison']
            if 'error' not in bench:
                report.append("\n📈 BENCHMARK COMPARISON")
                report.append("-" * 30)
                report.append(f"Benchmark ({bench['benchmark_symbol']}): {bench['benchmark_return']:.2%}")
                report.append(f"Strategy Return:     {bench['portfolio_return']:.2%}")
                report.append(f"Active Return:       {bench['active_return']:.2%}")
                report.append(f"Beta:                {bench['beta']:.2f}")
                report.append(f"Alpha:               {bench['alpha']:.2%}")
                report.append(f"Correlation:         {bench['correlation']:.2f}")
                report.append(f"Outperformed:        {'✅ Yes' if bench['outperformed'] else '❌ No'}")
        
        # Trade Analysis
        if 'trade_analysis' in results:
            trades = results['trade_analysis']
            if 'error' not in trades:
                report.append("\n💼 TRADE ANALYSIS")
                report.append("-" * 30)
                report.append(f"Total Trades:        {trades['trade_counts']['total_trades']}")
                report.append(f"Win Rate:            {trades['pnl_analysis']['win_rate']:.2%}")
                report.append(f"Profit Factor:       {trades['pnl_analysis']['profit_factor']:.2f}")
                report.append(f"Avg Win:             ${trades['pnl_analysis']['avg_win']:.2f}")
                report.append(f"Avg Loss:            ${trades['pnl_analysis']['avg_loss']:.2f}")
                report.append(f"Total Costs:         ${trades['cost_analysis']['total_costs']:.2f}")
        
        report.append("\n" + "=" * 60)
        
        return "\n".join(report)

# Example usage and testing
if __name__ == "__main__":
    # Test backtesting
    backtester = Backtester()
    
    # Create sample signals data
    dates = pd.date_range(start='2024-01-01', end='2024-01-31', freq='D')
    sample_signals = pd.DataFrame({
        'symbol': ['AAPL'] * len(dates),
        'data_timestamp': dates,
        'signal_direction': np.random.choice(['BUY', 'SELL', 'HOLD'], len(dates), p=[0.3, 0.2, 0.5]),
        'combined_signal': np.random.randn(len(dates)) * 0.5,
        'combined_confidence': np.random.rand(len(dates))
    })
    
    # Create sample price data
    base_price = 150
    price_changes = np.random.randn(len(dates)) * 2
    prices = base_price + np.cumsum(price_changes)
    
    sample_prices = pd.DataFrame({
        'symbol': ['AAPL'] * len(dates),
        'data_timestamp': dates,
        'close_price': prices,
        'high_price': prices + np.random.rand(len(dates)) * 2,
        'low_price': prices - np.random.rand(len(dates)) * 2,
        'volume': np.random.randint(1000000, 5000000, len(dates))
    })
    
    # Run backtest
    results = backtester.run_backtest(sample_signals, sample_prices)
    
    if results:
        print("✅ Backtest completed")
        
        # Generate report
        report = backtester.generate_backtest_report(results)
        print("\n" + report)
    else:
        print("❌ Backtest failed")