"""
Luma DealFlow — DefiLlama Async Client
Production-grade async client for DefiLlama API.
https://api.llama.fi

Auth    : None required (free tier); optional ``apikey`` query param for pro.
Extracts: TVL, TVL change 30d, treasury USD, fees 30d, revenue 30d,
          unlock schedule, next unlock date/size.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

BASE_URL = "https://api.llama.fi"
DEFAULT_TIMEOUT = 30.0


class DefiLlamaClient:
    """Async client for the DefiLlama API.

    Methods
    -------
    search_protocol(name: str) -> dict | None
        Fuzzy-match a protocol name against the cached /protocols list.
    get_protocol_tvl(slug: str) -> dict | None
        Fetch TVL, fees, revenue via GET /protocol/{slug}.
    get_treasury(slug: str) -> dict | None
        Fetch treasury via GET /protocol/{slug}/treasury.
    get_unlocks(token: str) -> dict | None
        Fetch unlock schedule via GET /emissions/{token}.
    enrich(project_name: str, ticker: str | None = None) -> dict | None
        Orchestrates search + TVL + treasury + unlocks; returns flat dict.
    """

    def __init__(self, timeout: float | None = None) -> None:
        settings = get_settings()
        self._api_key = settings.defillama_api_key or ""
        self._timeout = timeout or getattr(settings, 'ENRICHMENT_TIMEOUT_SECONDS', None) or DEFAULT_TIMEOUT
        self._protocols_cache: List[Dict[str, Any]] | None = None

        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={"Accept": "application/json"},
            timeout=self._timeout,
            follow_redirects=True,
        )

    # ------------------------------------------------------------------ #
    # Low-level helpers
    # ------------------------------------------------------------------ #

    async def _get(self, path: str, params: dict | None = None) -> dict | None:
        query = dict(params or {})
        if self._api_key:
            query["apikey"] = self._api_key
        try:
            response = await self._client.get(path, params=query)
            response.raise_for_status()
            data = response.json()
            if isinstance(data, dict) and data.get("error"):
                logger.error("DefiLlama API error on %s: %s", path, data.get("message"))
                return None
            return data
        except httpx.HTTPStatusError as exc:
            logger.error(
                "DefiLlama HTTP %s on %s: %s",
                exc.response.status_code,
                path,
                exc.response.text[:500],
            )
            return None
        except httpx.TimeoutException:
            logger.error("DefiLlama timeout on %s", path)
            return None
        except httpx.RequestError as exc:
            logger.error("DefiLlama request error on %s: %s", path, str(exc))
            return None
        except Exception:
            logger.exception("DefiLlama unexpected error on %s", path)
            return None

    # ------------------------------------------------------------------ #
    # Cached protocol list
    # ------------------------------------------------------------------ #

    async def _get_protocols_list(self) -> List[Dict[str, Any]]:
        if self._protocols_cache is not None:
            return self._protocols_cache
        data = await self._get("/protocols")
        self._protocols_cache = data if isinstance(data, list) else []
        return self._protocols_cache

    # ------------------------------------------------------------------ #
    # Public API methods
    # ------------------------------------------------------------------ #

    async def search_protocol(self, name: str) -> dict | None:
        if not name:
            return None
        protocols = await self._get_protocols_list()
        if not protocols:
            return None
        search_lower = name.lower().strip()

        # Exact match
        for p in protocols:
            if p.get("name", "").lower() == search_lower or p.get("slug", "").lower() == search_lower:
                return p
        # Symbol match
        for p in protocols:
            if (p.get("symbol") or "").lower() == search_lower:
                return p
        # Partial match
        for p in protocols:
            if search_lower in p.get("name", "").lower() or search_lower in p.get("slug", "").lower():
                return p
        # Token in name
        for p in protocols:
            token = (p.get("symbol") or "").lower()
            if token and token in search_lower:
                return p

        logger.info("DefiLlama: no protocol match for '%s'", name)
        return None

    async def get_protocol_tvl(self, slug: str) -> dict | None:
        if not slug:
            return None
        return await self._get(f"/protocol/{slug}")

    async def get_treasury(self, slug: str) -> dict | None:
        if not slug:
            return None
        return await self._get(f"/protocol/{slug}/treasury")

    async def get_unlocks(self, token: str) -> dict | None:
        if not token:
            return None
        return await self._get(f"/emissions/{token}")

    # ------------------------------------------------------------------ #
    # Enrichment
    # ------------------------------------------------------------------ #

    async def enrich(self, project_name: str, ticker: str | None = None) -> dict | None:
        try:
            protocol = await self.search_protocol(project_name)
            if not protocol and ticker:
                protocol = await self.search_protocol(ticker)
            if not protocol:
                return None

            slug = protocol.get("slug", "")
            if not slug:
                return None

            tvl_data, treasury_data = await asyncio.gather(
                self.get_protocol_tvl(slug),
                self.get_treasury(slug),
            )

            unlocks_data = None
            if ticker:
                unlocks_data = await self.get_unlocks(ticker.upper())

            return self._parse(protocol, tvl_data or {}, treasury_data, unlocks_data)
        except Exception:
            logger.exception("DefiLlama enrichment failed for '%s'", project_name)
            return None

    # ------------------------------------------------------------------ #
    # Parsing
    # ------------------------------------------------------------------ #

    def _parse(self, protocol: dict, tvl_data: dict, treasury_data: dict | None, unlocks_data: dict | None) -> dict:
        # TVL
        tvl = tvl_data.get("tvl")
        current_tvl: float | None = None
        if isinstance(tvl, (int, float)):
            current_tvl = float(tvl)
        elif isinstance(tvl, list) and tvl:
            current_tvl = float(tvl[-1].get("totalLiquidityUSD", 0))

        # TVL change 30d
        tvl_change_30d: float | None = None
        if isinstance(tvl_data, dict):
            for k in ("change_1m", "tvlPrevMonth", "tvl_change_1m", "change1m"):
                v = tvl_data.get(k)
                if v is not None:
                    tvl_change_30d = float(v)
                    break

        # Treasury
        treasury_usd: float | None = None
        if isinstance(treasury_data, dict):
            treasury_usd = treasury_data.get("tvl") or treasury_data.get("totalUsd")
            if isinstance(treasury_usd, (int, float)):
                treasury_usd = float(treasury_usd)

        # Fees & Revenue
        fees_30d: float | None = None
        revenue_30d: float | None = None
        if isinstance(tvl_data, dict):
            fees_30d = tvl_data.get("fees_30d") or tvl_data.get("fees")
            revenue_30d = tvl_data.get("revenue_30d") or tvl_data.get("revenue")
            metrics = tvl_data.get("metrics", {})
            if isinstance(metrics, dict):
                fees_30d = fees_30d or metrics.get("fees_30d") or metrics.get("fees")
                revenue_30d = revenue_30d or metrics.get("revenue_30d") or metrics.get("revenue")
        if fees_30d is not None:
            fees_30d = float(fees_30d)
        if revenue_30d is not None:
            revenue_30d = float(revenue_30d)

        # Unlock schedule
        unlock_schedule: List[Dict[str, Any]] = []
        next_unlock_date: str | None = None
        next_unlock_size: float | None = None

        if isinstance(unlocks_data, dict):
            raw_sched = unlocks_data.get("data") or unlocks_data.get("schedule") or []
            if isinstance(raw_sched, list):
                for entry in raw_sched:
                    if not isinstance(entry, dict):
                        continue
                    unlock_schedule.append({
                        "date": entry.get("date") or entry.get("timestamp", ""),
                        "tokens": entry.get("tokens") or entry.get("amount"),
                        "usd_value": entry.get("usd_value") or entry.get("value"),
                        "category": entry.get("category") or entry.get("type", ""),
                    })
                if unlock_schedule:
                    first = unlock_schedule[0]
                    next_unlock_date = str(first.get("date", "")) or None
                    nxt = first.get("tokens") or first.get("usd_value")
                    next_unlock_size = float(nxt) if isinstance(nxt, (int, float)) else None

        return {
            "tvl_usd": current_tvl,
            "tvl_change_30d": tvl_change_30d,
            "treasury_usd": treasury_usd,
            "fees_30d": fees_30d,
            "revenue_30d": revenue_30d,
            "unlock_schedule": unlock_schedule,
            "next_unlock_date": next_unlock_date,
            "next_unlock_size": next_unlock_size,
        }

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "DefiLlamaClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()
