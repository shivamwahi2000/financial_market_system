"""
Signal Explainability Module
============================
Provides comprehensive explainability for trading signals by linking them to originating events,
patterns, and contributing factors with confidence scores and impact analysis.
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any, Union
from dataclasses import dataclass, asdict
import json
import uuid
from .config import Config
from .snowflake_ops import SnowflakeOperations

logger = logging.getLogger(__name__)

@dataclass
class SignalExplanation:
    """Comprehensive signal explanation structure"""
    signal_id: str
    symbol: str
    timestamp: datetime
    signal_direction: float  # -1 to 1
    signal_strength: float   # 0 to 1
    
    # Primary contributing factors
    technical_factors: Dict[str, float]  # indicator -> contribution
    sentiment_factors: Dict[str, float]  # news/sentiment -> contribution
    pattern_factors: Dict[str, float]    # patterns -> contribution
    
    # Event linkage
    triggering_events: List[Dict[str, Any]]
    supporting_evidence: List[Dict[str, Any]]
    contradicting_evidence: List[Dict[str, Any]]
    
    # Confidence metrics
    overall_confidence: float
    factor_confidence: Dict[str, float]
    
    # Risk assessment
    risk_level: str  # 'LOW', 'MEDIUM', 'HIGH'
    risk_factors: List[str]
    
    # Human-readable explanation
    explanation_text: str
    key_insights: List[str]

class SignalExplainer:
    """
    Advanced signal explainability engine that provides comprehensive
    analysis of why signals were generated and their reliability
    """
    
    def __init__(self, snowflake_ops: SnowflakeOperations):
        self.config = Config()
        self.sf_ops = snowflake_ops
        
        # Factor importance weights (can be ML-trained)
        self.factor_weights = {
            'technical': {
                'rsi_oversold': 0.8,
                'rsi_overbought': 0.8,
                'macd_cross': 0.7,
                'bollinger_squeeze': 0.6,
                'volume_surge': 0.9,
                'support_bounce': 0.8,
                'resistance_break': 0.8,
                'trend_confirmation': 0.7
            },
            'sentiment': {
                'news_sentiment': 0.6,
                'sentiment_surge': 0.8,
                'earnings_surprise': 0.9,
                'analyst_upgrade': 0.7,
                'regulatory_news': 0.8
            },
            'pattern': {
                'breakout_pattern': 0.8,
                'reversal_pattern': 0.7,
                'consolidation_break': 0.6,
                'gap_pattern': 0.7
            }
        }
        
    def explain_signal(self, 
                      signal_row: pd.Series, 
                      market_data: pd.DataFrame,
                      news_data: Optional[pd.DataFrame] = None,
                      lookback_hours: int = 24) -> SignalExplanation:
        """
        Generate comprehensive explanation for a trading signal
        
        Args:
            signal_row: Single row from signals DataFrame
            market_data: Historical market data for context
            news_data: Recent news data
            lookback_hours: Hours to look back for contributing events
            
        Returns:
            SignalExplanation object with detailed analysis
        """
        logger.debug(f"📋 Explaining signal for {signal_row['symbol']} at {signal_row['data_timestamp']}")
        
        symbol = signal_row['symbol']
        timestamp = pd.to_datetime(signal_row['data_timestamp'])
        
        # Filter data to relevant timeframe
        end_time = timestamp
        start_time = end_time - timedelta(hours=lookback_hours)
        
        symbol_market_data = market_data[
            (market_data['symbol'] == symbol) &
            (pd.to_datetime(market_data['data_timestamp']) >= start_time) &
            (pd.to_datetime(market_data['data_timestamp']) <= end_time)
        ].copy()
        
        if news_data is not None:
            symbol_news_data = news_data[
                (news_data['symbols'].str.contains(symbol, na=False)) &
                (pd.to_datetime(news_data['published_timestamp']) >= start_time) &
                (pd.to_datetime(news_data['published_timestamp']) <= end_time)
            ].copy()
        else:
            symbol_news_data = pd.DataFrame()
        
        # Analyze contributing factors
        technical_factors = self._analyze_technical_factors(signal_row, symbol_market_data)
        sentiment_factors = self._analyze_sentiment_factors(signal_row, symbol_news_data)
        pattern_factors = self._analyze_pattern_factors(signal_row, symbol_market_data)
        
        # Identify triggering events
        triggering_events = self._identify_triggering_events(
            signal_row, symbol_market_data, symbol_news_data
        )
        
        # Gather supporting and contradicting evidence
        supporting_evidence, contradicting_evidence = self._analyze_evidence(
            signal_row, symbol_market_data, symbol_news_data
        )
        
        # Calculate confidence metrics
        overall_confidence, factor_confidence = self._calculate_confidence(
            technical_factors, sentiment_factors, pattern_factors
        )
        
        # Assess risk
        risk_level, risk_factors = self._assess_risk(
            signal_row, symbol_market_data, symbol_news_data
        )
        
        # Generate human-readable explanation
        explanation_text, key_insights = self._generate_explanation_text(
            signal_row, technical_factors, sentiment_factors, pattern_factors,
            triggering_events, overall_confidence
        )
        
        return SignalExplanation(
            signal_id=str(uuid.uuid4()),
            symbol=symbol,
            timestamp=timestamp,
            signal_direction=signal_row.get('signal_direction', 0),
            signal_strength=signal_row.get('signal_strength', 0),
            technical_factors=technical_factors,
            sentiment_factors=sentiment_factors,
            pattern_factors=pattern_factors,
            triggering_events=triggering_events,
            supporting_evidence=supporting_evidence,
            contradicting_evidence=contradicting_evidence,
            overall_confidence=overall_confidence,
            factor_confidence=factor_confidence,
            risk_level=risk_level,
            risk_factors=risk_factors,
            explanation_text=explanation_text,
            key_insights=key_insights
        )
        
    def _analyze_technical_factors(self, signal_row: pd.Series, market_data: pd.DataFrame) -> Dict[str, float]:
        """Analyze technical indicator contributions to the signal"""
        technical_factors = {}
        
        if market_data.empty:
            return technical_factors
            
        latest_data = market_data.iloc[-1]
        
        try:
            # RSI analysis
            if 'rsi' in latest_data:
                rsi = latest_data['rsi']
                if rsi < 30:  # Oversold
                    technical_factors['rsi_oversold'] = min((30 - rsi) / 30 * 2, 1.0)
                elif rsi > 70:  # Overbought
                    technical_factors['rsi_overbought'] = min((rsi - 70) / 30 * 2, 1.0)
                    
            # MACD analysis
            if 'macd' in latest_data and 'macd_signal' in latest_data:
                macd_diff = latest_data['macd'] - latest_data['macd_signal']
                if len(market_data) > 1:
                    prev_diff = market_data.iloc[-2]['macd'] - market_data.iloc[-2]['macd_signal']
                    if (macd_diff > 0 and prev_diff <= 0):  # Bullish crossover
                        technical_factors['macd_bullish_cross'] = 0.8
                    elif (macd_diff < 0 and prev_diff >= 0):  # Bearish crossover
                        technical_factors['macd_bearish_cross'] = 0.8
                        
            # Volume analysis
            if 'volume' in latest_data:
                avg_volume = market_data['volume'].mean()
                if latest_data['volume'] > avg_volume * 1.5:
                    volume_surge = min(latest_data['volume'] / avg_volume / 3, 1.0)
                    technical_factors['volume_surge'] = volume_surge
                    
            # Bollinger Bands
            if 'bb_lower' in latest_data and 'bb_upper' in latest_data:
                price = latest_data['close_price']
                if price <= latest_data['bb_lower']:
                    technical_factors['bollinger_oversold'] = 0.7
                elif price >= latest_data['bb_upper']:
                    technical_factors['bollinger_overbought'] = 0.7
                    
            # Support/Resistance
            if 'support_level' in latest_data and 'resistance_level' in latest_data:
                price = latest_data['close_price']
                support_distance = abs(price - latest_data['support_level']) / price
                resistance_distance = abs(price - latest_data['resistance_level']) / price
                
                if support_distance < 0.02:  # Within 2% of support
                    technical_factors['near_support'] = 0.6
                if resistance_distance < 0.02:  # Within 2% of resistance
                    technical_factors['near_resistance'] = 0.6
                    
        except Exception as e:
            logger.error(f"❌ Technical factors analysis error: {e}")
            
        return technical_factors
        
    def _analyze_sentiment_factors(self, signal_row: pd.Series, news_data: pd.DataFrame) -> Dict[str, float]:
        """Analyze sentiment contributions to the signal"""
        sentiment_factors = {}
        
        if news_data.empty:
            return sentiment_factors
            
        try:
            # Overall sentiment
            avg_sentiment = news_data['sentiment_score'].mean()
            sentiment_strength = abs(avg_sentiment)
            
            if avg_sentiment > 0.3:
                sentiment_factors['positive_sentiment'] = min(avg_sentiment, 1.0)
            elif avg_sentiment < -0.3:
                sentiment_factors['negative_sentiment'] = min(abs(avg_sentiment), 1.0)
                
            # News volume impact
            news_count = len(news_data)
            if news_count > 3:  # More than 3 articles
                sentiment_factors['high_news_volume'] = min(news_count / 10, 1.0)
                
            # Check for specific news categories
            for _, article in news_data.iterrows():
                title = article.get('title', '').lower()
                content = article.get('content', '').lower()
                
                # Earnings-related news
                if any(word in title + content for word in ['earnings', 'revenue', 'profit', 'eps']):
                    sentiment = article.get('sentiment_score', 0)
                    sentiment_factors['earnings_sentiment'] = abs(sentiment) * 0.9
                    
                # Analyst ratings
                if any(word in title + content for word in ['upgrade', 'downgrade', 'rating', 'analyst']):
                    sentiment = article.get('sentiment_score', 0)
                    sentiment_factors['analyst_sentiment'] = abs(sentiment) * 0.7
                    
                # Regulatory/legal news
                if any(word in title + content for word in ['fda', 'sec', 'regulatory', 'approval']):
                    sentiment = article.get('sentiment_score', 0)
                    sentiment_factors['regulatory_sentiment'] = abs(sentiment) * 0.8
                    
        except Exception as e:
            logger.error(f"❌ Sentiment factors analysis error: {e}")
            
        return sentiment_factors
        
    def _analyze_pattern_factors(self, signal_row: pd.Series, market_data: pd.DataFrame) -> Dict[str, float]:
        """Analyze chart pattern contributions to the signal"""
        pattern_factors = {}
        
        if len(market_data) < 10:
            return pattern_factors
            
        try:
            prices = market_data['close_price'].values
            volumes = market_data['volume'].values
            
            # Breakout pattern detection
            recent_high = np.max(prices[-20:]) if len(prices) >= 20 else np.max(prices)
            recent_low = np.min(prices[-20:]) if len(prices) >= 20 else np.min(prices)
            current_price = prices[-1]
            
            # Price breakout above resistance
            if current_price > recent_high * 1.02:  # 2% above recent high
                pattern_factors['upward_breakout'] = 0.8
                
            # Price breakdown below support  
            elif current_price < recent_low * 0.98:  # 2% below recent low
                pattern_factors['downward_breakdown'] = 0.8
                
            # Consolidation pattern
            price_range = (recent_high - recent_low) / recent_low
            if price_range < 0.05:  # Less than 5% range
                pattern_factors['consolidation_pattern'] = 0.6
                
            # Volume pattern analysis
            avg_volume = np.mean(volumes)
            recent_volume = volumes[-1]
            
            if recent_volume > avg_volume * 2:
                pattern_factors['volume_breakout'] = 0.7
                
        except Exception as e:
            logger.error(f"❌ Pattern factors analysis error: {e}")
            
        return pattern_factors
        
    def _identify_triggering_events(self, 
                                  signal_row: pd.Series, 
                                  market_data: pd.DataFrame,
                                  news_data: pd.DataFrame) -> List[Dict[str, Any]]:
        """Identify specific events that likely triggered the signal"""
        triggering_events = []
        
        try:
            # Market-based triggers
            if not market_data.empty:
                latest = market_data.iloc[-1]
                
                # Large price movement
                if len(market_data) > 1:
                    price_change = (latest['close_price'] - market_data.iloc[-2]['close_price']) / market_data.iloc[-2]['close_price']
                    if abs(price_change) > 0.03:  # More than 3% change
                        triggering_events.append({
                            'type': 'price_movement',
                            'description': f"Significant price {'increase' if price_change > 0 else 'decrease'} of {price_change:.2%}",
                            'timestamp': latest['data_timestamp'],
                            'impact': abs(price_change) * 10,
                            'data': {'price_change': price_change}
                        })
                
                # Volume spike
                if len(market_data) > 5:
                    avg_volume = market_data.iloc[-6:-1]['volume'].mean()
                    if latest['volume'] > avg_volume * 2:
                        triggering_events.append({
                            'type': 'volume_spike',
                            'description': f"Volume spike: {latest['volume']:,.0f} vs avg {avg_volume:,.0f}",
                            'timestamp': latest['data_timestamp'],
                            'impact': min(latest['volume'] / avg_volume / 5, 1.0),
                            'data': {'volume_ratio': latest['volume'] / avg_volume}
                        })
            
            # News-based triggers
            for _, article in news_data.iterrows():
                sentiment = abs(article.get('sentiment_score', 0))
                if sentiment > 0.5:  # Strong sentiment
                    triggering_events.append({
                        'type': 'news_event',
                        'description': f"High-impact news: {article.get('title', '')[:100]}...",
                        'timestamp': article.get('published_timestamp'),
                        'impact': sentiment,
                        'data': {
                            'sentiment_score': article.get('sentiment_score', 0),
                            'title': article.get('title', ''),
                            'source': article.get('source', '')
                        }
                    })
            
            # Sort by impact
            triggering_events.sort(key=lambda x: x['impact'], reverse=True)
            
        except Exception as e:
            logger.error(f"❌ Triggering events analysis error: {e}")
            
        return triggering_events[:5]  # Return top 5 events
        
    def _analyze_evidence(self, 
                         signal_row: pd.Series,
                         market_data: pd.DataFrame,
                         news_data: pd.DataFrame) -> Tuple[List[Dict], List[Dict]]:
        """Analyze supporting and contradicting evidence"""
        supporting_evidence = []
        contradicting_evidence = []
        
        signal_direction = signal_row.get('signal_direction', 0)
        
        try:
            # Market evidence
            if not market_data.empty and len(market_data) > 1:
                latest = market_data.iloc[-1]
                prev = market_data.iloc[-2]
                
                # Price trend evidence
                price_trend = (latest['close_price'] - prev['close_price']) / prev['close_price']
                
                if (signal_direction > 0 and price_trend > 0) or (signal_direction < 0 and price_trend < 0):
                    supporting_evidence.append({
                        'type': 'price_trend_alignment',
                        'description': f"Price trend aligns with signal direction",
                        'strength': abs(price_trend) * 5
                    })
                else:
                    contradicting_evidence.append({
                        'type': 'price_trend_misalignment', 
                        'description': f"Price trend contradicts signal direction",
                        'strength': abs(price_trend) * 5
                    })
                    
            # News sentiment evidence
            if not news_data.empty:
                avg_sentiment = news_data['sentiment_score'].mean()
                
                if (signal_direction > 0 and avg_sentiment > 0) or (signal_direction < 0 and avg_sentiment < 0):
                    supporting_evidence.append({
                        'type': 'sentiment_alignment',
                        'description': f"News sentiment supports signal direction",
                        'strength': abs(avg_sentiment)
                    })
                elif abs(avg_sentiment) > 0.2:  # Only if sentiment is meaningful
                    contradicting_evidence.append({
                        'type': 'sentiment_contradiction',
                        'description': f"News sentiment contradicts signal direction", 
                        'strength': abs(avg_sentiment)
                    })
                    
        except Exception as e:
            logger.error(f"❌ Evidence analysis error: {e}")
            
        return supporting_evidence, contradicting_evidence
        
    def _calculate_confidence(self, 
                            technical_factors: Dict[str, float],
                            sentiment_factors: Dict[str, float], 
                            pattern_factors: Dict[str, float]) -> Tuple[float, Dict[str, float]]:
        """Calculate confidence scores"""
        
        # Weight factor contributions
        technical_score = sum(
            factor_value * self.factor_weights['technical'].get(factor_name, 0.5)
            for factor_name, factor_value in technical_factors.items()
        )
        
        sentiment_score = sum(
            factor_value * self.factor_weights['sentiment'].get(factor_name, 0.5)
            for factor_name, factor_value in sentiment_factors.items()
        )
        
        pattern_score = sum(
            factor_value * self.factor_weights['pattern'].get(factor_name, 0.5)
            for factor_name, factor_value in pattern_factors.items()
        )
        
        # Normalize scores
        max_technical = len(technical_factors) * 1.0 if technical_factors else 1
        max_sentiment = len(sentiment_factors) * 1.0 if sentiment_factors else 1  
        max_pattern = len(pattern_factors) * 1.0 if pattern_factors else 1
        
        technical_confidence = min(technical_score / max_technical, 1.0) if technical_factors else 0
        sentiment_confidence = min(sentiment_score / max_sentiment, 1.0) if sentiment_factors else 0
        pattern_confidence = min(pattern_score / max_pattern, 1.0) if pattern_factors else 0
        
        # Overall confidence (weighted average)
        weights = [0.4, 0.3, 0.3]  # technical, sentiment, pattern
        scores = [technical_confidence, sentiment_confidence, pattern_confidence]
        
        overall_confidence = sum(w * s for w, s in zip(weights, scores))
        
        factor_confidence = {
            'technical': technical_confidence,
            'sentiment': sentiment_confidence,
            'pattern': pattern_confidence
        }
        
        return overall_confidence, factor_confidence
        
    def _assess_risk(self, 
                    signal_row: pd.Series,
                    market_data: pd.DataFrame,
                    news_data: pd.DataFrame) -> Tuple[str, List[str]]:
        """Assess risk level and identify risk factors"""
        risk_factors = []
        risk_score = 0
        
        try:
            # Market volatility risk
            if len(market_data) > 10:
                returns = market_data['close_price'].pct_change().dropna()
                volatility = returns.std() * np.sqrt(252)  # Annualized volatility
                
                if volatility > 0.3:  # High volatility
                    risk_factors.append("High market volatility")
                    risk_score += 0.3
                    
            # Volume risk (low volume = higher risk)
            if not market_data.empty:
                latest_volume = market_data.iloc[-1]['volume']
                avg_volume = market_data['volume'].mean()
                
                if latest_volume < avg_volume * 0.5:  # Low volume
                    risk_factors.append("Below-average trading volume")
                    risk_score += 0.2
                    
            # News uncertainty risk
            if not news_data.empty:
                sentiment_std = news_data['sentiment_score'].std()
                if sentiment_std > 0.5:  # Mixed/conflicting sentiment
                    risk_factors.append("Mixed news sentiment")
                    risk_score += 0.2
                    
            # Signal strength risk
            signal_strength = signal_row.get('signal_strength', 0)
            if signal_strength < 0.3:
                risk_factors.append("Low signal strength")
                risk_score += 0.3
                
            # Determine risk level
            if risk_score >= 0.6:
                risk_level = "HIGH"
            elif risk_score >= 0.3:
                risk_level = "MEDIUM"
            else:
                risk_level = "LOW"
                
        except Exception as e:
            logger.error(f"❌ Risk assessment error: {e}")
            risk_level = "MEDIUM"
            
        return risk_level, risk_factors
        
    def _generate_explanation_text(self,
                                  signal_row: pd.Series,
                                  technical_factors: Dict[str, float],
                                  sentiment_factors: Dict[str, float],
                                  pattern_factors: Dict[str, float],
                                  triggering_events: List[Dict[str, Any]],
                                  confidence: float) -> Tuple[str, List[str]]:
        """Generate human-readable explanation"""
        
        symbol = signal_row['symbol']
        direction = "BUY" if signal_row.get('signal_direction', 0) > 0 else "SELL"
        strength = signal_row.get('signal_strength', 0)
        
        # Start building explanation
        explanation_parts = [
            f"Generated {direction} signal for {symbol} with {strength:.1%} strength and {confidence:.1%} confidence."
        ]
        
        # Technical factors explanation
        if technical_factors:
            top_technical = sorted(technical_factors.items(), key=lambda x: x[1], reverse=True)[:3]
            tech_desc = ", ".join([f"{factor.replace('_', ' ')} ({value:.1%})" for factor, value in top_technical])
            explanation_parts.append(f"Key technical indicators: {tech_desc}.")
            
        # Sentiment factors explanation  
        if sentiment_factors:
            top_sentiment = sorted(sentiment_factors.items(), key=lambda x: x[1], reverse=True)[:2]
            sent_desc = ", ".join([f"{factor.replace('_', ' ')} ({value:.1%})" for factor, value in top_sentiment])
            explanation_parts.append(f"Sentiment factors: {sent_desc}.")
            
        # Triggering events
        if triggering_events:
            main_trigger = triggering_events[0]
            explanation_parts.append(f"Primary trigger: {main_trigger['description']}.")
            
        # Key insights
        key_insights = []
        
        if confidence > 0.7:
            key_insights.append("High confidence signal supported by multiple factors")
        elif confidence < 0.4:
            key_insights.append("Lower confidence signal - consider additional confirmation")
            
        if technical_factors and sentiment_factors:
            key_insights.append("Signal confirmed by both technical and sentiment analysis")
            
        if triggering_events:
            key_insights.append(f"Triggered by {len(triggering_events)} recent market events")
            
        explanation_text = " ".join(explanation_parts)
        
        return explanation_text, key_insights
        
    def explain_signals_batch(self, 
                            signals_df: pd.DataFrame,
                            market_data: pd.DataFrame, 
                            news_data: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        """Generate explanations for a batch of signals"""
        logger.info(f"📋 Generating explanations for {len(signals_df)} signals")
        
        explanations = []
        
        for idx, signal_row in signals_df.iterrows():
            try:
                explanation = self.explain_signal(signal_row, market_data, news_data)
                explanations.append(asdict(explanation))
            except Exception as e:
                logger.error(f"❌ Failed to explain signal {idx}: {e}")
                
        return pd.DataFrame(explanations)
        
    def save_explanations(self, explanations_df: pd.DataFrame):
        """Save explanations to Snowflake"""
        if not explanations_df.empty and self.sf_ops:
            self.sf_ops.write_dataframe(
                explanations_df,
                'signal_explanations',
                schema=self.config.SCHEMAS['gold']
            )