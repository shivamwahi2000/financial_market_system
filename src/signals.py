"""
Trading Signals Module
=====================
Advanced signal generation combining technical analysis and sentiment
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any, Union
from .config import Config
from .snowflake_ops import SnowflakeOperations
from .analytics import TechnicalAnalytics

# Set up logging
logging.basicConfig(level=getattr(logging, Config.LOG_LEVEL), format=Config.LOG_FORMAT)
logger = logging.getLogger(__name__)

class SignalGenerator:
    """
    Advanced trading signal generation system
    """
    
    def __init__(self, snowflake_ops: Optional[SnowflakeOperations] = None):
        self.config = Config()
        self.sf_ops = snowflake_ops
        self.analytics = TechnicalAnalytics(snowflake_ops)
        
    def generate_technical_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Generate signals based on technical indicators
        
        Args:
            df: DataFrame with technical indicators
            
        Returns:
            DataFrame with technical signals
        """
        logger.info("📊 Generating technical signals")
        
        if df.empty:
            logger.warning("⚠️ Empty DataFrame provided")
            return pd.DataFrame()
        
        signals_df = df.copy()
        
        # Initialize signal columns
        signals_df['technical_signal'] = 0.0  # -1 to 1 scale
        signals_df['signal_strength'] = 0.0   # 0 to 1 confidence
        signals_df['signal_components'] = ''   # Description of signal components
        
        # Process each symbol - handle both uppercase and lowercase column names
        symbol_col = 'SYMBOL' if 'SYMBOL' in signals_df.columns else 'symbol'
        for symbol in signals_df[symbol_col].unique():
            mask = signals_df[symbol_col] == symbol
            symbol_data = signals_df[mask].copy()
            
            # Calculate individual signal components
            symbol_data = self._calculate_trend_signals(symbol_data)
            symbol_data = self._calculate_momentum_signals(symbol_data)
            symbol_data = self._calculate_mean_reversion_signals(symbol_data)
            symbol_data = self._calculate_volume_signals(symbol_data)
            symbol_data = self._calculate_breakout_signals(symbol_data)
            
            # Combine signals with weights
            symbol_data = self._combine_technical_signals(symbol_data)
            
            # Update main dataframe
            signals_df.loc[mask] = symbol_data
        
        logger.info(f"✅ Generated technical signals for {len(signals_df)} records")
        return signals_df
    
    def _calculate_trend_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate trend-following signals"""
        
        # Moving Average Crossovers
        df['ma_cross_signal'] = 0.0
        
        # Golden Cross (SMA5 > SMA20)
        golden_cross = (df['sma_5'] > df['sma_20']) & (df['sma_5'].shift(1) <= df['sma_20'].shift(1))
        df.loc[golden_cross, 'ma_cross_signal'] = 1.0
        
        # Death Cross (SMA5 < SMA20)
        death_cross = (df['sma_5'] < df['sma_20']) & (df['sma_5'].shift(1) >= df['sma_20'].shift(1))
        df.loc[death_cross, 'ma_cross_signal'] = -1.0
        
        # Trend Strength Signal
        df['trend_signal'] = 0.0
        
        # Strong uptrend
        strong_up = (df['sma_5'] > df['sma_20']) & (df['sma_20'] > df['sma_50']) & (df['trend_strength'] > 0.02)
        df.loc[strong_up, 'trend_signal'] = 0.8
        
        # Strong downtrend
        strong_down = (df['sma_5'] < df['sma_20']) & (df['sma_20'] < df['sma_50']) & (df['trend_strength'] > 0.02)
        df.loc[strong_down, 'trend_signal'] = -0.8
        
        # Weak trend
        weak_trend = df['trend_strength'] < 0.01
        df.loc[weak_trend, 'trend_signal'] = 0.0
        
        # MACD Signal
        df['macd_signal_strength'] = 0.0
        
        # MACD bullish
        macd_bull = (df['macd_line'] > df['macd_signal']) & (df['macd_histogram'] > 0)
        df.loc[macd_bull, 'macd_signal_strength'] = 0.6
        
        # MACD bearish
        macd_bear = (df['macd_line'] < df['macd_signal']) & (df['macd_histogram'] < 0)
        df.loc[macd_bear, 'macd_signal_strength'] = -0.6
        
        return df
    
    def _calculate_momentum_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate momentum-based signals"""
        
        # RSI Signals
        df['rsi_signal'] = 0.0
        
        # RSI Oversold (potential buy)
        rsi_oversold = df['rsi_14'] < self.config.SIGNAL_THRESHOLDS['rsi_oversold']
        df.loc[rsi_oversold, 'rsi_signal'] = 0.7
        
        # RSI Overbought (potential sell)
        rsi_overbought = df['rsi_14'] > self.config.SIGNAL_THRESHOLDS['rsi_overbought']
        df.loc[rsi_overbought, 'rsi_signal'] = -0.7
        
        # RSI Divergence
        df['rsi_divergence'] = 0.0
        
        # Bullish divergence (price down, RSI up)
        price_lower = df['close_price'] < df['close_price'].shift(5)
        rsi_higher = df['rsi_14'] > df['rsi_14'].shift(5)
        bull_divergence = price_lower & rsi_higher & (df['rsi_14'] < 40)
        df.loc[bull_divergence, 'rsi_divergence'] = 0.8
        
        # Bearish divergence (price up, RSI down)
        price_higher = df['close_price'] > df['close_price'].shift(5)
        rsi_lower = df['rsi_14'] < df['rsi_14'].shift(5)
        bear_divergence = price_higher & rsi_lower & (df['rsi_14'] > 60)
        df.loc[bear_divergence, 'rsi_divergence'] = -0.8
        
        # Stochastic Signals
        df['stoch_signal'] = 0.0
        
        # Stochastic oversold
        stoch_oversold = (df['stoch_k'] < 20) & (df['stoch_d'] < 20)
        df.loc[stoch_oversold, 'stoch_signal'] = 0.5
        
        # Stochastic overbought
        stoch_overbought = (df['stoch_k'] > 80) & (df['stoch_d'] > 80)
        df.loc[stoch_overbought, 'stoch_signal'] = -0.5
        
        return df
    
    def _calculate_mean_reversion_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate mean reversion signals"""
        
        # Bollinger Bands Signals
        df['bb_signal'] = 0.0
        
        # Price below lower band (potential buy)
        below_lower = df['close_price'] < df['bollinger_lower']
        df.loc[below_lower, 'bb_signal'] = 0.6
        
        # Price above upper band (potential sell)
        above_upper = df['close_price'] > df['bollinger_upper']
        df.loc[above_upper, 'bb_signal'] = -0.6
        
        # Bollinger Band squeeze (volatility contraction)
        df['bb_squeeze_signal'] = 0.0
        
        # Squeeze followed by expansion
        current_width = df['bollinger_width']
        avg_width = df['bollinger_width'].rolling(20).mean()
        squeeze = current_width < 0.8 * avg_width
        
        # After squeeze, direction matters
        expansion = current_width > current_width.shift(1)
        price_above_mid = df['close_price'] > df['bb_middle']
        
        squeeze_bull = squeeze.shift(1) & expansion & price_above_mid
        squeeze_bear = squeeze.shift(1) & expansion & ~price_above_mid
        
        df.loc[squeeze_bull, 'bb_squeeze_signal'] = 0.7
        df.loc[squeeze_bear, 'bb_squeeze_signal'] = -0.7
        
        # Support/Resistance Signals
        df['sr_signal'] = 0.0
        
        # Bounce off support
        near_support = (df['close_price'] - df['support_level']) / df['close_price'] < 0.02
        price_rising = df['close_price'] > df['close_price'].shift(1)
        support_bounce = near_support & price_rising
        df.loc[support_bounce, 'sr_signal'] = 0.6
        
        # Rejection at resistance
        near_resistance = (df['resistance_level'] - df['close_price']) / df['close_price'] < 0.02
        price_falling = df['close_price'] < df['close_price'].shift(1)
        resistance_reject = near_resistance & price_falling
        df.loc[resistance_reject, 'sr_signal'] = -0.6
        
        return df
    
    def _calculate_volume_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate volume-based signals"""
        
        # Volume Confirmation
        df['volume_signal'] = 0.0
        
        # High volume with price increase
        volume_spike = df['volume_ratio'] > self.config.SIGNAL_THRESHOLDS['volume_spike_threshold']
        price_up = df['close_price'] > df['close_price'].shift(1)
        volume_bull = volume_spike & price_up
        df.loc[volume_bull, 'volume_signal'] = 0.5
        
        # High volume with price decrease
        price_down = df['close_price'] < df['close_price'].shift(1)
        volume_bear = volume_spike & price_down
        df.loc[volume_bear, 'volume_signal'] = -0.5
        
        # Volume Trend
        df['volume_trend_signal'] = 0.0
        
        # Rising volume trend
        volume_increasing = df['volume_sma_20'] > df['volume_sma_20'].shift(5)
        df.loc[volume_increasing, 'volume_trend_signal'] = 0.3
        
        # Declining volume trend
        volume_decreasing = df['volume_sma_20'] < df['volume_sma_20'].shift(5)
        df.loc[volume_decreasing, 'volume_trend_signal'] = -0.2
        
        # On-Balance Volume Signal
        df['obv_signal'] = 0.0
        
        # OBV trending up
        obv_rising = df['obv'] > df['obv'].rolling(10).mean()
        df.loc[obv_rising, 'obv_signal'] = 0.3
        
        # OBV trending down
        obv_falling = df['obv'] < df['obv'].rolling(10).mean()
        df.loc[obv_falling, 'obv_signal'] = -0.3
        
        return df
    
    def _calculate_breakout_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate breakout signals"""
        
        # Price Breakouts
        df['breakout_signal'] = 0.0
        
        # Breakout above resistance
        resistance_break = (df['close_price'] > df['resistance_level']) & \
                          (df['close_price'].shift(1) <= df['resistance_level'].shift(1))
        df.loc[resistance_break, 'breakout_signal'] = 0.8
        
        # Breakdown below support
        support_break = (df['close_price'] < df['support_level']) & \
                       (df['close_price'].shift(1) >= df['support_level'].shift(1))
        df.loc[support_break, 'breakout_signal'] = -0.8
        
        # ATR-based breakout
        df['atr_breakout_signal'] = 0.0
        
        # High ATR expansion (volatility breakout)
        atr_expansion = df['atr_14'] > df['atr_14'].rolling(20).mean() * 1.5
        df.loc[atr_expansion, 'atr_breakout_signal'] = 0.4
        
        # Gap Signals
        df['gap_signal'] = 0.0
        
        # Gap up with volume
        gap_up = df['gap_up'] & (df['volume_ratio'] > 1.5)
        df.loc[gap_up, 'gap_signal'] = 0.6
        
        # Gap down with volume
        gap_down = df['gap_down'] & (df['volume_ratio'] > 1.5)
        df.loc[gap_down, 'gap_signal'] = -0.6
        
        return df
    
    def _combine_technical_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Combine all technical signals with weights"""
        
        # Define signal weights
        weights = {
            'trend_signal': 0.25,
            'ma_cross_signal': 0.15,
            'macd_signal_strength': 0.15,
            'rsi_signal': 0.10,
            'rsi_divergence': 0.10,
            'bb_signal': 0.08,
            'bb_squeeze_signal': 0.05,
            'volume_signal': 0.08,
            'breakout_signal': 0.04
        }
        
        # Calculate weighted signal
        df['technical_signal'] = 0.0
        signal_components = []
        
        for signal_col, weight in weights.items():
            if signal_col in df.columns:
                df['technical_signal'] += df[signal_col] * weight
                
                # Track active components
                active_signals = df[df[signal_col] != 0][signal_col]
                if not active_signals.empty:
                    signal_components.append(f"{signal_col}({weight})")
        
        # Normalize to [-1, 1] range
        df['technical_signal'] = np.clip(df['technical_signal'], -1, 1)
        
        # Calculate signal strength (confidence)
        df['signal_strength'] = np.abs(df['technical_signal'])
        
        # Create signal components description
        df['signal_components'] = ', '.join(signal_components) if signal_components else 'none'
        
        return df
    
    def generate_sentiment_signals(self, technical_df: pd.DataFrame, 
                                 news_df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        """
        Generate signals based on news sentiment
        
        Args:
            technical_df: DataFrame with technical analysis
            news_df: DataFrame with processed news and sentiment
            
        Returns:
            DataFrame with sentiment signals added
        """
        logger.info("📰 Generating sentiment signals")
        
        signals_df = technical_df.copy()
        signals_df['sentiment_signal'] = 0.0
        signals_df['sentiment_strength'] = 0.0
        signals_df['sentiment_components'] = ''
        
        if news_df is None or news_df.empty:
            logger.warning("⚠️ No news data available for sentiment analysis")
            return signals_df
        
        # Process sentiment for each symbol
        for symbol in signals_df['symbol'].unique():
            symbol_mask = signals_df['symbol'] == symbol
            
            # Get recent news for this symbol
            symbol_news = self._get_symbol_news(news_df, symbol)
            
            if symbol_news.empty:
                continue
            
            # Calculate sentiment metrics
            sentiment_metrics = self._calculate_sentiment_metrics(symbol_news)
            
            # Apply sentiment to all records for this symbol
            signals_df.loc[symbol_mask, 'sentiment_signal'] = sentiment_metrics['overall_sentiment']
            signals_df.loc[symbol_mask, 'sentiment_strength'] = sentiment_metrics['confidence']
            signals_df.loc[symbol_mask, 'sentiment_components'] = sentiment_metrics['components']
        
        logger.info("✅ Sentiment signals generated")
        return signals_df
    
    def _get_symbol_news(self, news_df: pd.DataFrame, symbol: str, 
                        hours_back: int = 24) -> pd.DataFrame:
        """Get recent news for a specific symbol"""
        
        cutoff_time = datetime.now() - timedelta(hours=hours_back)
        
        # Filter news by symbol and recency
        symbol_news = news_df[
            (news_df['published_timestamp'] >= cutoff_time) &
            (news_df['affected_symbols'].str.contains(symbol, na=False))
        ].copy()
        
        return symbol_news.sort_values('published_timestamp', ascending=False)
    
    def _calculate_sentiment_metrics(self, news_df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate aggregated sentiment metrics from news"""
        
        if news_df.empty:
            return {
                'overall_sentiment': 0.0,
                'confidence': 0.0,
                'components': 'no_news'
            }
        
        # Weight recent news more heavily
        news_df['age_hours'] = (datetime.now() - news_df['published_timestamp']).dt.total_seconds() / 3600
        news_df['time_weight'] = np.exp(-news_df['age_hours'] / 12)  # Half-life of 12 hours
        
        # Calculate weighted sentiment
        weighted_sentiment = (news_df['overall_sentiment'] * news_df['time_weight']).sum() / news_df['time_weight'].sum()
        
        # Calculate confidence based on consistency and volume
        sentiment_std = news_df['overall_sentiment'].std()
        confidence = (1 / (1 + sentiment_std)) * min(1.0, len(news_df) / 5)  # Max confidence with 5+ articles
        
        # Components description
        components = []
        if len(news_df) > 0:
            components.append(f"{len(news_df)}_articles")
            
            positive_count = (news_df['overall_sentiment'] > 0.1).sum()
            negative_count = (news_df['overall_sentiment'] < -0.1).sum()
            
            if positive_count > negative_count:
                components.append("positive_bias")
            elif negative_count > positive_count:
                components.append("negative_bias")
            else:
                components.append("mixed_sentiment")
        
        return {
            'overall_sentiment': np.clip(weighted_sentiment, -1, 1),
            'confidence': confidence,
            'components': '_'.join(components)
        }
    
    def generate_combined_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Combine technical and sentiment signals
        
        Args:
            df: DataFrame with both technical and sentiment signals
            
        Returns:
            DataFrame with final combined signals
        """
        logger.info("🎯 Generating combined signals")
        
        signals_df = df.copy()
        
        # Combine signals with weights
        technical_weight = 0.7
        sentiment_weight = 0.3
        
        signals_df['combined_signal'] = (
            signals_df['technical_signal'] * technical_weight +
            signals_df['sentiment_signal'] * sentiment_weight
        )
        
        # Calculate combined confidence
        signals_df['combined_confidence'] = np.sqrt(
            (signals_df['signal_strength'] ** 2 * technical_weight) +
            (signals_df['sentiment_strength'] ** 2 * sentiment_weight)
        )
        
        # Generate trading recommendations
        signals_df = self._generate_trading_recommendations(signals_df)
        
        # Calculate signal quality score
        signals_df = self._calculate_signal_quality(signals_df)
        
        logger.info("✅ Combined signals generated")
        return signals_df
    
    def prepare_signals_for_database(self, signals_df: pd.DataFrame) -> pd.DataFrame:
        """
        Prepare signals DataFrame to match the gold_trading_signals schema
        
        Args:
            signals_df: DataFrame with generated signals
            
        Returns:
            DataFrame with schema matching the database table
        """
        if signals_df.empty:
            return signals_df
            
        # Create a new DataFrame with database schema
        import uuid
        db_signals = pd.DataFrame()
        
        # Generate signal_id (UUID equivalent) 
        db_signals['signal_id'] = [str(uuid.uuid4()) for _ in range(len(signals_df))]
        
        # Required columns
        db_signals['symbol'] = signals_df['symbol']
        db_signals['signal_timestamp'] = signals_df['data_timestamp'] if 'data_timestamp' in signals_df.columns else pd.Timestamp.now()
        
        # Signal classification
        db_signals['signal_type'] = 'HYBRID'  # Since we combine technical + sentiment
        db_signals['signal_strategy'] = 'MULTI_FACTOR_ANALYSIS'
        db_signals['signal_direction'] = signals_df['signal_direction'] if 'signal_direction' in signals_df.columns else 'HOLD'
        
        # Signal strength and confidence
        db_signals['raw_signal_strength'] = signals_df['combined_signal'] if 'combined_signal' in signals_df.columns else 0.0
        db_signals['adjusted_signal_strength'] = signals_df['combined_signal'] if 'combined_signal' in signals_df.columns else 0.0
        db_signals['confidence_level'] = signals_df['combined_confidence'] if 'combined_confidence' in signals_df.columns else 0.0
        db_signals['conviction_tier'] = signals_df['conviction_level'] if 'conviction_level' in signals_df.columns else 'MEDIUM'
        
        # Multi-factor components
        db_signals['technical_score'] = signals_df['technical_signal'] if 'technical_signal' in signals_df.columns else 0.0
        db_signals['sentiment_score'] = signals_df['sentiment_signal'] if 'sentiment_signal' in signals_df.columns else 0.0
        
        # Default values for required fields
        db_signals['fundamental_score'] = 0.0  # Not implemented yet
        db_signals['news_sentiment'] = signals_df['sentiment_signal'] if 'sentiment_signal' in signals_df.columns else 0.0
        db_signals['social_sentiment'] = 0.0  # Not implemented
        db_signals['analyst_sentiment'] = 0.0  # Not implemented
        db_signals['sentiment_momentum'] = 0.0  # Not implemented
        
        # Risk metrics - default values
        db_signals['volatility_risk'] = 0.5
        db_signals['liquidity_risk'] = 0.3
        db_signals['correlation_risk'] = 0.4
        db_signals['concentration_risk'] = 0.3
        db_signals['var_1d_95'] = -0.02  # Default 2% VaR
        db_signals['expected_shortfall'] = -0.03  # Default 3% ES
        
        # Trade recommendations - default values
        db_signals['recommended_weight'] = 0.05  # 5% default position
        db_signals['max_position_size'] = 0.20   # 20% max
        db_signals['target_entry_price'] = None
        db_signals['stop_loss_price'] = None
        db_signals['take_profit_price'] = None
        db_signals['expected_holding_period'] = 'MEDIUM_TERM'
        
        # Performance tracking - default values
        db_signals['historical_accuracy'] = 0.6  # 60% default
        db_signals['avg_return'] = 0.02  # 2% average return
        db_signals['win_rate'] = 0.55  # 55% win rate
        db_signals['signal_sharpe_ratio'] = 1.0
        db_signals['max_drawdown'] = 0.1  # 10% max drawdown
        
        # Signal lifecycle
        db_signals['signal_status'] = 'ACTIVE'
        db_signals['created_timestamp'] = pd.Timestamp.now()
        db_signals['expiry_timestamp'] = pd.Timestamp.now() + pd.Timedelta(days=7)  # 7-day expiry
        db_signals['last_updated'] = pd.Timestamp.now()
        
        # Model metadata
        db_signals['model_version'] = 'v1.0'
        db_signals['model_confidence'] = signals_df['signal_quality'] if 'signal_quality' in signals_df.columns else 0.8
        
        # Performance optimization
        db_signals['signal_date'] = pd.to_datetime(db_signals['signal_timestamp']).dt.date
        
        return db_signals
    
    def _generate_trading_recommendations(self, df: pd.DataFrame) -> pd.DataFrame:
        """Generate specific trading recommendations"""
        
        # Signal direction
        conditions = [
            df['combined_signal'] > 0.3,   # Strong buy
            df['combined_signal'] > 0.1,   # Buy
            df['combined_signal'] < -0.3,  # Strong sell
            df['combined_signal'] < -0.1,  # Sell
        ]
        choices = ['STRONG_BUY', 'BUY', 'STRONG_SELL', 'SELL']
        df['signal_direction'] = np.select(conditions, choices, default='HOLD')
        
        # Conviction level
        conviction_conditions = [
            df['combined_confidence'] > 0.8,
            df['combined_confidence'] > 0.6,
            df['combined_confidence'] > 0.4,
        ]
        conviction_choices = ['HIGH', 'MEDIUM', 'LOW']
        df['conviction_level'] = np.select(conviction_conditions, conviction_choices, default='VERY_LOW')
        
        # Position sizing recommendation
        df['recommended_position_size'] = np.clip(
            df['combined_confidence'] * self.config.BACKTEST_CONFIG['max_position_size'],
            0, self.config.BACKTEST_CONFIG['max_position_size']
        )
        
        # Risk management levels
        df['stop_loss_pct'] = np.where(
            df['signal_direction'].isin(['BUY', 'STRONG_BUY']),
            -0.05,  # 5% stop loss for long positions
            0.05    # 5% stop loss for short positions
        )
        
        df['take_profit_pct'] = np.where(
            df['signal_direction'].isin(['BUY', 'STRONG_BUY']),
            0.10,   # 10% take profit for long positions
            -0.10   # 10% take profit for short positions
        )
        
        return df
    
    def _calculate_signal_quality(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate overall signal quality score"""
        
        quality_factors = []
        
        # Technical signal strength
        quality_factors.append(df['signal_strength'])
        
        # Sentiment confidence
        quality_factors.append(df['sentiment_strength'])
        
        # Volume confirmation
        if 'volume_ratio' in df.columns:
            volume_confirmation = np.clip(df['volume_ratio'] / 2, 0, 1)
            quality_factors.append(volume_confirmation)
        
        # Trend alignment
        if 'trend_direction' in df.columns:
            trend_alignment = np.where(
                ((df['combined_signal'] > 0) & (df['trend_direction'] == 'BULLISH')) |
                ((df['combined_signal'] < 0) & (df['trend_direction'] == 'BEARISH')),
                1.0, 0.5
            )
            quality_factors.append(trend_alignment)
        
        # Volatility consideration (lower quality in high volatility)
        if 'volatility_20' in df.columns:
            volatility_factor = 1 - np.clip(df['volatility_20'] / 0.5, 0, 0.5)
            quality_factors.append(volatility_factor)
        
        # Calculate overall quality
        if quality_factors:
            df['signal_quality'] = np.mean(quality_factors, axis=0)
        else:
            df['signal_quality'] = 0.5
        
        return df
    
    def generate_portfolio_signals(self, individual_signals: pd.DataFrame) -> pd.DataFrame:
        """
        Generate portfolio-level signals and recommendations
        
        Args:
            individual_signals: DataFrame with individual stock signals
            
        Returns:
            DataFrame with portfolio-level analysis
        """
        logger.info("📊 Generating portfolio signals")
        
        # Get latest signals for each symbol
        latest_signals = individual_signals.groupby('symbol').last().reset_index()
        
        # Portfolio analysis
        portfolio_analysis = {
            'timestamp': datetime.now(),
            'total_symbols': len(latest_signals),
            'buy_signals': len(latest_signals[latest_signals['signal_direction'].isin(['BUY', 'STRONG_BUY'])]),
            'sell_signals': len(latest_signals[latest_signals['signal_direction'].isin(['SELL', 'STRONG_SELL'])]),
            'hold_signals': len(latest_signals[latest_signals['signal_direction'] == 'HOLD']),
            'avg_signal_strength': latest_signals['combined_signal'].mean(),
            'avg_confidence': latest_signals['combined_confidence'].mean(),
            'high_conviction_signals': len(latest_signals[latest_signals['conviction_level'] == 'HIGH'])
        }
        
        # Market sentiment
        portfolio_analysis['market_sentiment'] = 'NEUTRAL'
        if portfolio_analysis['avg_signal_strength'] > 0.2:
            portfolio_analysis['market_sentiment'] = 'BULLISH'
        elif portfolio_analysis['avg_signal_strength'] < -0.2:
            portfolio_analysis['market_sentiment'] = 'BEARISH'
        
        # Risk assessment
        portfolio_analysis['risk_level'] = 'MEDIUM'
        if latest_signals['volatility_20'].mean() > 0.3:
            portfolio_analysis['risk_level'] = 'HIGH'
        elif latest_signals['volatility_20'].mean() < 0.15:
            portfolio_analysis['risk_level'] = 'LOW'
        
        # Top recommendations
        top_buys = latest_signals[latest_signals['signal_direction'].isin(['BUY', 'STRONG_BUY'])]\
                                .nlargest(3, 'combined_confidence')['symbol'].tolist()
        
        top_sells = latest_signals[latest_signals['signal_direction'].isin(['SELL', 'STRONG_SELL'])]\
                                 .nlargest(3, 'combined_confidence')['symbol'].tolist()
        
        portfolio_analysis['top_buy_recommendations'] = top_buys
        portfolio_analysis['top_sell_recommendations'] = top_sells
        
        # Convert to DataFrame for consistency
        portfolio_df = pd.DataFrame([portfolio_analysis])
        
        logger.info("✅ Portfolio signals generated")
        return portfolio_df
    
    def get_signal_summary(self, signals_df: pd.DataFrame) -> Dict[str, Any]:
        """
        Get comprehensive signal summary
        
        Args:
            signals_df: DataFrame with generated signals
            
        Returns:
            Summary statistics
        """
        if signals_df.empty:
            return {}
        
        latest_signals = signals_df.groupby('symbol').last()
        
        summary = {
            'total_signals': len(latest_signals),
            'signal_distribution': latest_signals['signal_direction'].value_counts().to_dict(),
            'avg_signal_strength': latest_signals['combined_signal'].mean(),
            'avg_confidence': latest_signals['combined_confidence'].mean(),
            'conviction_distribution': latest_signals['conviction_level'].value_counts().to_dict(),
            'high_quality_signals': len(latest_signals[latest_signals['signal_quality'] > 0.7]),
            'symbols_analyzed': latest_signals.index.tolist()
        }
        
        # Top performers
        if 'combined_confidence' in latest_signals.columns:
            top_signals = latest_signals.nlargest(5, 'combined_confidence')
            summary['top_confidence_signals'] = [
                {
                    'symbol': idx,
                    'direction': row['signal_direction'],
                    'confidence': row['combined_confidence'],
                    'signal_strength': row['combined_signal']
                }
                for idx, row in top_signals.iterrows()
            ]
        
        logger.info("✅ Signal summary generated")
        return summary

# Example usage and testing
if __name__ == "__main__":
    # Test signal generation
    signal_gen = SignalGenerator()
    
    # Create sample data with technical indicators
    dates = pd.date_range(start='2024-01-01', end='2024-02-01', freq='H')
    sample_data = pd.DataFrame({
        'symbol': ['AAPL'] * len(dates),
        'data_timestamp': dates,
        'close_price': 150 + np.cumsum(np.random.randn(len(dates)) * 0.1),
        'high_price': 150 + np.cumsum(np.random.randn(len(dates)) * 0.1) + 1,
        'low_price': 150 + np.cumsum(np.random.randn(len(dates)) * 0.1) - 1,
        'volume': np.random.randint(1000000, 5000000, len(dates)),
        'rsi_14': 50 + np.random.randn(len(dates)) * 15,
        'sma_5': 150 + np.cumsum(np.random.randn(len(dates)) * 0.05),
        'sma_20': 150 + np.cumsum(np.random.randn(len(dates)) * 0.03),
        'sma_50': 150 + np.cumsum(np.random.randn(len(dates)) * 0.02),
        'macd_line': np.random.randn(len(dates)) * 0.5,
        'macd_signal': np.random.randn(len(dates)) * 0.3,
        'bollinger_upper': 155 + np.random.randn(len(dates)) * 0.5,
        'bollinger_lower': 145 + np.random.randn(len(dates)) * 0.5,
        'volume_ratio': 1 + np.random.randn(len(dates)) * 0.3,
        'trend_direction': np.random.choice(['BULLISH', 'BEARISH', 'SIDEWAYS'], len(dates)),
        'volatility_20': 0.2 + np.random.rand(len(dates)) * 0.2
    })
    
    # Add required columns for signal calculation
    sample_data['bb_middle'] = (sample_data['bollinger_upper'] + sample_data['bollinger_lower']) / 2
    sample_data['bollinger_width'] = sample_data['bollinger_upper'] - sample_data['bollinger_lower']
    sample_data['support_level'] = sample_data['low_price'] * 0.98
    sample_data['resistance_level'] = sample_data['high_price'] * 1.02
    sample_data['gap_up'] = False
    sample_data['gap_down'] = False
    sample_data['stoch_k'] = 50 + np.random.randn(len(dates)) * 20
    sample_data['stoch_d'] = 50 + np.random.randn(len(dates)) * 15
    sample_data['obv'] = np.cumsum(np.random.randn(len(dates))) * 1000000