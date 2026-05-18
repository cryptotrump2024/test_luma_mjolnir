"""
Luma DealFlow — CoinGecko Async Client
Production-grade async client for CoinGecko API.
https://api.coingecko.com/api/v3

Auth    : Optional ``x_cg_demo_api_key`` header (free tier) or pro key.
Extracts: market_cap, fdv, current_price, volume_24h, price_change_30d,
          circulating/total/max supply, ATH, exchange count.
Rate limit: 30 calls/min free tier — enforced via a local token bucket.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

BASE_URL = "https://api.coingecko.com/api/v3"
PRO_BASE_URL = "https://pro-api.coingecko.com/api/v3"
DEFAULT_TIMEOUT = 30.0
RATE_LIMIT_CALLS = 30
RATE_LIMIT_WINDOW = 60.0


class _RateLimiter:
    """Token-bucket rate limiter for CoinGecko free tier (30 calls/min)."""

    def __init__(self, max_calls: int, window_seconds: float) -> None:
        self._max_calls = max_calls
        self._window = window_seconds
        self._timestamps: List[float] = []
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            cutoff = now - self._window
            self._timestamps = [t for t in self._timestamps if t > cutoff]
            if len(self._timestamps) >= self._max_calls:
                sleep_time = self._timestamps[0] - cutoff
                if sleep_time > 0:
                    logger.debug("CoinGecko rate limiter sleeping %.2fs", sleep_time)
                    await asyncio.sleep(sleep_time)
                now = time.monotonic()
                cutoff = now - self._window
                self._timestamps = [t for t in self._timestamps if t > cutoff]
            self._timestamps.append(now)


class CoinGeckoClient:
    """Async client for the CoinGecko API.

    Methods
    -------
    search_coin(name: str) -> dict | None
        Search for a coin via GET /search.
    get_coin_data(coin_id: str) -> dict | None
        Fetch full market data via GET /coins/{id}.
    enrich(project_name: str, ticker: str | None = None) -> dict | None
        Search + fetch; returns flat dict of extracted fields.
    """

    def __init__(self, timeout: float | None = None) -> None:
        settings = get_settings()
        self._api_key = settings.coingecko_api_key or ""
        self._timeout = timeout or getattr(settings, 'ENRICHMENT_TIMEOUT_SECONDS', None) or DEFAULT_TIMEOUT

        is_pro = self._api_key and len(self._api_key) > 40
        self._base_url = PRO_BASE_URL if is_pro else BASE_URL

        headers: Dict[str, str] = {"Accept": "application/json"}
        if self._api_key and not is_pro:
            headers["x-cg-demo-api-key"] = self._api_key
        elif self._api_key and is_pro:
            headers["x-cg-pro-api-key"] = self._api_key

        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            headers=headers,
            timeout=self._timeout,
            follow_redirects=True,
        )
        self._rate_limiter = None if is_pro else _RateLimiter(RATE_LIMIT_CALLS, RATE_LIMIT_WINDOW)

    # ------------------------------------------------------------------ #
    # Low-level helpers
    # ------------------------------------------------------------------ #

    async def _get(self, path: str, params: dict | None = None) -> dict | None:
        try:
            if self._rate_limiter:
                await self._rate_limiter.acquire()
            response = await self._client.get(path, params=params)
            if response.status_code == 429:
                retry_after = float(response.headers.get("Retry-After", 60))
                logger.warning("CoinGecko 429 — backing off %.1fs then retrying", retry_after)
                await asyncio.sleep(retry_after)
                response = await self._client.get(path, params=params)
            response.raise_for_status()
            data = response.json()
            if isinstance(data, dict) and (data.get("error") or data.get("status", {}).get("error_code")):
                err = data.get("error") or data.get("status", {}).get("error_message", "unknown")
                logger.error("CoinGecko API error on %s: %s", path, err)
                return None
            return data
        except httpx.HTTPStatusError as exc:
            logger.error("CoinGecko HTTP %s on %s: %s", exc.response.status_code, path, exc.response.text[:500])
            return None
        except httpx.TimeoutException:
            logger.error("CoinGecko timeout on %s", path)
            return None
        except httpx.RequestError as exc:
            logger.error("CoinGecko request error on %s: %s", path, str(exc))
            return None
        except Exception:
            logger.exception("CoinGecko unexpected error on %s", path)
            return None

    # ------------------------------------------------------------------ #
    # Public API methods
    # ------------------------------------------------------------------ #

    async def search_coin(self, name: str) -> dict | None:
        if not name:
            return None
        data = await self._get("/search", params={"query": name})
        if not data or not isinstance(data, dict):
            return None
        coins = data.get("coins", [])
        if not isinstance(coins, list) or not coins:
            return None

        search_lower = name.lower().strip()
        # Prefer exact symbol match
        for c in coins:
            if c.get("symbol", "").lower() == search_lower:
                return c
        # Fallback to best market-cap rank
        def _rank(c: dict) -> int:
            r = c.get("market_cap_rank")
            return r if isinstance(r, int) else 999_999
        return sorted(coins, key=_rank)[0]

    async def get_coin_data(self, coin_id: str) -> dict | None:
        if not coin_id:
            return None
        params = {
            "localization": "false",
            "tickers": "false",
            "market_data": "true",
            "community_data": "false",
            "developer_data": "false",
            "sparkline": "false",
        }
        return await self._get(f"/coins/{coin_id}", params=params)

    # ------------------------------------------------------------------ #
    # Enrichment
    # ------------------------------------------------------------------ #

    async def enrich(self, project_name: str, ticker: str | None = None) -> dict | None:
        # CoinGecko free tier works without key, but respect timeout
        try:
            search_term = ticker or project_name
            coin = await self.search_coin(search_term)
            if not coin and ticker and project_name:
                coin = await self.search_coin(project_name)
            if not coin:
                logger.info("CoinGecko: no coin match for '%s'", search_term)
                return None

            coin_id = coin.get("id", "")
            if not coin_id:
                return None

            data = await self.get_coin_data(coin_id)
            if not data:
                return None

            return self._parse(data)
        except Exception:
            logger.exception("CoinGecko enrichment failed for '%s'", project_name)
            return None

    # ------------------------------------------------------------------ #
    # Parsing
    # ------------------------------------------------------------------ #

    def _parse(self, data: dict) -> dict:
        md = data.get("market_data") or {}
        if not isinstance(md, dict):
            md = {}

        def _f(key: str) -> float | None:
            v = md.get(key)
            return float(v) if isinstance(v, (int, float)) else None

        def _f_usd(key: str) -> float | None:
            v = md.get(key, {})
            if isinstance(v, dict):
                usd = v.get("usd")
                return float(usd) if isinstance(usd, (int, float)) else None
            return float(v) if isinstance(v, (int, float)) else None

        # Price change 30d
        price_change_30d: float | None = None
        for k in ("price_change_percentage_30d", "price_change_30d"):
            v = md.get(k)
            if v is not None:
                price_change_30d = float(v)
                break
        if price_change_30d is None:
            v = md.get("price_change_percentage_30d_in_currency", {}).get("usd")
            if v is not None:
                price_change_30d = float(v)

        # Exchange count
        exchange_count: int | None = None
        tickers = data.get("tickers")
        if isinstance(tickers, list):
            exchange_count = len(tickers)

        return {
            "market_cap_usd": _f_usd("market_cap") or _f("market_cap"),
            "fdv_usd": _f_usd("fully_diluted_valuation") or _f("fully_diluted_valuation"),
            "current_price": _f_usd("current_price") or _f("current_price"),
            "volume_24h": _f_usd("total_volume") or _f("total_volume"),
            "price_change_30d": price_change_30d,
            "circulating_supply": _f("circulating_supply"),
            "total_supply": _f("total_supply"),
            "max_supply": _f("max_supply"),
            "ath": _f_usd("ath") or _f("ath"),
            "exchange_count": exchange_count,
            "coin_id": data.get("id", ""),
        }

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "CoinGeckoClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()
