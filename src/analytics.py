"""
Technical Analytics Module
=========================
Advanced technical analysis, feature engineering, and market analytics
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

class TechnicalAnalytics:
    """
    Comprehensive technical analysis and feature engineering
    """
    
    def __init__(self, snowflake_ops: Optional[SnowflakeOperations] = None):
        self.config = Config()
        self.sf_ops = snowflake_ops
        
    def calculate_technical_indicators(self, df: pd.DataFrame, 
                                     symbol_col: str = 'symbol',
                                     price_col: str = 'close_price',
                                     volume_col: str = 'volume',
                                     high_col: str = 'high_price',
                                     low_col: str = 'low_price',
                                     timestamp_col: str = 'data_timestamp') -> pd.DataFrame:
        """
        Calculate comprehensive technical indicators for stock data
        
        Args:
            df: DataFrame with OHLCV data
            symbol_col: Column name for symbol
            price_col: Column name for close price
            volume_col: Column name for volume
            high_col: Column name for high price
            low_col: Column name for low price
            timestamp_col: Column name for timestamp
            
        Returns:
            DataFrame with technical indicators added
        """
        logger.info("📊 Calculating technical indicators")
        
        if df.empty:
            logger.warning("⚠️ Empty DataFrame provided")
            return df
        
        # Convert Decimal columns to float for calculations
        numeric_columns = [price_col, high_col, low_col, volume_col]
        for col in numeric_columns:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # Sort by symbol and timestamp
        df_sorted = df.sort_values([symbol_col, timestamp_col]).copy()
        result_dfs = []
        
        # Process each symbol separately
        for symbol in df_sorted[symbol_col].unique():
            symbol_data = df_sorted[df_sorted[symbol_col] == symbol].copy()
            
            if len(symbol_data) < 50:  # Need minimum data for indicators
                logger.warning(f"⚠️ Insufficient data for {symbol}: {len(symbol_data)} records")
                continue
            
            logger.debug(f"📈 Processing {symbol} with {len(symbol_data)} records")
            
            # Calculate all indicators for this symbol
            symbol_data = self._calculate_moving_averages(symbol_data, price_col)
            symbol_data = self._calculate_momentum_indicators(symbol_data, price_col, high_col, low_col)
            symbol_data = self._calculate_volatility_indicators(symbol_data, price_col, high_col, low_col)
            symbol_data = self._calculate_volume_indicators(symbol_data, volume_col, price_col, high_col, low_col)
            symbol_data = self._calculate_pattern_indicators(symbol_data, price_col, high_col, low_col)
            symbol_data = self._calculate_market_regime(symbol_data, price_col)
            
            result_dfs.append(symbol_data)
        
        if not result_dfs:
            logger.error("❌ No symbols could be processed")
            return pd.DataFrame()
        
        # Combine all results
        result_df = pd.concat(result_dfs, ignore_index=True)
        
        logger.info(f"✅ Calculated technical indicators for {len(result_df)} records")
        return result_df
    
    def _calculate_moving_averages(self, df: pd.DataFrame, price_col: str) -> pd.DataFrame:
        """Calculate various moving averages"""
        
        # Simple Moving Averages
        for period in self.config.TECHNICAL_INDICATORS['sma_periods']:
            df[f'sma_{period}'] = df[price_col].rolling(window=period).mean()
        
        # Exponential Moving Averages
        for period in self.config.TECHNICAL_INDICATORS['ema_periods']:
            df[f'ema_{period}'] = df[price_col].ewm(span=period).mean()
        
        # MACD
        fast_ema = df[price_col].ewm(span=self.config.TECHNICAL_INDICATORS['macd_fast']).mean()
        slow_ema = df[price_col].ewm(span=self.config.TECHNICAL_INDICATORS['macd_slow']).mean()
        
        df['macd_line'] = fast_ema - slow_ema
        df['macd_signal'] = df['macd_line'].ewm(span=self.config.TECHNICAL_INDICATORS['macd_signal']).mean()
        df['macd_histogram'] = df['macd_line'] - df['macd_signal']
        
        return df
    
    def _calculate_momentum_indicators(self, df: pd.DataFrame, price_col: str, 
                                     high_col: str, low_col: str) -> pd.DataFrame:
        """Calculate momentum indicators like RSI, Stochastic"""
        
        # RSI
        df['price_change'] = df[price_col].diff()
        df['gain'] = df['price_change'].where(df['price_change'] > 0, 0)
        df['loss'] = (-df['price_change']).where(df['price_change'] < 0, 0)
        
        rsi_period = self.config.TECHNICAL_INDICATORS['rsi_period']
        df['avg_gain'] = df['gain'].rolling(window=rsi_period).mean()
        df['avg_loss'] = df['loss'].rolling(window=rsi_period).mean()
        
        df['rs'] = df['avg_gain'] / df['avg_loss']
        df['rsi_14'] = 100 - (100 / (1 + df['rs']))
        
        # RSI with 30-day period for database schema
        df['avg_gain_30'] = df['gain'].rolling(window=30).mean()
        df['avg_loss_30'] = df['loss'].rolling(window=30).mean()
        df['rs_30'] = df['avg_gain_30'] / df['avg_loss_30']
        df['rsi_30'] = 100 - (100 / (1 + df['rs_30']))
        
        # Stochastic Oscillator
        df['lowest_low_14'] = df[low_col].rolling(window=14).min()
        df['highest_high_14'] = df[high_col].rolling(window=14).max()
        
        df['stoch_k'] = 100 * (df[price_col] - df['lowest_low_14']) / (
            df['highest_high_14'] - df['lowest_low_14']
        )
        df['stoch_d'] = df['stoch_k'].rolling(window=3).mean()
        
        # Williams %R
        df['williams_r'] = -100 * (df['highest_high_14'] - df[price_col]) / (
            df['highest_high_14'] - df['lowest_low_14']
        )
        
        # Rate of Change
        df['roc_10'] = ((df[price_col] / df[price_col].shift(10)) - 1) * 100
        
        # Clean up intermediate columns
        df = df.drop(['price_change', 'gain', 'loss', 'avg_gain', 'avg_loss', 'rs'], axis=1)
        
        return df
    
    def _calculate_volatility_indicators(self, df: pd.DataFrame, price_col: str,
                                       high_col: str, low_col: str) -> pd.DataFrame:
        """Calculate volatility indicators"""
        
        # Bollinger Bands
        bb_period = self.config.TECHNICAL_INDICATORS['bollinger_period']
        bb_std = self.config.TECHNICAL_INDICATORS['bollinger_std']
        
        df['bb_middle'] = df[price_col].rolling(window=bb_period).mean()
        df['bb_std'] = df[price_col].rolling(window=bb_period).std()
        
        df['bollinger_upper'] = df['bb_middle'] + (bb_std * df['bb_std'])
        df['bollinger_lower'] = df['bb_middle'] - (bb_std * df['bb_std'])
        df['bollinger_width'] = df['bollinger_upper'] - df['bollinger_lower']
        df['bb_position'] = (df[price_col] - df['bollinger_lower']) / df['bollinger_width']
        
        # Average True Range (ATR)
        df['high_low'] = df[high_col] - df[low_col]
        df['high_close'] = np.abs(df[high_col] - df[price_col].shift(1))
        df['low_close'] = np.abs(df[low_col] - df[price_col].shift(1))
        
        df['true_range'] = np.maximum(df['high_low'], 
                                     np.maximum(df['high_close'], df['low_close']))
        
        atr_period = self.config.TECHNICAL_INDICATORS['atr_period']
        df['atr_14'] = df['true_range'].rolling(window=atr_period).mean()
        
        # Historical Volatility
        df['log_return'] = np.log(df[price_col] / df[price_col].shift(1))
        df['volatility_20'] = df['log_return'].rolling(window=20).std() * np.sqrt(252)  # Annualized
        
        # Clean up intermediate columns
        df = df.drop(['bb_std', 'high_low', 'high_close', 'low_close', 'true_range'], axis=1)
        
        return df
    
    def _calculate_volume_indicators(self, df: pd.DataFrame, volume_col: str, 
                                   price_col: str, high_col: str, low_col: str) -> pd.DataFrame:
        """Calculate volume-based indicators"""
        
        # Volume Moving Averages
        df['volume_sma_20'] = df[volume_col].rolling(window=20).mean()
        df['volume_ratio'] = df[volume_col] / df['volume_sma_20']
        
        # On-Balance Volume (OBV)
        df['price_direction'] = np.where(df[price_col] > df[price_col].shift(1), 1,
                                        np.where(df[price_col] < df[price_col].shift(1), -1, 0))
        df['obv'] = (df[volume_col] * df['price_direction']).cumsum()
        
        # Volume Price Trend (VPT)
        df['price_change_pct'] = df[price_col].pct_change()
        df['vpt'] = (df[volume_col] * df['price_change_pct']).cumsum()
        
        # Accumulation/Distribution Line
        df['ad_multiplier'] = ((df[price_col] - df[low_col]) - 
                              (df[high_col] - df[price_col])) / (df[high_col] - df[low_col])
        df['ad_line'] = (df['ad_multiplier'] * df[volume_col]).cumsum()
        
        # Clean up intermediate columns
        df = df.drop(['price_direction', 'price_change_pct', 'ad_multiplier'], axis=1)
        
        return df
    
    def _calculate_pattern_indicators(self, df: pd.DataFrame, price_col: str,
                                    high_col: str, low_col: str) -> pd.DataFrame:
        """Calculate pattern recognition indicators"""
        
        # Support and Resistance levels (simplified)
        df['support_level'] = df[low_col].rolling(window=20).min()
        df['resistance_level'] = df[high_col].rolling(window=20).max()
        
        # Price position relative to range
        df['price_position'] = (df[price_col] - df['support_level']) / (
            df['resistance_level'] - df['support_level']
        )
        
        # Trend strength
        df['trend_strength'] = np.abs(df['sma_5'] - df['sma_20']) / df['sma_20']
        
        # Gap detection
        df['gap_up'] = df[low_col] > df[high_col].shift(1)
        df['gap_down'] = df[high_col] < df[low_col].shift(1)
        df['gap_size'] = np.where(df['gap_up'], 
                                 df[low_col] - df[high_col].shift(1),
                                 np.where(df['gap_down'],
                                         df[low_col].shift(1) - df[high_col], 0))
        
        # Pivot points (simplified)
        df['pivot_point'] = (df[high_col].shift(1) + df[low_col].shift(1) + df[price_col].shift(1)) / 3
        df['resistance_1'] = 2 * df['pivot_point'] - df[low_col].shift(1)
        df['support_1'] = 2 * df['pivot_point'] - df[high_col].shift(1)
        
        return df
    
    def _calculate_market_regime(self, df: pd.DataFrame, price_col: str) -> pd.DataFrame:
        """Determine market regime (trending, ranging, etc.)"""
        
        # Trend direction based on multiple timeframes
        conditions = [
            (df['sma_5'] > df['sma_20']) & (df['sma_20'] > df['sma_50']),  # Bullish
            (df['sma_5'] < df['sma_20']) & (df['sma_20'] < df['sma_50']),  # Bearish
        ]
        choices = ['BULLISH', 'BEARISH']
        df['trend_direction'] = np.select(conditions, choices, default='SIDEWAYS')
        
        # Market regime based on volatility and trend
        df['regime_score'] = 0
        
        # Trending conditions
        df['regime_score'] += np.where(df['trend_strength'] > 0.02, 2, 0)  # Strong trend
        df['regime_score'] += np.where(df['macd_histogram'] > 0, 1, -1)    # MACD momentum
        df['regime_score'] += np.where(df['rsi_14'].between(30, 70), 1, 0) # Healthy RSI
        
        # Volatility conditions
        df['regime_score'] += np.where(df['atr_14'] / df[price_col] < 0.02, 1, -1)  # Low volatility
        
        # Market regime classification
        conditions = [
            df['regime_score'] >= 3,    # Strong trending
            df['regime_score'] <= -2,   # Volatile/uncertain
            df['volatility_20'] > 0.3,  # High volatility
        ]
        choices = ['TRENDING', 'VOLATILE', 'HIGH_VOLATILITY']
        df['market_regime'] = np.select(conditions, choices, default='RANGING')
        
        # Regime confidence
        df['regime_confidence'] = np.clip(np.abs(df['regime_score']) / 5, 0, 1)
        
        return df
    
    def generate_feature_matrix(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Generate comprehensive feature matrix for ML models
        
        Args:
            df: DataFrame with technical indicators
            
        Returns:
            Feature matrix ready for ML
        """
        logger.info("🧮 Generating feature matrix")
        
        features_df = df.copy()
        
        # Price-based features
        features_df['price_momentum_5'] = features_df['close_price'] / features_df['sma_5'] - 1
        features_df['price_momentum_20'] = features_df['close_price'] / features_df['sma_20'] - 1
        features_df['price_acceleration'] = features_df['sma_5'] / features_df['sma_20'] - 1
        
        # Volatility features
        features_df['volatility_regime'] = pd.cut(features_df['volatility_20'], 
                                                 bins=3, labels=['LOW', 'MEDIUM', 'HIGH'])
        features_df['bb_squeeze'] = features_df['bollinger_width'] < features_df['bollinger_width'].rolling(20).mean()
        
        # Volume features
        features_df['volume_trend'] = features_df['volume_sma_20'] / features_df['volume_sma_20'].shift(10) - 1
        features_df['volume_spike'] = features_df['volume_ratio'] > self.config.SIGNAL_THRESHOLDS['volume_spike_threshold']
        
        # Momentum features
        features_df['momentum_divergence'] = (
            (features_df['close_price'] > features_df['close_price'].shift(5)) & 
            (features_df['rsi_14'] < features_df['rsi_14'].shift(5))
        )
        
        # Cross-over features
        features_df['golden_cross'] = (
            (features_df['sma_5'] > features_df['sma_20']) & 
            (features_df['sma_5'].shift(1) <= features_df['sma_20'].shift(1))
        )
        features_df['death_cross'] = (
            (features_df['sma_5'] < features_df['sma_20']) & 
            (features_df['sma_5'].shift(1) >= features_df['sma_20'].shift(1))
        )
        
        # Support/Resistance features
        features_df['near_support'] = (features_df['close_price'] - features_df['support_level']) / features_df['close_price'] < 0.02
        features_df['near_resistance'] = (features_df['resistance_level'] - features_df['close_price']) / features_df['close_price'] < 0.02
        
        # Lagged features
        for lag in [1, 3, 5]:
            features_df[f'return_{lag}d'] = features_df['close_price'].pct_change(lag)
            features_df[f'rsi_lag_{lag}'] = features_df['rsi_14'].shift(lag)
            features_df[f'volume_lag_{lag}'] = features_df['volume_ratio'].shift(lag)
        
        logger.info(f"✅ Generated {len(features_df.columns)} features")
        return features_df
    
    def calculate_market_correlation(self, df: pd.DataFrame, 
                                   benchmark_symbol: str = 'SPY') -> pd.DataFrame:
        """
        Calculate correlation with market benchmark
        
        Args:
            df: DataFrame with price data
            benchmark_symbol: Benchmark symbol (default SPY)
            
        Returns:
            DataFrame with correlation metrics
        """
        logger.info(f"📈 Calculating market correlation with {benchmark_symbol}")
        
        result_dfs = []
        
        # Get benchmark data if available
        benchmark_data = df[df['symbol'] == benchmark_symbol] if benchmark_symbol in df['symbol'].values else None
        
        for symbol in df['symbol'].unique():
            if symbol == benchmark_symbol:
                continue
                
            symbol_data = df[df['symbol'] == symbol].copy()
            
            if benchmark_data is not None and len(symbol_data) > 30:
                # Calculate correlation metrics
                symbol_data['correlation_30d'] = symbol_data['log_return'].rolling(30).corr(
                    benchmark_data['log_return']
                )
                
                # Beta calculation (simplified)
                symbol_data['beta_30d'] = (
                    symbol_data['log_return'].rolling(30).cov(benchmark_data['log_return']) /
                    benchmark_data['log_return'].rolling(30).var()
                )
                
                # Alpha calculation (simplified)
                symbol_data['alpha_30d'] = (
                    symbol_data['log_return'].rolling(30).mean() - 
                    symbol_data['beta_30d'] * benchmark_data['log_return'].rolling(30).mean()
                ) * 252  # Annualized
            
            result_dfs.append(symbol_data)
        
        if result_dfs:
            result_df = pd.concat(result_dfs, ignore_index=True)
            logger.info("✅ Market correlation calculated")
            return result_df
        else:
            logger.warning("⚠️ No correlation data calculated")
            return df
    
    def detect_anomalies(self, df: pd.DataFrame, 
                        price_col: str = 'close_price',
                        volume_col: str = 'volume') -> pd.DataFrame:
        """
        Detect price and volume anomalies
        
        Args:
            df: DataFrame with market data
            price_col: Price column name
            volume_col: Volume column name
            
        Returns:
            DataFrame with anomaly flags
        """
        logger.info("🔍 Detecting market anomalies")
        
        result_dfs = []
        
        for symbol in df['symbol'].unique():
            symbol_data = df[df['symbol'] == symbol].copy()
            
            if len(symbol_data) < 30:
                continue
            
            # Price anomalies
            price_mean = symbol_data[price_col].rolling(30).mean()
            price_std = symbol_data[price_col].rolling(30).std()
            
            symbol_data['price_zscore'] = (symbol_data[price_col] - price_mean) / price_std
            symbol_data['price_anomaly'] = np.abs(symbol_data['price_zscore']) > 2
            
            # Volume anomalies
            volume_mean = symbol_data[volume_col].rolling(30).mean()
            volume_std = symbol_data[volume_col].rolling(30).std()
            
            symbol_data['volume_zscore'] = (symbol_data[volume_col] - volume_mean) / volume_std
            symbol_data['volume_anomaly'] = symbol_data['volume_zscore'] > 2  # Only high volume spikes
            
            # Combined anomalies
            symbol_data['significant_move'] = (
                symbol_data['price_anomaly'] | symbol_data['volume_anomaly']
            )
            
            # Gap detection
            symbol_data['price_gap'] = np.abs(
                symbol_data[price_col] / symbol_data[price_col].shift(1) - 1
            ) > 0.05  # 5% gap
            
            result_dfs.append(symbol_data)
        
        if result_dfs:
            result_df = pd.concat(result_dfs, ignore_index=True)
            anomaly_count = result_df['significant_move'].sum()
            logger.info(f"✅ Detected {anomaly_count} market anomalies")
            return result_df
        else:
            return df
    
    def _prepare_for_database_schema(self, df: pd.DataFrame, timestamp_col: str) -> pd.DataFrame:
        """
        Prepare DataFrame to match the silver_technical_indicators schema
        
        Args:
            df: DataFrame with all calculated indicators
            timestamp_col: Name of the timestamp column
            
        Returns:
            DataFrame with schema matching the database table
        """
        # Create a new DataFrame with only the required columns
        db_df = pd.DataFrame()
        
        # Generate calculation_id (UUID equivalent)
        import uuid
        db_df['calculation_id'] = [str(uuid.uuid4()) for _ in range(len(df))]
        
        # Required columns for database schema
        # Handle both uppercase (from Snowflake) and lowercase (from other sources) column names
        symbol_col = 'SYMBOL' if 'SYMBOL' in df.columns else 'symbol'
        db_df['symbol'] = df[symbol_col]
        # Apply same timestamp handling as in snowflake_ops to avoid precision issues
        timestamp_data = pd.to_datetime(df[timestamp_col], errors='coerce')
        timestamp_data = timestamp_data.dt.floor('s')  # Floor to seconds
        db_df['calculation_timestamp'] = timestamp_data.dt.strftime('%Y-%m-%d %H:%M:%S')
        
        # Do not include price columns in database schema - they're not expected by the table
        
        # Technical indicators - only include ones that match the schema
        schema_columns = [
            'sma_5', 'sma_20', 'sma_50', 'sma_200',
            'ema_12', 'ema_26', 
            'rsi_14', 'macd_line', 'macd_signal', 'macd_histogram',
            'bollinger_upper', 'bollinger_lower', 'bollinger_width',
            'atr_14'
        ]
        
        # Copy indicators that exist in both dataframes
        for col in schema_columns:
            if col in df.columns:
                db_df[col] = df[col]
            else:
                # Set to NULL for missing indicators
                db_df[col] = None
        
        # Add RSI_30 if it exists in the source data
        if 'rsi_30' in df.columns:
            db_df['rsi_30'] = df['rsi_30']
        else:
            db_df['rsi_30'] = None
        
        # Add other schema-required columns with default/calculated values
        db_df['calculation_date'] = pd.to_datetime(df[timestamp_col]).dt.date
        
        # Add trend direction from existing data if available
        if 'trend_direction' in df.columns:
            db_df['trend_direction'] = df['trend_direction']
        else:
            db_df['trend_direction'] = 'SIDEWAYS'  # Default value
            
        if 'trend_strength' in df.columns:
            db_df['trend_strength'] = df['trend_strength']
        else:
            db_df['trend_strength'] = 0.5  # Default neutral
            
        if 'market_regime' in df.columns:
            db_df['market_regime'] = df['market_regime']
        else:
            db_df['market_regime'] = 'RANGING'  # Default value
            
        if 'regime_confidence' in df.columns:
            db_df['regime_confidence'] = df['regime_confidence'] 
        else:
            db_df['regime_confidence'] = 0.5  # Default confidence
        
        # Add volume indicators if available
        if 'volume_sma_20' in df.columns:
            # Convert to integer for database
            db_df['volume_sma_20'] = df['volume_sma_20'].fillna(0).astype('int64')
        else:
            db_df['volume_sma_20'] = 0
            
        if 'volume_ratio' in df.columns:
            db_df['volume_ratio'] = df['volume_ratio'].fillna(1.0)
        else:
            db_df['volume_ratio'] = 1.0
            
        if 'obv' in df.columns:
            db_df['on_balance_volume'] = df['obv'].fillna(0).astype('int64')
        else:
            db_df['on_balance_volume'] = 0
        
        # Set calculation metadata
        db_df['calculation_window_days'] = 30  # Default window
        db_df['data_points_used'] = len(df)
        db_df['calculation_quality_score'] = 0.95  # Default quality score
        
        return db_df
    
    def get_analytics_summary(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Get summary analytics for the dataset
        
        Args:
            df: DataFrame with technical indicators
            
        Returns:
            Summary statistics dictionary
        """
        if df.empty:
            return {}
        
        summary = {
            'total_records': len(df),
            'symbols_count': df['symbol'].nunique(),
            'date_range': {
                'start': df['data_timestamp'].min(),
                'end': df['data_timestamp'].max()
            },
            'symbols': df['symbol'].unique().tolist()
        }
        
        # Technical indicator summaries
        if 'rsi_14' in df.columns:
            summary['rsi_summary'] = {
                'overbought_signals': (df['rsi_14'] > 70).sum(),
                'oversold_signals': (df['rsi_14'] < 30).sum(),
                'avg_rsi': df['rsi_14'].mean()
            }
        
        if 'trend_direction' in df.columns:
            summary['trend_distribution'] = df['trend_direction'].value_counts().to_dict()
        
        if 'market_regime' in df.columns:
            summary['regime_distribution'] = df['market_regime'].value_counts().to_dict()
        
        # Volatility summary
        if 'volatility_20' in df.columns:
            summary['volatility_summary'] = {
                'avg_volatility': df['volatility_20'].mean(),
                'high_volatility_periods': (df['volatility_20'] > 0.3).sum()
            }
        
        logger.info("✅ Generated analytics summary")
        return summary

# Example usage and testing
if __name__ == "__main__":
    # Test technical analytics
    analytics = TechnicalAnalytics()
    
    # Create sample data for testing
    dates = pd.date_range(start='2024-01-01', end='2024-02-01', freq='H')
    sample_data = pd.DataFrame({
        'symbol': ['AAPL'] * len(dates),
        'data_timestamp': dates,
        'close_price': 150 + np.cumsum(np.random.randn(len(dates)) * 0.1),
        'high_price': lambda x: x['close_price'] + np.random.rand(len(dates)) * 2,
        'low_price': lambda x: x['close_price'] - np.random.rand(len(dates)) * 2,
        'volume': np.random.randint(1000000, 5000000, len(dates))
    })
    
    # Calculate technical indicators
    result = analytics.calculate_technical_indicators(sample_data)
    print(f"✅ Calculated indicators for {len(result)} records")
    print(f"📊 Columns: {list(result.columns)}")
    
    # Generate feature matrix
    features = analytics.generate_feature_matrix(result)
    print(f"🧮 Generated {len(features.columns)} features")
    
    # Get summary
    summary = analytics.get_analytics_summary(result)
    print("📈 Analytics Summary:")
    for key, value in summary.items():
        print(f"  {key}: {value}")