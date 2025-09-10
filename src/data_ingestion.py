"""
Data Ingestion Module
====================
Handles fetching data from Alpha Vantage API and News API
"""

import requests
import pandas as pd
import numpy as np
import json
import time
import hashlib
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from .config import Config

# Set up logging
logging.basicConfig(level=getattr(logging, Config.LOG_LEVEL), format=Config.LOG_FORMAT)
logger = logging.getLogger(__name__)

class DataIngestion:
    """
    Main class for fetching financial data from external APIs
    """
    
    def __init__(self):
        self.config = Config()
        self.last_alpha_vantage_call = 0
        self.last_news_call = 0
        
        # Validate API keys
        validations = self.config.validate_config()
        if not validations['alpha_vantage_key']:
            logger.warning("⚠️ Alpha Vantage API key not configured")
        if not validations['news_api_key']:
            logger.warning("⚠️ News API key not configured")
    
    def _rate_limit_alpha_vantage(self) -> None:
        """
        Implement rate limiting for Alpha Vantage API (5 calls per minute)
        """
        current_time = time.time()
        time_since_last_call = current_time - self.last_alpha_vantage_call
        min_interval = 60 / self.config.ALPHA_VANTAGE_CALLS_PER_MINUTE  # 12 seconds
        
        if time_since_last_call < min_interval:
            sleep_time = min_interval - time_since_last_call
            logger.info(f"⏳ Rate limiting: sleeping for {sleep_time:.1f} seconds")
            time.sleep(sleep_time)
        
        self.last_alpha_vantage_call = time.time()
    
    def _rate_limit_news_api(self) -> None:
        """
        Implement rate limiting for News API (1000 calls per hour)
        """
        current_time = time.time()
        time_since_last_call = current_time - self.last_news_call
        min_interval = 3600 / self.config.NEWS_API_CALLS_PER_HOUR  # 3.6 seconds
        
        if time_since_last_call < min_interval:
            sleep_time = min_interval - time_since_last_call
            logger.info(f"⏳ News API rate limiting: sleeping for {sleep_time:.1f} seconds")
            time.sleep(sleep_time)
        
        self.last_news_call = time.time()
    
    def fetch_stock_data(self, symbol: str, interval: str = "5min", 
                        outputsize: str = "compact") -> Optional[pd.DataFrame]:
        """
        Fetch intraday stock data from Alpha Vantage
        
        Args:
            symbol: Stock symbol (e.g., 'AAPL')
            interval: Time interval (1min, 5min, 15min, 30min, 60min)
            outputsize: 'compact' for last 100 data points, 'full' for 30+ days
            
        Returns:
            DataFrame with stock price data or None if error
        """
        logger.info(f"📈 Fetching stock data for {symbol}")
        
        # Rate limiting
        self._rate_limit_alpha_vantage()
        
        url = "https://www.alphavantage.co/query"
        params = {
            'function': 'TIME_SERIES_INTRADAY',
            'symbol': symbol,
            'interval': interval,
            'outputsize': outputsize,
            'apikey': self.config.ALPHA_VANTAGE_KEY
        }
        
        try:
            headers = self.config.get_api_headers()['alpha_vantage']
            response = requests.get(url, params=params, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Check for API errors
            if 'Error Message' in data:
                logger.error(f"❌ Alpha Vantage Error: {data['Error Message']}")
                return None
            
            if 'Note' in data:
                logger.warning(f"⚠️ Alpha Vantage Note: {data['Note']}")
                return None
            
            # Extract time series data
            time_series_key = f'Time Series ({interval})'
            if time_series_key not in data:
                logger.error(f"❌ No time series data found for {symbol}")
                logger.debug(f"Available keys: {list(data.keys())}")
                return None
            
            time_series = data[time_series_key]
            meta_data = data.get('Meta Data', {})
            
            # Convert to DataFrame
            records = []
            for timestamp_str, values in time_series.items():
                # Generate unique record ID
                record_id = f"{symbol}_{timestamp_str}_{hash(json.dumps(values)) % 1000000}"
                
                records.append({
                    'record_id': record_id,
                    'symbol': symbol,
                    'data_timestamp': pd.to_datetime(timestamp_str),
                    'open_price': float(values['1. open']),
                    'high_price': float(values['2. high']),
                    'low_price': float(values['3. low']),
                    'close_price': float(values['4. close']),
                    'volume': int(values['5. volume']),
                    'adjusted_close': float(values['4. close']),  # Will enhance later
                    'raw_api_response': json.dumps(meta_data),
                    'api_provider': 'ALPHA_VANTAGE',
                    'data_source': 'ALPHA_VANTAGE_API',
                    'ingestion_date': datetime.now().date(),
                    'ingestion_timestamp': datetime.now()
                })
            
            df = pd.DataFrame(records)
            df = df.sort_values('data_timestamp').reset_index(drop=True)
            
            logger.info(f"✅ Fetched {len(df)} records for {symbol}")
            return df
            
        except requests.exceptions.RequestException as e:
            logger.error(f"❌ Network error fetching {symbol}: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ Unexpected error fetching {symbol}: {e}")
            return None
    
    def fetch_daily_stock_data(self, symbol: str, outputsize: str = "compact") -> Optional[pd.DataFrame]:
        """
        Fetch daily stock data from Alpha Vantage
        
        Args:
            symbol: Stock symbol
            outputsize: 'compact' for last 100 days, 'full' for 20+ years
            
        Returns:
            DataFrame with daily stock data
        """
        logger.info(f"📊 Fetching daily data for {symbol}")
        
        self._rate_limit_alpha_vantage()
        
        url = "https://www.alphavantage.co/query"
        params = {
            'function': 'TIME_SERIES_DAILY',
            'symbol': symbol,
            'outputsize': outputsize,
            'apikey': self.config.ALPHA_VANTAGE_KEY
        }
        
        try:
            headers = self.config.get_api_headers()['alpha_vantage']
            response = requests.get(url, params=params, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            if 'Error Message' in data or 'Note' in data:
                logger.error(f"❌ Alpha Vantage API error for {symbol}")
                return None
            
            time_series = data.get('Time Series (Daily)', {})
            if not time_series:
                logger.error(f"❌ No daily data found for {symbol}")
                return None
            
            records = []
            for date_str, values in time_series.items():
                record_id = f"{symbol}_{date_str}_daily"
                
                records.append({
                    'record_id': record_id,
                    'symbol': symbol,
                    'data_timestamp': pd.to_datetime(date_str + ' 16:00:00'),  # Market close
                    'open_price': float(values['1. open']),
                    'high_price': float(values['2. high']),
                    'low_price': float(values['3. low']),
                    'close_price': float(values['4. close']),
                    'volume': int(values['5. volume']),
                    'adjusted_close': float(values['4. close']),
                    'raw_api_response': json.dumps(data.get('Meta Data', {})),
                    'api_provider': 'ALPHA_VANTAGE',
                    'data_source': 'ALPHA_VANTAGE_DAILY',
                    'ingestion_date': datetime.now().date(),
                    'ingestion_timestamp': datetime.now()
                })
            
            df = pd.DataFrame(records)
            df = df.sort_values('data_timestamp').reset_index(drop=True)
            
            logger.info(f"✅ Fetched {len(df)} daily records for {symbol}")
            return df
            
        except Exception as e:
            logger.error(f"❌ Error fetching daily data for {symbol}: {e}")
            return None
    
    def fetch_news_data(self, query: str, from_date: Optional[str] = None, 
                       to_date: Optional[str] = None, page_size: int = 50) -> Optional[pd.DataFrame]:
        """
        Fetch news articles from News API
        
        Args:
            query: Search query
            from_date: Start date (YYYY-MM-DD)
            to_date: End date (YYYY-MM-DD)
            page_size: Number of articles (max 100)
            
        Returns:
            DataFrame with news articles
        """
        logger.info(f"📰 Fetching news for query: {query}")
        
        self._rate_limit_news_api()
        
        url = "https://newsapi.org/v2/everything"
        params = {
            'q': query,
            'language': 'en',
            'pageSize': min(page_size, 100),
            'apiKey': self.config.NEWS_API_KEY,
            'sortBy': 'publishedAt'
        }
        
        # Set date range
        if from_date:
            params['from'] = from_date
        else:
            params['from'] = (datetime.now() - timedelta(days=self.config.NEWS_LOOKBACK_DAYS)).strftime('%Y-%m-%d')
        
        if to_date:
            params['to'] = to_date
        
        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            if data['status'] != 'ok':
                logger.error(f"❌ News API Error: {data.get('message', 'Unknown error')}")
                return None
            
            articles = data.get('articles', [])
            if not articles:
                logger.warning(f"⚠️ No articles found for query: {query}")
                return pd.DataFrame()
            
            # Convert to DataFrame
            records = []
            for article in articles:
                # Generate unique article ID
                article_id = hashlib.md5(
                    f"{article.get('url', '')}{article.get('publishedAt', '')}".encode()
                ).hexdigest()
                
                # Extract related stock symbols (simplified approach)
                symbols = self._extract_stock_symbols_from_text(
                    f"{article.get('title', '')} {article.get('description', '')}"
                )
                
                records.append({
                    'article_id': article_id,
                    'url_hash': hashlib.md5(article.get('url', '').encode()).hexdigest()[:16],
                    'headline': (article.get('title') or '')[:1000],
                    'summary': (article.get('description') or '')[:2000],
                    'full_content': (article.get('content') or '')[:5000],
                    'author': (article.get('author') or '')[:500],
                    'published_timestamp': pd.to_datetime(article.get('publishedAt')) if article.get('publishedAt') else pd.Timestamp.now(),
                    'source_name': (article.get('source') or {}).get('name', ''),
                    'source_domain': self._extract_domain(article.get('url', '')),
                    'language_code': 'en',
                    'mentioned_symbols': json.dumps(symbols),
                    'content_length': len(article.get('content') or ''),
                    'raw_api_response': json.dumps(article),
                    'api_source': 'NEWS_API',
                    'published_date': pd.to_datetime(article.get('publishedAt')).date() if article.get('publishedAt') else datetime.now().date(),
                    'ingestion_date': datetime.now().date(),
                    'ingestion_timestamp': datetime.now()
                })
            
            df = pd.DataFrame(records)
            logger.info(f"✅ Fetched {len(df)} news articles")
            return df
            
        except requests.exceptions.RequestException as e:
            logger.error(f"❌ Network error fetching news: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ Unexpected error fetching news: {e}")
            logger.error(f"Error type: {type(e).__name__}")
            import traceback
            logger.error(f"Full traceback: {traceback.format_exc()}")
            return None
    
    def _extract_stock_symbols_from_text(self, text: str) -> List[str]:
        """
        Extract potential stock symbols from text
        
        Args:
            text: Text to analyze
            
        Returns:
            List of potential stock symbols
        """
        if not text:
            return []
        
        import re
        
        # Look for mentions of our tracked symbols
        found_symbols = []
        text_upper = text.upper()
        
        for symbol in self.config.DEFAULT_SYMBOLS:
            # Check for exact symbol match
            if f" {symbol} " in f" {text_upper} " or f"${symbol}" in text_upper:
                found_symbols.append(symbol)
        
        # Also check for company names (simplified mapping)
        company_mappings = {
            'APPLE': 'AAPL',
            'GOOGLE': 'GOOGL',
            'ALPHABET': 'GOOGL', 
            'MICROSOFT': 'MSFT',
            'AMAZON': 'AMZN',
            'TESLA': 'TSLA'
        }
        
        for company, symbol in company_mappings.items():
            if company in text_upper and symbol not in found_symbols:
                found_symbols.append(symbol)
        
        return found_symbols
    
    def _extract_domain(self, url: str) -> str:
        """
        Extract domain from URL
        
        Args:
            url: Full URL
            
        Returns:
            Domain name
        """
        if not url:
            return ''
        
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            return parsed.netloc
        except:
            return ''
    
    def fetch_batch_stock_data(self, symbols: List[str], interval: str = "5min") -> pd.DataFrame:
        """
        Fetch stock data for multiple symbols
        
        Args:
            symbols: List of stock symbols
            interval: Time interval
            
        Returns:
            Combined DataFrame with all stock data
        """
        logger.info(f"📈 Fetching batch stock data for {len(symbols)} symbols")
        
        all_data = []
        
        for i, symbol in enumerate(symbols):
            logger.info(f"📊 Processing {symbol} ({i+1}/{len(symbols)})")
            
            df = self.fetch_stock_data(symbol, interval)
            if df is not None and not df.empty:
                all_data.append(df)
            else:
                logger.warning(f"⚠️ No data retrieved for {symbol}")
        
        if not all_data:
            logger.error("❌ No data retrieved for any symbols")
            return pd.DataFrame()
        
        # Combine all data
        combined_df = pd.concat(all_data, ignore_index=True)
        logger.info(f"✅ Combined data: {len(combined_df)} total records")
        
        return combined_df
    
    def fetch_financial_news_batch(self, symbols: List[str]) -> pd.DataFrame:
        """
        Fetch financial news for multiple symbols
        
        Args:
            symbols: List of stock symbols
            
        Returns:
            Combined DataFrame with all news data
        """
        logger.info(f"📰 Fetching batch news data for {len(symbols)} symbols")
        
        all_articles = []
        
        # Create comprehensive query
        symbol_queries = []
        for symbol in symbols[:5]:  # Limit to avoid overly complex queries
            company_name = self._get_company_name(symbol)
            if company_name:
                symbol_queries.append(f"({symbol} OR {company_name})")
            else:
                symbol_queries.append(symbol)
        
        # Combine with financial keywords
        query = f"({' OR '.join(symbol_queries)}) AND (stock OR shares OR earnings OR financial)"
        
        df = self.fetch_news_data(query, page_size=50)
        if df is not None and not df.empty:
            all_articles.append(df)
        
        # Also fetch general market news
        market_query = "stock market OR financial markets OR Wall Street"
        market_df = self.fetch_news_data(market_query, page_size=20)
        if market_df is not None and not market_df.empty:
            all_articles.append(market_df)
        
        if not all_articles:
            logger.warning("⚠️ No news articles retrieved")
            return pd.DataFrame()
        
        # Combine and deduplicate
        combined_df = pd.concat(all_articles, ignore_index=True)
        combined_df = combined_df.drop_duplicates(subset=['article_id']).reset_index(drop=True)
        
        logger.info(f"✅ Total unique articles after deduplication: {len(combined_df)}")
        return combined_df
    
    def _get_company_name(self, symbol: str) -> Optional[str]:
        """
        Get company name for symbol (simplified mapping)
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Company name or None
        """
        company_mapping = {
            'AAPL': 'Apple',
            'GOOGL': 'Google',
            'MSFT': 'Microsoft',
            'AMZN': 'Amazon',
            'TSLA': 'Tesla'
        }
        return company_mapping.get(symbol.upper())

# Example usage and testing
if __name__ == "__main__":
    # Test the data ingestion
    ingestion = DataIngestion()
    
    # Test stock data fetch
    print("Testing stock data fetch...")
    stock_df = ingestion.fetch_stock_data('AAPL')
    if stock_df is not None:
        print(f"✅ Fetched {len(stock_df)} stock records")
        print(stock_df.head())
    
    # Test news data fetch
    print("\nTesting news data fetch...")
    news_df = ingestion.fetch_news_data('AAPL OR Apple stock')
    if news_df is not None:
        print(f"✅ Fetched {len(news_df)} news articles")
        print(news_df[['headline', 'published_timestamp']].head())