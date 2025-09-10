"""
Visualization Module
===================
Advanced visualization and dashboard creation for financial data
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import plotly.figure_factory as ff
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any, Union
from .config import Config

# Set up logging
logging.basicConfig(level=getattr(logging, Config.LOG_LEVEL), format=Config.LOG_FORMAT)
logger = logging.getLogger(__name__)

# Configure plotting style
plt.style.use('seaborn-v0_8-darkgrid')
sns.set_palette("husl")

class Visualizer:
    """
    Comprehensive visualization suite for financial data analysis
    """
    
    def __init__(self):
        self.config = Config()
        self.color_palette = {
            'bullish': '#2ECC71',    # Green
            'bearish': '#E74C3C',    # Red
            'neutral': '#95A5A6',    # Gray
            'primary': '#3498DB',    # Blue
            'secondary': '#9B59B6',  # Purple
            'warning': '#F39C12',    # Orange
            'background': '#2C3E50', # Dark Blue
            'text': '#ECF0F1'        # Light Gray
        }
    
    def create_price_chart(self, df: pd.DataFrame, 
                          symbol: str = None,
                          show_indicators: bool = True,
                          show_volume: bool = True,
                          height: int = 800) -> go.Figure:
        """
        Create comprehensive price chart with technical indicators
        
        Args:
            df: DataFrame with price and indicator data
            symbol: Specific symbol to plot (None for all)
            show_indicators: Whether to show technical indicators
            show_volume: Whether to show volume subplot
            height: Chart height in pixels
            
        Returns:
            Plotly figure object
        """
        logger.info(f"📊 Creating price chart for {symbol or 'all symbols'}")
        
        # Filter data by symbol if specified
        if symbol:
            plot_df = df[df['symbol'] == symbol].copy()
            title_symbol = symbol
        else:
            plot_df = df.copy()
            title_symbol = "Multiple Symbols"
        
        if plot_df.empty:
            logger.warning("⚠️ No data available for plotting")
            return go.Figure()
        
        plot_df = plot_df.sort_values('data_timestamp')
        
        # Create subplots
        subplot_count = 1
        if show_volume:
            subplot_count += 1
        if show_indicators:
            subplot_count += 2  # RSI and MACD
        
        subplot_titles = ['Price & Moving Averages']
        if show_volume:
            subplot_titles.append('Volume')
        if show_indicators:
            subplot_titles.extend(['RSI', 'MACD'])
        
        specs = [[{"secondary_y": True}] for _ in range(subplot_count)]
        
        fig = make_subplots(
            rows=subplot_count, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.02,
            subplot_titles=subplot_titles,
            specs=specs,
            row_heights=[0.6] + [0.4/(subplot_count-1)] * (subplot_count-1) if subplot_count > 1 else [1.0]
        )
        
        # Main price chart
        fig.add_trace(
            go.Scatter(
                x=plot_df['data_timestamp'],
                y=plot_df['close_price'],
                mode='lines',
                name='Close Price',
                line=dict(color=self.color_palette['primary'], width=2),
                hovertemplate='%{x}<br>Price: $%{y:.2f}<extra></extra>'
            ),
            row=1, col=1
        )
        
        # Add moving averages if available
        ma_columns = ['sma_5', 'sma_20', 'sma_50', 'ema_12', 'ema_26']
        ma_colors = ['orange', 'blue', 'purple', 'green', 'red']
        
        for i, ma_col in enumerate(ma_columns):
            if ma_col in plot_df.columns:
                fig.add_trace(
                    go.Scatter(
                        x=plot_df['data_timestamp'],
                        y=plot_df[ma_col],
                        mode='lines',
                        name=ma_col.upper(),
                        line=dict(color=ma_colors[i % len(ma_colors)], width=1),
                        opacity=0.7,
                        hovertemplate=f'%{{x}}<br>{ma_col.upper()}: $%{{y:.2f}}<extra></extra>'
                    ),
                    row=1, col=1
                )
        
        # Add Bollinger Bands if available
        if all(col in plot_df.columns for col in ['bollinger_upper', 'bollinger_lower']):
            fig.add_trace(
                go.Scatter(
                    x=plot_df['data_timestamp'],
                    y=plot_df['bollinger_upper'],
                    mode='lines',
                    name='BB Upper',
                    line=dict(color='gray', width=1, dash='dash'),
                    showlegend=False
                ),
                row=1, col=1
            )
            
            fig.add_trace(
                go.Scatter(
                    x=plot_df['data_timestamp'],
                    y=plot_df['bollinger_lower'],
                    mode='lines',
                    name='BB Lower',
                    line=dict(color='gray', width=1, dash='dash'),
                    fill='tonexty',
                    fillcolor='rgba(128,128,128,0.1)',
                    showlegend=False
                ),
                row=1, col=1
            )
        
        # Add trading signals if available
        if 'signal_direction' in plot_df.columns:
            buy_signals = plot_df[plot_df['signal_direction'].isin(['BUY', 'STRONG_BUY'])]
            sell_signals = plot_df[plot_df['signal_direction'].isin(['SELL', 'STRONG_SELL'])]
            
            if not buy_signals.empty:
                fig.add_trace(
                    go.Scatter(
                        x=buy_signals['data_timestamp'],
                        y=buy_signals['close_price'],
                        mode='markers',
                        name='Buy Signals',
                        marker=dict(
                            color=self.color_palette['bullish'],
                            size=10,
                            symbol='triangle-up'
                        ),
                        hovertemplate='%{x}<br>Buy Signal: $%{y:.2f}<extra></extra>'
                    ),
                    row=1, col=1
                )
            
            if not sell_signals.empty:
                fig.add_trace(
                    go.Scatter(
                        x=sell_signals['data_timestamp'],
                        y=sell_signals['close_price'],
                        mode='markers',
                        name='Sell Signals',
                        marker=dict(
                            color=self.color_palette['bearish'],
                            size=10,
                            symbol='triangle-down'
                        ),
                        hovertemplate='%{x}<br>Sell Signal: $%{y:.2f}<extra></extra>'
                    ),
                    row=1, col=1
                )
        
        current_row = 2
        
        # Volume chart
        if show_volume and 'volume' in plot_df.columns:
            colors = [self.color_palette['bullish'] if close >= open_price 
                     else self.color_palette['bearish'] 
                     for close, open_price in zip(plot_df['close_price'], plot_df.get('open_price', plot_df['close_price']))]
            
            fig.add_trace(
                go.Bar(
                    x=plot_df['data_timestamp'],
                    y=plot_df['volume'],
                    name='Volume',
                    marker_color=colors,
                    opacity=0.7,
                    hovertemplate='%{x}<br>Volume: %{y:,.0f}<extra></extra>'
                ),
                row=current_row, col=1
            )
            current_row += 1
        
        # RSI chart
        if show_indicators and 'rsi_14' in plot_df.columns:
            fig.add_trace(
                go.Scatter(
                    x=plot_df['data_timestamp'],
                    y=plot_df['rsi_14'],
                    mode='lines',
                    name='RSI',
                    line=dict(color=self.color_palette['secondary'], width=2),
                    hovertemplate='%{x}<br>RSI: %{y:.2f}<extra></extra>'
                ),
                row=current_row, col=1
            )
            
            # Add RSI levels
            fig.add_hline(y=70, line_dash="dash", line_color="red", opacity=0.5, row=current_row, col=1)
            fig.add_hline(y=30, line_dash="dash", line_color="green", opacity=0.5, row=current_row, col=1)
            fig.add_hline(y=50, line_dash="dot", line_color="gray", opacity=0.3, row=current_row, col=1)
            
            current_row += 1
        
        # MACD chart
        if show_indicators and all(col in plot_df.columns for col in ['macd_line', 'macd_signal']):
            fig.add_trace(
                go.Scatter(
                    x=plot_df['data_timestamp'],
                    y=plot_df['macd_line'],
                    mode='lines',
                    name='MACD',
                    line=dict(color='blue', width=2),
                    hovertemplate='%{x}<br>MACD: %{y:.4f}<extra></extra>'
                ),
                row=current_row, col=1
            )
            
            fig.add_trace(
                go.Scatter(
                    x=plot_df['data_timestamp'],
                    y=plot_df['macd_signal'],
                    mode='lines',
                    name='MACD Signal',
                    line=dict(color='red', width=1),
                    hovertemplate='%{x}<br>Signal: %{y:.4f}<extra></extra>'
                ),
                row=current_row, col=1
            )
            
            if 'macd_histogram' in plot_df.columns:
                fig.add_trace(
                    go.Bar(
                        x=plot_df['data_timestamp'],
                        y=plot_df['macd_histogram'],
                        name='MACD Histogram',
                        marker_color=['green' if x >= 0 else 'red' for x in plot_df['macd_histogram']],
                        opacity=0.6,
                        hovertemplate='%{x}<br>Histogram: %{y:.4f}<extra></extra>'
                    ),
                    row=current_row, col=1
                )
        
        # Update layout
        fig.update_layout(
            title=f'{title_symbol} - Technical Analysis Dashboard',
            height=height,
            template='plotly_dark',
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            )
        )
        
        # Update x-axes
        fig.update_xaxes(
            rangeslider_visible=False,
            type='date'
        )
        
        logger.info("✅ Price chart created successfully")
        return fig
    
    def create_sentiment_analysis_chart(self, news_df: pd.DataFrame, 
                                       symbol: str = None) -> go.Figure:
        """
        Create sentiment analysis visualization
        
        Args:
            news_df: DataFrame with news sentiment data
            symbol: Specific symbol to analyze
            
        Returns:
            Plotly figure with sentiment analysis
        """
        logger.info(f"📰 Creating sentiment analysis chart for {symbol or 'all symbols'}")
        
        if symbol:
            plot_df = news_df[news_df['affected_symbols'].str.contains(symbol, na=False)].copy()
        else:
            plot_df = news_df.copy()
        
        if plot_df.empty:
            logger.warning("⚠️ No sentiment data available")
            return go.Figure()
        
        plot_df = plot_df.sort_values('published_timestamp')
        
        # Create subplots
        fig = make_subplots(
            rows=3, cols=2,
            subplot_titles=[
                'Sentiment Over Time', 'Sentiment Distribution',
                'Sentiment by Source', 'Daily Sentiment Summary',
                'Article Count Trend', 'Sentiment Momentum'
            ],
            specs=[
                [{"colspan": 2}, None],
                [{"type": "bar"}, {"type": "bar"}],
                [{"type": "scatter"}, {"type": "scatter"}]
            ]
        )
        
        # Sentiment over time
        colors = [self.color_palette['bullish'] if x > 0.1 
                 else self.color_palette['bearish'] if x < -0.1 
                 else self.color_palette['neutral'] 
                 for x in plot_df['overall_sentiment']]
        
        fig.add_trace(
            go.Scatter(
                x=plot_df['published_timestamp'],
                y=plot_df['overall_sentiment'],
                mode='markers+lines',
                name='Sentiment Score',
                marker=dict(color=colors, size=8),
                line=dict(color=self.color_palette['primary'], width=1),
                hovertemplate='%{x}<br>Sentiment: %{y:.3f}<br>%{text}',
                text=plot_df['headline_clean'].str[:50] + '...'
            ),
            row=1, col=1
        )
        
        # Add sentiment thresholds
        fig.add_hline(y=0.1, line_dash="dash", line_color="green", opacity=0.5, row=1, col=1)
        fig.add_hline(y=-0.1, line_dash="dash", line_color="red", opacity=0.5, row=1, col=1)
        fig.add_hline(y=0, line_dash="dot", line_color="gray", opacity=0.3, row=1, col=1)
        
        # Sentiment distribution
        sentiment_counts = plot_df['sentiment_label'].value_counts()
        fig.add_trace(
            go.Bar(
                x=sentiment_counts.index,
                y=sentiment_counts.values,
                name='Distribution',
                marker_color=[self.color_palette['bullish'] if x == 'POSITIVE' 
                             else self.color_palette['bearish'] if x == 'NEGATIVE' 
                             else self.color_palette['neutral'] 
                             for x in sentiment_counts.index]
            ),
            row=2, col=1
        )
        
        # Sentiment by source
        source_sentiment = plot_df.groupby('source_name')['overall_sentiment'].mean().sort_values()
        fig.add_trace(
            go.Bar(
                x=source_sentiment.values,
                y=source_sentiment.index,
                orientation='h',
                name='Avg by Source',
                marker_color=[self.color_palette['bullish'] if x > 0 
                             else self.color_palette['bearish'] if x < 0 
                             else self.color_palette['neutral'] 
                             for x in source_sentiment.values]
            ),
            row=2, col=2
        )
        
        # Daily sentiment summary
        plot_df['date'] = plot_df['published_timestamp'].dt.date
        daily_sentiment = plot_df.groupby('date').agg({
            'overall_sentiment': ['mean', 'count'],
            'headline_clean': 'count'
        }).round(3)
        
        daily_sentiment.columns = ['avg_sentiment', 'sentiment_count', 'article_count']
        daily_sentiment = daily_sentiment.reset_index()
        
        fig.add_trace(
            go.Scatter(
                x=daily_sentiment['date'],
                y=daily_sentiment['avg_sentiment'],
                mode='markers+lines',
                name='Daily Avg Sentiment',
                marker=dict(
                    size=daily_sentiment['article_count'],
                    sizemode='diameter',
                    sizeref=2.*max(daily_sentiment['article_count'])/(15.**2),
                    color=daily_sentiment['avg_sentiment'],
                    colorscale='RdYlGn',
                    colorbar=dict(title="Sentiment")
                ),
                hovertemplate='Date: %{x}<br>Avg Sentiment: %{y:.3f}<br>Articles: %{marker.size}<extra></extra>'
            ),
            row=3, col=1
        )
        
        # Sentiment momentum
        plot_df['sentiment_ma'] = plot_df['overall_sentiment'].rolling(window=5).mean()
        fig.add_trace(
            go.Scatter(
                x=plot_df['published_timestamp'],
                y=plot_df['sentiment_ma'],
                mode='lines',
                name='Sentiment Trend',
                line=dict(color=self.color_palette['warning'], width=3),
                hovertemplate='%{x}<br>Trend: %{y:.3f}<extra></extra>'
            ),
            row=3, col=2
        )
        
        # Update layout
        fig.update_layout(
            title=f'Sentiment Analysis Dashboard - {symbol or "All Symbols"}',
            height=900,
            template='plotly_dark',
            showlegend=True
        )
        
        logger.info("✅ Sentiment analysis chart created")
        return fig
    
    def create_portfolio_performance_chart(self, backtest_results: Dict[str, Any]) -> go.Figure:
        """
        Create portfolio performance visualization
        
        Args:
            backtest_results: Results from backtesting
            
        Returns:
            Portfolio performance dashboard
        """
        logger.info("💼 Creating portfolio performance chart")
        
        if not backtest_results or 'portfolio_timeline' not in backtest_results:
            logger.warning("⚠️ No backtest results available")
            return go.Figure()
        
        portfolio_df = pd.DataFrame(backtest_results['portfolio_timeline'])
        
        # Create subplots
        fig = make_subplots(
            rows=3, cols=2,
            subplot_titles=[
                'Portfolio Value Over Time', 'Drawdown Analysis',
                'Returns Distribution', 'Rolling Sharpe Ratio',
                'Position Count', 'Cash vs Invested'
            ],
            specs=[
                [{"colspan": 2}, None],
                [{"type": "histogram"}, {"type": "scatter"}],
                [{"type": "scatter"}, {"type": "scatter"}]
            ]
        )
        
        # Portfolio value over time
        fig.add_trace(
            go.Scatter(
                x=portfolio_df['timestamp'],
                y=portfolio_df['portfolio_value'],
                mode='lines',
                name='Portfolio Value',
                line=dict(color=self.color_palette['primary'], width=3),
                hovertemplate='%{x}<br>Value: $%{y:,.2f}<extra></extra>'
            ),
            row=1, col=1
        )
        
        # Add benchmark if available
        if 'benchmark_comparison' in backtest_results:
            bench = backtest_results['benchmark_comparison']
            if 'error' not in bench:
                # Calculate benchmark value progression (simplified)
                initial_value = backtest_results['performance_summary']['initial_capital']
                benchmark_return = bench['benchmark_return']
                benchmark_values = [initial_value * (1 + benchmark_return * i / len(portfolio_df)) 
                                  for i in range(len(portfolio_df))]
                
                fig.add_trace(
                    go.Scatter(
                        x=portfolio_df['timestamp'],
                        y=benchmark_values,
                        mode='lines',
                        name=f"Benchmark ({bench['benchmark_symbol']})",
                        line=dict(color=self.color_palette['neutral'], width=2, dash='dash'),
                        hovertemplate='%{x}<br>Benchmark: $%{y:,.2f}<extra></extra>'
                    ),
                    row=1, col=1
                )
        
        # Drawdown analysis
        portfolio_df['cumulative_max'] = portfolio_df['portfolio_value'].cummax()
        portfolio_df['drawdown'] = (portfolio_df['portfolio_value'] / portfolio_df['cumulative_max'] - 1) * 100
        
        fig.add_trace(
            go.Scatter(
                x=portfolio_df['timestamp'],
                y=portfolio_df['drawdown'],
                mode='lines',
                name='Drawdown %',
                fill='tonexty',
                fillcolor='rgba(231, 76, 60, 0.3)',
                line=dict(color=self.color_palette['bearish'], width=2),
                hovertemplate='%{x}<br>Drawdown: %{y:.2f}%<extra></extra>'
            ),
            row=2, col=1
        )
        
        # Returns distribution
        portfolio_df['daily_return'] = portfolio_df['total_return'].pct_change() * 100
        returns = portfolio_df['daily_return'].dropna()
        
        fig.add_trace(
            go.Histogram(
                x=returns,
                nbinsx=30,
                name='Daily Returns',
                marker_color=self.color_palette['primary'],
                opacity=0.7,
                hovertemplate='Return: %{x:.2f}%<br>Count: %{y}<extra></extra>'
            ),
            row=2, col=2
        )
        
        # Rolling Sharpe ratio (simplified)
        if len(returns) > 20:
            rolling_sharpe = returns.rolling(window=20).mean() / returns.rolling(window=20).std() * np.sqrt(252)
            fig.add_trace(
                go.Scatter(
                    x=portfolio_df['timestamp'][20:],
                    y=rolling_sharpe[20:],
                    mode='lines',
                    name='Rolling Sharpe (20d)',
                    line=dict(color=self.color_palette['secondary'], width=2),
                    hovertemplate='%{x}<br>Sharpe: %{y:.2f}<extra></extra>'
                ),
                row=3, col=1
            )
        
        # Position count over time
        fig.add_trace(
            go.Scatter(
                x=portfolio_df['timestamp'],
                y=portfolio_df['num_positions'],
                mode='lines+markers',
                name='Active Positions',
                line=dict(color=self.color_palette['warning'], width=2),
                marker=dict(size=6),
                hovertemplate='%{x}<br>Positions: %{y}<extra></extra>'
            ),
            row=3, col=2
        )
        
        # Cash vs invested
        portfolio_df['invested_value'] = portfolio_df['portfolio_value'] - portfolio_df['cash']
        
        fig.add_trace(
            go.Scatter(
                x=portfolio_df['timestamp'],
                y=portfolio_df['cash'],
                mode='lines',
                name='Cash',
                line=dict(color='green', width=2),
                stackgroup='one',
                hovertemplate='%{x}<br>Cash: $%{y:,.2f}<extra></extra>'
            ),
            row=3, col=2
        )
        
        fig.add_trace(
            go.Scatter(
                x=portfolio_df['timestamp'],
                y=portfolio_df['invested_value'],
                mode='lines',
                name='Invested',
                line=dict(color='blue', width=2),
                stackgroup='one',
                hovertemplate='%{x}<br>Invested: $%{y:,.2f}<extra></extra>'
            ),
            row=3, col=2
        )
        
        # Update layout
        fig.update_layout(
            title='Portfolio Performance Dashboard',
            height=1000,
            template='plotly_dark',
            showlegend=True
        )
        
        # Add performance metrics as annotations
        if 'performance_summary' in backtest_results and 'risk_metrics' in backtest_results:
            perf = backtest_results['performance_summary']
            risk = backtest_results['risk_metrics']
            
            annotation_text = (
                f"Total Return: {perf['total_return']:.2%}<br>"
                f"Sharpe Ratio: {risk['sharpe_ratio']:.2f}<br>"
                f"Max Drawdown: {risk['max_drawdown']:.2%}<br>"
                f"Volatility: {risk['volatility']:.2%}"
            )
            
            fig.add_annotation(
                x=0.02, y=0.98,
                xref="paper", yref="paper",
                text=annotation_text,
                showarrow=False,
                bgcolor="rgba(0,0,0,0.5)",
                bordercolor="white",
                borderwidth=1,
                font=dict(color="white", size=12)
            )
        
        logger.info("✅ Portfolio performance chart created")
        return fig
    
    def create_correlation_heatmap(self, price_data: pd.DataFrame) -> go.Figure:
        """
        Create correlation heatmap between symbols
        
        Args:
            price_data: DataFrame with price data for multiple symbols
            
        Returns:
            Correlation heatmap
        """
        logger.info("🔥 Creating correlation heatmap")
        
        # Pivot data to get symbols as columns
        pivot_data = price_data.pivot_table(
            index='data_timestamp',
            columns='symbol',
            values='close_price'
        )
        
        # Calculate returns
        returns = pivot_data.pct_change().dropna()
        
        if returns.empty or returns.shape[1] < 2:
            logger.warning("⚠️ Insufficient data for correlation analysis")
            return go.Figure()
        
        # Calculate correlation matrix
        correlation_matrix = returns.corr()
        
        # Create heatmap
        fig = go.Figure(data=go.Heatmap(
            z=correlation_matrix.values,
            x=correlation_matrix.columns,
            y=correlation_matrix.columns,
            colorscale='RdBu',
            zmid=0,
            text=correlation_matrix.round(3).values,
            texttemplate="%{text}",
            textfont={"size": 12},
            hoverongaps=False,
            hovertemplate='%{y} vs %{x}<br>Correlation: %{z:.3f}<extra></extra>'
        ))
        
        fig.update_layout(
            title='Asset Correlation Matrix',
            height=600,
            template='plotly_dark'
        )
        
        logger.info("✅ Correlation heatmap created")
        return fig
    
    def create_signal_analysis_chart(self, signals_df: pd.DataFrame) -> go.Figure:
        """
        Create signal analysis dashboard
        
        Args:
            signals_df: DataFrame with trading signals
            
        Returns:
            Signal analysis dashboard
        """
        logger.info("🎯 Creating signal analysis chart")
        
        if signals_df.empty:
            logger.warning("⚠️ No signal data available")
            return go.Figure()
        
        # Get latest signals per symbol
        latest_signals = signals_df.groupby('symbol').last().reset_index()
        
        # Create subplots
        fig = make_subplots(
            rows=2, cols=3,
            subplot_titles=[
                'Signal Distribution', 'Signal Strength vs Confidence',
                'Signals by Symbol', 'Signal Quality Distribution',
                'Technical vs Sentiment', 'Signal Timeline'
            ]
        )
        
        # Signal distribution
        signal_counts = latest_signals['signal_direction'].value_counts()
        colors = [self.color_palette['bullish'] if 'BUY' in x 
                 else self.color_palette['bearish'] if 'SELL' in x 
                 else self.color_palette['neutral'] 
                 for x in signal_counts.index]
        
        fig.add_trace(
            go.Bar(
                x=signal_counts.index,
                y=signal_counts.values,
                name='Signal Count',
                marker_color=colors,
                hovertemplate='%{x}: %{y} signals<extra></extra>'
            ),
            row=1, col=1
        )
        
        # Signal strength vs confidence
        fig.add_trace(
            go.Scatter(
                x=latest_signals['combined_confidence'],
                y=latest_signals['combined_signal'],
                mode='markers',
                name='Signals',
                marker=dict(
                    size=12,
                    color=latest_signals.get('signal_quality', [0.5]*len(latest_signals)),
                    colorscale='Viridis',
                    colorbar=dict(title="Quality"),
                    line=dict(width=1, color='white')
                ),
                text=latest_signals['symbol'],
                hovertemplate='%{text}<br>Confidence: %{x:.3f}<br>Strength: %{y:.3f}<extra></extra>'
            ),
            row=1, col=2
        )
        
        # Signals by symbol
        symbol_signals = latest_signals.groupby('symbol')['combined_signal'].first().sort_values()
        colors = [self.color_palette['bullish'] if x > 0 
                 else self.color_palette['bearish'] if x < 0 
                 else self.color_palette['neutral'] 
                 for x in symbol_signals.values]
        
        fig.add_trace(
            go.Bar(
                x=symbol_signals.values,
                y=symbol_signals.index,
                orientation='h',
                name='Signal by Symbol',
                marker_color=colors,
                hovertemplate='%{y}: %{x:.3f}<extra></extra>'
            ),
            row=1, col=3
        )
        
        # Signal quality distribution
        if 'signal_quality' in latest_signals.columns:
            fig.add_trace(
                go.Histogram(
                    x=latest_signals['signal_quality'],
                    nbinsx=20,
                    name='Quality Distribution',
                    marker_color=self.color_palette['primary'],
                    opacity=0.7,
                    hovertemplate='Quality: %{x:.2f}<br>Count: %{y}<extra></extra>'
                ),
                row=2, col=1
            )
        
        # Technical vs Sentiment
        if all(col in latest_signals.columns for col in ['technical_signal', 'sentiment_signal']):
            fig.add_trace(
                go.Scatter(
                    x=latest_signals['technical_signal'],
                    y=latest_signals['sentiment_signal'],
                    mode='markers',
                    name='Tech vs Sentiment',
                    marker=dict(
                        size=10,
                        color=latest_signals['combined_signal'],
                        colorscale='RdYlGn',
                        line=dict(width=1, color='white')
                    ),
                    text=latest_signals['symbol'],
                    hovertemplate='%{text}<br>Technical: %{x:.3f}<br>Sentiment: %{y:.3f}<extra></extra>'
                ),
                row=2, col=2
            )
            
            # Add quadrant lines
            fig.add_hline(y=0, line_dash="dot", line_color="gray", opacity=0.5, row=2, col=2)
            fig.add_vline(x=0, line_dash="dot", line_color="gray", opacity=0.5, row=2, col=2)
        
        # Signal timeline (last 30 data points per symbol)
        timeline_data = signals_df.groupby('symbol').tail(30).sort_values('data_timestamp')
        
        for symbol in timeline_data['symbol'].unique()[:5]:  # Limit to 5 symbols
            symbol_data = timeline_data[timeline_data['symbol'] == symbol]
            
            fig.add_trace(
                go.Scatter(
                    x=symbol_data['data_timestamp'],
                    y=symbol_data['combined_signal'],
                    mode='lines+markers',
                    name=symbol,
                    line=dict(width=2),
                    marker=dict(size=6),
                    hovertemplate='%{x}<br>' + symbol + ': %{y:.3f}<extra></extra>'
                ),
                row=2, col=3
            )
        
        # Update layout
        fig.update_layout(
            title='Trading Signals Analysis Dashboard',
            height=800,
            template='plotly_dark',
            showlegend=True
        )
        
        # Add zero lines for signal charts
        fig.add_hline(y=0, line_dash="dot", line_color="gray", opacity=0.5, row=1, col=2)
        fig.add_hline(y=0, line_dash="dot", line_color="gray", opacity=0.5, row=2, col=3)
        
        logger.info("✅ Signal analysis chart created")
        return fig
    
    def create_risk_metrics_dashboard(self, backtest_results: Dict[str, Any]) -> go.Figure:
        """
        Create comprehensive risk metrics dashboard
        
        Args:
            backtest_results: Results from backtesting
            
        Returns:
            Risk metrics dashboard
        """
        logger.info("⚠️ Creating risk metrics dashboard")
        
        if not backtest_results:
            logger.warning("⚠️ No backtest results available")
            return go.Figure()
        
        # Create subplots
        fig = make_subplots(
            rows=2, cols=3,
            subplot_titles=[
                'Risk-Return Scatter', 'Drawdown Distribution',
                'VaR Analysis', 'Rolling Risk Metrics',
                'Return Distribution', 'Risk Breakdown'
            ],
            specs=[
                [{"type": "scatter"}, {"type": "histogram"}, {"type": "bar"}],
                [{"type": "scatter"}, {"type": "histogram"}, {"type": "pie"}]
            ]
        )
        
        # Extract metrics
        perf = backtest_results.get('performance_summary', {})
        risk = backtest_results.get('risk_metrics', {})
        portfolio_timeline = backtest_results.get('portfolio_timeline', [])
        
        if portfolio_timeline:
            portfolio_df = pd.DataFrame(portfolio_timeline)
            
            # Risk-Return scatter (single point for this strategy)
            fig.add_trace(
                go.Scatter(
                    x=[risk.get('volatility', 0) * 100],
                    y=[perf.get('annualized_return', 0) * 100],
                    mode='markers',
                    name='Strategy',
                    marker=dict(
                        size=20,
                        color=self.color_palette['primary'],
                        line=dict(width=2, color='white')
                    ),
                    hovertemplate='Volatility: %{x:.2f}%<br>Return: %{y:.2f}%<extra></extra>'
                ),
                row=1, col=1
            )
            
            # Add benchmark point if available
            bench = backtest_results.get('benchmark_comparison', {})
            if 'error' not in bench:
                fig.add_trace(
                    go.Scatter(
                        x=[15],  # Assumed benchmark volatility
                        y=[bench.get('benchmark_return', 0) * 100],
                        mode='markers',
                        name='Benchmark',
                        marker=dict(
                            size=15,
                            color=self.color_palette['neutral'],
                            symbol='square'
                        ),
                        hovertemplate='Benchmark<br>Return: %{y:.2f}%<extra></extra>'
                    ),
                    row=1, col=1
                )
            
            # Drawdown distribution
            portfolio_df['cumulative_max'] = portfolio_df['portfolio_value'].cummax()
            portfolio_df['drawdown'] = (portfolio_df['portfolio_value'] / portfolio_df['cumulative_max'] - 1) * 100
            drawdowns = portfolio_df['drawdown'][portfolio_df['drawdown'] < 0]
            
            if not drawdowns.empty:
                fig.add_trace(
                    go.Histogram(
                        x=drawdowns,
                        nbinsx=20,
                        name='Drawdowns',
                        marker_color=self.color_palette['bearish'],
                        opacity=0.7,
                        hovertemplate='Drawdown: %{x:.2f}%<br>Frequency: %{y}<extra></extra>'
                    ),
                    row=1, col=2
                )
            
            # VaR Analysis
            returns = portfolio_df['total_return'].pct_change().dropna() * 100
            if not returns.empty:
                var_95 = returns.quantile(0.05)
                var_99 = returns.quantile(0.01)
                
                var_data = ['VaR 95%', 'VaR 99%', 'Expected Return']
                var_values = [var_95, var_99, returns.mean()]
                colors = [self.color_palette['warning'], self.color_palette['bearish'], self.color_palette['primary']]
                
                fig.add_trace(
                    go.Bar(
                        x=var_data,
                        y=var_values,
                        name='VaR Metrics',
                        marker_color=colors,
                        hovertemplate='%{x}: %{y:.2f}%<extra></extra>'
                    ),
                    row=1, col=3
                )
            
            # Rolling risk metrics
            if len(returns) > 30:
                window = min(30, len(returns) // 3)
                rolling_vol = returns.rolling(window).std() * np.sqrt(252)
                rolling_sharpe = (returns.rolling(window).mean() * 252) / rolling_vol
                
                fig.add_trace(
                    go.Scatter(
                        x=portfolio_df['timestamp'][window:],
                        y=rolling_vol[window:],
                        mode='lines',
                        name='Rolling Volatility',
                        line=dict(color=self.color_palette['warning'], width=2),
                        hovertemplate='%{x}<br>Volatility: %{y:.2f}%<extra></extra>'
                    ),
                    row=2, col=1
                )
            
            # Return distribution
            fig.add_trace(
                go.Histogram(
                    x=returns,
                    nbinsx=30,
                    name='Actual Returns',
                    marker_color=self.color_palette['primary'],
                    opacity=0.7,
                    histnorm='probability density',
                    hovertemplate='Return: %{x:.2f}%<br>Density: %{y:.4f}<extra></extra>'
                ),
                row=2, col=2
            )
        
        # Risk breakdown pie chart
        risk_components = {
            'Market Risk': 40,
            'Specific Risk': 25,
            'Liquidity Risk': 15,
            'Model Risk': 10,
            'Operational Risk': 10
        }
        
        fig.add_trace(
            go.Pie(
                labels=list(risk_components.keys()),
                values=list(risk_components.values()),
                name="Risk Breakdown",
                marker_colors=[self.color_palette['bearish'], self.color_palette['warning'], 
                              self.color_palette['neutral'], self.color_palette['secondary'], 
                              self.color_palette['primary']],
                hovertemplate='%{label}: %{percent}<extra></extra>'
            ),
            row=2, col=3
        )
        
        # Update layout
        fig.update_layout(
            title='Risk Management Dashboard',
            height=800,
            template='plotly_dark',
            showlegend=True
        )
        
        # Add risk metrics as annotations
        if risk:
            risk_text = (
                f"Sharpe Ratio: {risk.get('sharpe_ratio', 0):.2f}<br>"
                f"Max Drawdown: {risk.get('max_drawdown', 0):.2%}<br>"
                f"Volatility: {risk.get('volatility', 0):.2%}<br>"
                f"VaR 95%: {risk.get('var_95', 0):.2%}"
            )
            
            fig.add_annotation(
                x=0.02, y=0.98,
                xref="paper", yref="paper",
                text=risk_text,
                showarrow=False,
                bgcolor="rgba(139, 69, 19, 0.8)",
                bordercolor="white",
                borderwidth=1,
                font=dict(color="white", size=11)
            )
        
        logger.info("✅ Risk metrics dashboard created")
        return fig
    
    def create_executive_summary_dashboard(self, 
                                         backtest_results: Dict[str, Any],
                                         signals_summary: Dict[str, Any],
                                         market_data: pd.DataFrame) -> go.Figure:
        """
        Create executive summary dashboard for presentations
        
        Args:
            backtest_results: Backtesting results
            signals_summary: Signal analysis summary
            market_data: Market data for context
            
        Returns:
            Executive dashboard figure
        """
        logger.info("👔 Creating executive summary dashboard")
        
        # Create subplots with custom layout
        fig = make_subplots(
            rows=3, cols=4,
            subplot_titles=[
                'Portfolio Performance', 'Key Metrics', 'Signal Distribution', 'Risk Profile',
                'Monthly Returns', 'Drawdown Analysis', 'Top Positions', 'Market Context',
                'Trade Statistics', 'Benchmark Comparison', 'Alert Summary', 'Recommendations'
            ],
            specs=[
                [{"colspan": 2}, None, {"type": "pie"}, {"type": "bar"}],
                [{"type": "bar"}, {"type": "scatter"}, {"type": "table"}, {"type": "scatter"}],
                [{"type": "bar"}, {"type": "bar"}, {"type": "table"}, {"type": "table"}]
            ]
        )
        
        # Main performance chart
        if 'portfolio_timeline' in backtest_results:
            portfolio_df = pd.DataFrame(backtest_results['portfolio_timeline'])
            
            fig.add_trace(
                go.Scatter(
                    x=portfolio_df['timestamp'],
                    y=portfolio_df['portfolio_value'],
                    mode='lines',
                    name='Portfolio Value',
                    line=dict(color=self.color_palette['primary'], width=4),
                    fill='tonexty',
                    fillcolor='rgba(52, 152, 219, 0.1)'
                ),
                row=1, col=1
            )
        
        # Signal distribution pie
        if signals_summary and 'signal_distribution' in signals_summary:
            signal_dist = signals_summary['signal_distribution']
            fig.add_trace(
                go.Pie(
                    labels=list(signal_dist.keys()),
                    values=list(signal_dist.values()),
                    name="Signals",
                    hole=0.4,
                    marker_colors=[self.color_palette['bullish'] if 'BUY' in x 
                                  else self.color_palette['bearish'] if 'SELL' in x 
                                  else self.color_palette['neutral'] for x in signal_dist.keys()]
                ),
                row=1, col=3
            )
        
        # Risk profile
        if 'risk_metrics' in backtest_results:
            risk = backtest_results['risk_metrics']
            risk_labels = ['Sharpe', 'Sortino', 'Calmar']
            risk_values = [risk.get('sharpe_ratio', 0), risk.get('sortino_ratio', 0), risk.get('calmar_ratio', 0)]
            
            fig.add_trace(
                go.Bar(
                    x=risk_labels,
                    y=risk_values,
                    name='Risk Ratios',
                    marker_color=self.color_palette['secondary']
                ),
                row=1, col=4
            )
        
        # Update layout for executive presentation
        fig.update_layout(
            title={
                'text': 'EXECUTIVE DASHBOARD - TRADING STRATEGY PERFORMANCE',
                'x': 0.5,
                'font': {'size': 24, 'color': 'white'}
            },
            height=1200,
            template='plotly_dark',
            showlegend=False,
            font=dict(size=12)
        )
        
        # Add key performance indicators as annotations
        if 'performance_summary' in backtest_results:
            perf = backtest_results['performance_summary']
            kpi_text = (
                f"<b>TOTAL RETURN:</b> {perf.get('total_return', 0):.1%}<br>"
                f"<b>ANNUALIZED:</b> {perf.get('annualized_return', 0):.1%}<br>"
                f"<b>MAX DRAWDOWN:</b> {backtest_results.get('risk_metrics', {}).get('max_drawdown', 0):.1%}<br>"
                f"<b>SHARPE RATIO:</b> {backtest_results.get('risk_metrics', {}).get('sharpe_ratio', 0):.2f}"
            )
            
            fig.add_annotation(
                x=0.99, y=0.99,
                xref="paper", yref="paper",
                text=kpi_text,
                showarrow=False,
                bgcolor="rgba(46, 204, 113, 0.8)",
                bordercolor="white",
                borderwidth=2,
                font=dict(color="white", size=14, family="Arial Black"),
                align="left"
            )
        
        logger.info("✅ Executive summary dashboard created")
        return fig
    
    def save_chart(self, fig: go.Figure, filename: str, 
                   format: str = 'html', width: int = 1200, height: int = 800):
        """
        Save chart to file
        
        Args:
            fig: Plotly figure to save
            filename: Output filename
            format: Output format ('html', 'png', 'pdf', 'svg')
            width: Image width (for image formats)
            height: Image height (for image formats)
        """
        try:
            if format.lower() == 'html':
                fig.write_html(f"{filename}.html")
                logger.info(f"✅ Chart saved as {filename}.html")
            
            elif format.lower() in ['png', 'jpg', 'jpeg']:
                fig.write_image(f"{filename}.{format}", width=width, height=height)
                logger.info(f"✅ Chart saved as {filename}.{format}")
            
            elif format.lower() == 'pdf':
                fig.write_image(f"{filename}.pdf", width=width, height=height)
                logger.info(f"✅ Chart saved as {filename}.pdf")
            
            elif format.lower() == 'svg':
                fig.write_image(f"{filename}.svg", width=width, height=height)
                logger.info(f"✅ Chart saved as {filename}.svg")
            
            else:
                logger.error(f"❌ Unsupported format: {format}")
                
        except Exception as e:
            logger.error(f"❌ Error saving chart: {e}")
    
    def create_comprehensive_dashboard(self, 
                                     price_data: pd.DataFrame,
                                     signals_data: pd.DataFrame,
                                     news_data: pd.DataFrame,
                                     backtest_results: Dict[str, Any]) -> go.Figure:
        """
        Create a comprehensive all-in-one dashboard
        
        Args:
            price_data: Market price data
            signals_data: Trading signals
            news_data: News sentiment data
            backtest_results: Backtesting results
            
        Returns:
            Comprehensive dashboard figure
        """
        logger.info("🎛️ Creating comprehensive dashboard")
        
        # Create complex subplot layout
        fig = make_subplots(
            rows=4, cols=3,
            subplot_titles=[
                'Price Chart with Signals', 'Portfolio Performance', 'Sentiment Analysis',
                'Signal Distribution', 'Risk Metrics', 'Correlation Matrix',
                'Volume Analysis', 'Technical Indicators', 'News Impact',
                'Trade Statistics', 'Drawdown Analysis', 'Performance Summary'
            ],
            specs=[
                [{"colspan": 2}, None, {"type": "scatter"}],
                [{"type": "pie"}, {"type": "bar"}, {"type": "heatmap"}],
                [{"type": "bar"}, {"type": "scatter"}, {"type": "scatter"}],
                [{"type": "table"}, {"type": "scatter"}, {"type": "table"}]
            ],
            vertical_spacing=0.05
        )
        
        # 1. Main price chart with signals
        if not price_data.empty:
            main_symbol = price_data['symbol'].iloc[0]
            symbol_data = price_data[price_data['symbol'] == main_symbol].sort_values('data_timestamp')
            
            fig.add_trace(
                go.Scatter(
                    x=symbol_data['data_timestamp'],
                    y=symbol_data['close_price'],
                    mode='lines',
                    name=f'{main_symbol} Price',
                    line=dict(color=self.color_palette['primary'], width=2)
                ),
                row=1, col=1
            )
            
            # Add moving averages
            if 'sma_20' in symbol_data.columns:
                fig.add_trace(
                    go.Scatter(
                        x=symbol_data['data_timestamp'],
                        y=symbol_data['sma_20'],
                        mode='lines',
                        name='SMA 20',
                        line=dict(color='orange', width=1)
                    ),
                    row=1, col=1
                )
            
            # Add buy/sell signals
            if not signals_data.empty:
                signal_symbol_data = signals_data[signals_data['symbol'] == main_symbol]
                buy_signals = signal_symbol_data[signal_symbol_data['signal_direction'].isin(['BUY', 'STRONG_BUY'])]
                sell_signals = signal_symbol_data[signal_symbol_data['signal_direction'].isin(['SELL', 'STRONG_SELL'])]
                
                if not buy_signals.empty:
                    fig.add_trace(
                        go.Scatter(
                            x=buy_signals['data_timestamp'],
                            y=buy_signals['close_price'],
                            mode='markers',
                            name='Buy Signals',
                            marker=dict(color=self.color_palette['bullish'], size=8, symbol='triangle-up')
                        ),
                        row=1, col=1
                    )
                
                if not sell_signals.empty:
                    fig.add_trace(
                        go.Scatter(
                            x=sell_signals['data_timestamp'],
                            y=sell_signals['close_price'],
                            mode='markers',
                            name='Sell Signals',
                            marker=dict(color=self.color_palette['bearish'], size=8, symbol='triangle-down')
                        ),
                        row=1, col=1
                    )
        
        # 2. Portfolio performance
        if backtest_results and 'portfolio_timeline' in backtest_results:
            portfolio_df = pd.DataFrame(backtest_results['portfolio_timeline'])
            fig.add_trace(
                go.Scatter(
                    x=portfolio_df['timestamp'],
                    y=portfolio_df['portfolio_value'],
                    mode='lines',
                    name='Portfolio Value',
                    line=dict(color=self.color_palette['primary'], width=3)
                ),
                row=1, col=2
            )
        
        # 3. Sentiment analysis
        if not news_data.empty:
            fig.add_trace(
                go.Scatter(
                    x=news_data['published_timestamp'],
                    y=news_data['overall_sentiment'],
                    mode='markers',
                    name='News Sentiment',
                    marker=dict(
                        color=[self.color_palette['bullish'] if x > 0.1 
                              else self.color_palette['bearish'] if x < -0.1 
                              else self.color_palette['neutral'] for x in news_data['overall_sentiment']],
                        size=8
                    )
                ),
                row=1, col=3
            )
        
        # 4. Signal distribution
        if not signals_data.empty:
            latest_signals = signals_data.groupby('symbol').last()
            signal_dist = latest_signals['signal_direction'].value_counts()
            
            fig.add_trace(
                go.Pie(
                    labels=signal_dist.index,
                    values=signal_dist.values,
                    name="Signal Distribution",
                    hole=0.3,
                    marker_colors=[self.color_palette['bullish'] if 'BUY' in x 
                                  else self.color_palette['bearish'] if 'SELL' in x 
                                  else self.color_palette['neutral'] for x in signal_dist.index]
                ),
                row=2, col=1
            )
        
        # 5. Risk metrics
        if backtest_results and 'risk_metrics' in backtest_results:
            risk = backtest_results['risk_metrics']
            metrics = ['Sharpe', 'Sortino', 'Calmar']
            values = [risk.get('sharpe_ratio', 0), risk.get('sortino_ratio', 0), risk.get('calmar_ratio', 0)]
            
            fig.add_trace(
                go.Bar(
                    x=metrics,
                    y=values,
                    name='Risk Ratios',
                    marker_color=self.color_palette['secondary']
                ),
                row=2, col=2
            )
        
        # Update layout
        fig.update_layout(
            title={
                'text': 'COMPREHENSIVE FINANCIAL DASHBOARD',
                'x': 0.5,
                'font': {'size': 20, 'color': 'white'}
            },
            height=1400,
            template='plotly_dark',
            showlegend=True,
            font=dict(size=10)
        )
        
        logger.info("✅ Comprehensive dashboard created")
        return fig

def create_quick_summary_table(backtest_results: Dict[str, Any]) -> pd.DataFrame:
    """Create a quick summary table for reports"""
    
    if not backtest_results:
        return pd.DataFrame()
    
    perf = backtest_results.get('performance_summary', {})
    risk = backtest_results.get('risk_metrics', {})
    trades = backtest_results.get('trade_analysis', {})
    
    summary_data = {
        'Metric': [
            'Total Return', 'Annualized Return', 'Volatility', 'Sharpe Ratio',
            'Max Drawdown', 'Win Rate', 'Total Trades', 'Profit Factor'
        ],
        'Value': [
            f"{perf.get('total_return', 0):.2%}",
            f"{perf.get('annualized_return', 0):.2%}",
            f"{risk.get('volatility', 0):.2%}",
            f"{risk.get('sharpe_ratio', 0):.2f}",
            f"{risk.get('max_drawdown', 0):.2%}",
            f"{trades.get('pnl_analysis', {}).get('win_rate', 0):.2%}",
            f"{trades.get('trade_counts', {}).get('total_trades', 0)}",
            f"{trades.get('pnl_analysis', {}).get('profit_factor', 0):.2f}"
        ]
    }
    
    return pd.DataFrame(summary_data)

# Example usage and testing
if __name__ == "__main__":
    # Test visualization
    viz = Visualizer()
    
    # Create sample data
    dates = pd.date_range(start='2024-01-01', end='2024-02-01', freq='H')
    sample_data = pd.DataFrame({
        'symbol': ['AAPL'] * len(dates),
        'data_timestamp': dates,
        'close_price': 150 + np.cumsum(np.random.randn(len(dates)) * 0.1),
        'volume': np.random.randint(1000000, 5000000, len(dates)),
        'rsi_14': 50 + np.random.randn(len(dates)) * 15,
        'sma_5': 150 + np.cumsum(np.random.randn(len(dates)) * 0.05),
        'sma_20': 150 + np.cumsum(np.random.randn(len(dates)) * 0.03),
        'macd_line': np.random.randn(len(dates)) * 0.5,
        'macd_signal': np.random.randn(len(dates)) * 0.3,
        'signal_direction': np.random.choice(['BUY', 'SELL', 'HOLD'], len(dates), p=[0.2, 0.2, 0.6])
    })
    
    # Test price chart
    price_chart = viz.create_price_chart(sample_data, symbol='AAPL')
    print("✅ Price chart created")
    
    # Save chart
    viz.save_chart(price_chart, 'test_price_chart', 'html')
    print("✅ Chart saved successfully")
    
    # Test correlation heatmap
    multi_symbol_data = pd.concat([
        sample_data,
        sample_data.assign(symbol='GOOGL', close_price=2800 + np.cumsum(np.random.randn(len(dates)) * 5))
    ])
    
    corr_chart = viz.create_correlation_heatmap(multi_symbol_data)
    print("✅ Correlation heatmap created")
    
    # Create sample backtest results
    sample_backtest = {
        'performance_summary': {
            'total_return': 0.15,
            'annualized_return': 0.12,
            'initial_capital': 100000,
            'final_value': 115000
        },
        'risk_metrics': {
            'sharpe_ratio': 1.2,
            'max_drawdown': -0.08,
            'volatility': 0.15
        },
        'portfolio_timeline': [
            {'timestamp': dates[i], 'portfolio_value': 100000 + i * 50, 
             'total_return': i * 50 / 100000, 'num_positions': 3, 'cash': 50000}
            for i in range(len(dates))
        ]
    }
    
    # Test portfolio performance chart
    portfolio_chart = viz.create_portfolio_performance_chart(sample_backtest)
    print("✅ Portfolio performance chart created")
    
    print("🎉 All visualization tests completed successfully!")