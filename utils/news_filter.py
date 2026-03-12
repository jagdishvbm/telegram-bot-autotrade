"""
News filter for Telegram Bot AutoTrade.

Fetches news headlines for a given symbol, detects high-impact events,
and provides a filter method that blocks signals during such events.
Results are cached with a configurable TTL.
"""

import logging
import os
import time
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

_DEFAULT_TTL = 300  # 5 minutes
_NEWS_API_URL = "https://newsapi.org/v2/everything"

# Keywords that indicate high-impact market events
_HIGH_IMPACT_KEYWORDS = [
    "rbi",
    "fed",
    "federal reserve",
    "interest rate",
    "inflation",
    "gdp",
    "earnings",
    "result",
    "merger",
    "acquisition",
    "ban",
    "sebi",
    "market halt",
    "circuit breaker",
    "recall",
    "bankruptcy",
]


class NewsFilter:
    """
    Fetches and caches news for trading symbols and blocks signals
    when high-impact events are detected.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        ttl: int = _DEFAULT_TTL,
    ) -> None:
        self._api_key = api_key or os.getenv("NEWS_API_KEY", "")
        self._ttl = ttl
        self._cache: Dict[str, Dict[str, Any]] = {}  # symbol -> {articles, ts}

    # ------------------------------------------------------------------
    # News fetching
    # ------------------------------------------------------------------
    def fetch_news(self, symbol: str) -> List[Dict[str, Any]]:
        """
        Fetch recent news articles for *symbol*, using the cache when fresh.

        Args:
            symbol: Trading symbol or company name.

        Returns:
            List of article dictionaries with at least ``title`` and
            ``description`` keys.  Returns an empty list if the API key
            is not configured or the request fails.
        """
        symbol_upper = symbol.upper()
        cached = self._cache.get(symbol_upper)
        if cached and (time.monotonic() - cached["ts"]) < self._ttl:
            logger.debug("News cache hit for '%s'.", symbol_upper)
            return cached["articles"]

        if not self._api_key:
            logger.debug("NEWS_API_KEY not set; skipping news fetch.")
            return []

        try:
            response = requests.get(
                _NEWS_API_URL,
                params={
                    "q": symbol,
                    "sortBy": "publishedAt",
                    "pageSize": 5,
                    "apiKey": self._api_key,
                },
                timeout=5,
            )
            response.raise_for_status()
            articles: List[Dict[str, Any]] = response.json().get("articles", [])
        except Exception as exc:
            logger.warning("News fetch failed for '%s': %s", symbol, exc)
            articles = []

        self._cache[symbol_upper] = {"articles": articles, "ts": time.monotonic()}
        return articles

    # ------------------------------------------------------------------
    # Impact detection
    # ------------------------------------------------------------------
    def is_high_impact_event(self, symbol: str) -> bool:
        """
        Check whether any recent article for *symbol* contains a
        high-impact keyword.

        Args:
            symbol: Trading symbol.

        Returns:
            ``True`` if a high-impact event is detected, ``False`` otherwise.
        """
        articles = self.fetch_news(symbol)
        for article in articles:
            text = " ".join([
                str(article.get("title", "")),
                str(article.get("description", "")),
            ]).lower()
            for keyword in _HIGH_IMPACT_KEYWORDS:
                if keyword in text:
                    logger.info(
                        "High-impact event detected for '%s' (keyword: %s).",
                        symbol,
                        keyword,
                    )
                    return True
        return False

    # ------------------------------------------------------------------
    # Signal filtering
    # ------------------------------------------------------------------
    def filter_signal(self, signal: Dict[str, Any]) -> bool:
        """
        Determine whether a signal should be allowed through.

        Args:
            signal: Parsed signal dictionary with a ``symbol`` key.

        Returns:
            ``True`` if the signal should be **accepted** (no high-impact
            event), ``False`` if it should be **blocked**.
        """
        symbol: str = signal.get("symbol", "")
        if not symbol:
            return True  # no symbol to check, allow through

        blocked = self.is_high_impact_event(symbol)
        if blocked:
            logger.warning("Signal for '%s' blocked due to high-impact news.", symbol)
        return not blocked

    def clear_cache(self) -> None:
        """Invalidate the entire news cache."""
        self._cache.clear()
