"""
Real-Time Data Ingestion Module
==============================
Handles streaming financial data with WebSocket connections and event-driven processing
"""

import asyncio
import websockets
import json
import pandas as pd
import numpy as np
import logging
import time
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, asdict
from queue import Queue, Empty
from .config import Config
from .snowflake_ops import SnowflakeOperations
from .signals import SignalGenerator

logger = logging.getLogger(__name__)

@dataclass
class MarketEvent:
    """Real-time market event structure"""
    event_id: str
    timestamp: datetime
    symbol: str
    price: float
    volume: int
    event_type: str  # 'trade', 'quote', 'news'
    metadata: Dict[str, Any]

@dataclass
class NewsEvent:
    """Real-time news event structure"""
    event_id: str
    timestamp: datetime
    title: str
    content: str
    symbols: List[str]
    sentiment_score: Optional[float]
    source: str
    url: str
    metadata: Dict[str, Any]

class RealTimeDataStream:
    """
    Real-time data streaming engine with event-driven processing
    """
    
    def __init__(self, snowflake_ops: SnowflakeOperations):
        self.config = Config()
        self.sf_ops = snowflake_ops
        self.signal_generator = SignalGenerator(snowflake_ops)
        
        # Event queues for different data types
        self.market_events = Queue(maxsize=10000)
        self.news_events = Queue(maxsize=1000)
        
        # Processing threads
        self.market_processor = None
        self.news_processor = None
        self.signal_processor = None
        
        # Control flags
        self.is_running = False
        self.processing_threads = []
        
        # Event callbacks
        self.market_callbacks = []
        self.news_callbacks = []
        self.signal_callbacks = []
        
        # Batch processing settings
        self.market_batch_size = 100
        self.news_batch_size = 10
        self.batch_timeout = 30  # seconds
        
    def add_market_callback(self, callback: Callable[[List[MarketEvent]], None]):
        """Add callback for market events"""
        self.market_callbacks.append(callback)
        
    def add_news_callback(self, callback: Callable[[List[NewsEvent]], None]):
        """Add callback for news events"""
        self.news_callbacks.append(callback)
        
    def add_signal_callback(self, callback: Callable[[Dict], None]):
        """Add callback for generated signals"""
        self.signal_callbacks.append(callback)
        
    async def connect_alpha_vantage_stream(self):
        """
        Connect to Alpha Vantage real-time data (simulated for demo)
        In production, this would connect to actual WebSocket feeds
        """
        logger.info("🌐 Connecting to Alpha Vantage real-time stream...")
        
        # Simulate real-time data for demo
        symbols = self.config.DEFAULT_SYMBOLS
        
        while self.is_running:
            try:
                for symbol in symbols:
                    # Simulate real-time price data
                    base_price = np.random.uniform(100, 200)
                    price_change = np.random.normal(0, 0.5)
                    current_price = base_price + price_change
                    volume = np.random.randint(1000, 10000)
                    
                    event = MarketEvent(
                        event_id=f"{symbol}_{int(time.time() * 1000)}",
                        timestamp=datetime.now(),
                        symbol=symbol,
                        price=current_price,
                        volume=volume,
                        event_type='trade',
                        metadata={
                            'exchange': 'NASDAQ',
                            'bid': current_price - 0.01,
                            'ask': current_price + 0.01,
                            'spread': 0.02
                        }
                    )
                    
                    if not self.market_events.full():
                        self.market_events.put(event)
                        logger.debug(f"📈 Market event: {symbol} @ ${current_price:.2f}")
                    
                await asyncio.sleep(1)  # 1 second interval
                
            except Exception as e:
                logger.error(f"❌ Alpha Vantage stream error: {e}")
                await asyncio.sleep(5)
                
    async def connect_news_stream(self):
        """
        Connect to real-time news feed
        """
        logger.info("📰 Connecting to real-time news stream...")
        
        # Simulate news events for demo
        while self.is_running:
            try:
                # Simulate news articles
                symbols = self.config.DEFAULT_SYMBOLS
                symbol = np.random.choice(symbols)
                
                news_templates = [
                    f"{symbol} reports strong quarterly earnings",
                    f"{symbol} announces new product launch",
                    f"Analysts upgrade {symbol} to buy rating",
                    f"{symbol} CEO speaks at industry conference",
                    f"Regulatory approval for {symbol} new initiative"
                ]
                
                title = np.random.choice(news_templates)
                sentiment = np.random.uniform(-1, 1)
                
                event = NewsEvent(
                    event_id=f"news_{int(time.time() * 1000)}",
                    timestamp=datetime.now(),
                    title=title,
                    content=f"Breaking: {title}. This development could impact trading.",
                    symbols=[symbol],
                    sentiment_score=sentiment,
                    source="Financial Times",
                    url=f"https://ft.com/news/{int(time.time())}",
                    metadata={
                        'category': 'earnings' if 'earnings' in title else 'general',
                        'urgency': 'high' if abs(sentiment) > 0.7 else 'medium'
                    }
                )
                
                if not self.news_events.full():
                    self.news_events.put(event)
                    logger.debug(f"📰 News event: {title[:50]}...")
                
                await asyncio.sleep(30)  # 30 second interval for news
                
            except Exception as e:
                logger.error(f"❌ News stream error: {e}")
                await asyncio.sleep(10)
                
    def process_market_events(self):
        """Process market events in batches"""
        logger.info("🔄 Starting market event processor...")
        
        batch = []
        last_process_time = time.time()
        
        while self.is_running:
            try:
                # Try to get event with timeout
                try:
                    event = self.market_events.get(timeout=1)
                    batch.append(event)
                except Empty:
                    pass
                
                current_time = time.time()
                
                # Process batch if size reached or timeout exceeded
                if (len(batch) >= self.market_batch_size or 
                    (len(batch) > 0 and current_time - last_process_time > self.batch_timeout)):
                    
                    self._process_market_batch(batch)
                    batch = []
                    last_process_time = current_time
                    
            except Exception as e:
                logger.error(f"❌ Market event processing error: {e}")
                
    def process_news_events(self):
        """Process news events in batches"""
        logger.info("🔄 Starting news event processor...")
        
        batch = []
        last_process_time = time.time()
        
        while self.is_running:
            try:
                # Try to get event with timeout
                try:
                    event = self.news_events.get(timeout=1)
                    batch.append(event)
                except Empty:
                    pass
                
                current_time = time.time()
                
                # Process batch if size reached or timeout exceeded
                if (len(batch) >= self.news_batch_size or 
                    (len(batch) > 0 and current_time - last_process_time > self.batch_timeout)):
                    
                    self._process_news_batch(batch)
                    batch = []
                    last_process_time = current_time
                    
            except Exception as e:
                logger.error(f"❌ News event processing error: {e}")
                
    def _process_market_batch(self, batch: List[MarketEvent]):
        """Process a batch of market events"""
        if not batch:
            return
            
        logger.info(f"📊 Processing {len(batch)} market events")
        
        try:
            # Convert to DataFrame for bulk processing
            df = pd.DataFrame([asdict(event) for event in batch])
            
            # Store in Snowflake
            if self.sf_ops:
                self.sf_ops.write_dataframe(
                    df, 
                    self.config.TABLES['bronze_market_data'],
                    schema=self.config.SCHEMAS['bronze']
                )
            
            # Call registered callbacks
            for callback in self.market_callbacks:
                try:
                    callback(batch)
                except Exception as e:
                    logger.error(f"❌ Market callback error: {e}")
                    
        except Exception as e:
            logger.error(f"❌ Market batch processing error: {e}")
            
    def _process_news_batch(self, batch: List[NewsEvent]):
        """Process a batch of news events"""
        if not batch:
            return
            
        logger.info(f"📰 Processing {len(batch)} news events")
        
        try:
            # Convert to DataFrame for bulk processing
            df = pd.DataFrame([asdict(event) for event in batch])
            
            # Store in Snowflake
            if self.sf_ops:
                self.sf_ops.write_dataframe(
                    df,
                    self.config.TABLES['bronze_news'],
                    schema=self.config.SCHEMAS['bronze']
                )
                
                # Process with Cortex for sentiment if not already processed
                self.sf_ops.process_news_with_cortex()
            
            # Trigger signal generation for affected symbols
            affected_symbols = set()
            for event in batch:
                affected_symbols.update(event.symbols)
                
            if affected_symbols:
                self._trigger_signal_update(list(affected_symbols))
            
            # Call registered callbacks
            for callback in self.news_callbacks:
                try:
                    callback(batch)
                except Exception as e:
                    logger.error(f"❌ News callback error: {e}")
                    
        except Exception as e:
            logger.error(f"❌ News batch processing error: {e}")
            
    def _trigger_signal_update(self, symbols: List[str]):
        """Trigger signal generation for specific symbols"""
        logger.info(f"🎯 Triggering signal update for: {symbols}")
        
        try:
            # This would trigger incremental signal generation
            # Implementation depends on your signal generation strategy
            pass
            
        except Exception as e:
            logger.error(f"❌ Signal trigger error: {e}")
            
    async def start_streaming(self):
        """Start all streaming components"""
        logger.info("🚀 Starting real-time data streaming...")
        
        self.is_running = True
        
        # Start processing threads
        self.market_processor = threading.Thread(target=self.process_market_events)
        self.news_processor = threading.Thread(target=self.process_news_events)
        
        self.market_processor.start()
        self.news_processor.start()
        
        self.processing_threads = [self.market_processor, self.news_processor]
        
        # Start async WebSocket connections
        market_task = asyncio.create_task(self.connect_alpha_vantage_stream())
        news_task = asyncio.create_task(self.connect_news_stream())
        
        try:
            await asyncio.gather(market_task, news_task)
        except KeyboardInterrupt:
            logger.info("🛑 Shutting down streaming...")
            await self.stop_streaming()
            
    async def stop_streaming(self):
        """Stop all streaming components"""
        logger.info("🛑 Stopping real-time data streaming...")
        
        self.is_running = False
        
        # Wait for processing threads to finish
        for thread in self.processing_threads:
            if thread.is_alive():
                thread.join(timeout=5)
                
        logger.info("✅ Real-time streaming stopped")

# Demo usage
async def main():
    """Demo real-time streaming"""
    from .snowflake_ops import SnowflakeOperations
    
    sf_ops = SnowflakeOperations()
    sf_ops.connect()
    
    stream = RealTimeDataStream(sf_ops)
    
    # Add sample callbacks
    def on_market_events(events):
        print(f"Received {len(events)} market events")
        
    def on_news_events(events):
        print(f"Received {len(events)} news events")
        
    stream.add_market_callback(on_market_events)
    stream.add_news_callback(on_news_events)
    
    # Start streaming
    await stream.start_streaming()

if __name__ == "__main__":
    asyncio.run(main())