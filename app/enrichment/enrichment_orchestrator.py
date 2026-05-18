"""
Luma DealFlow — Enrichment Orchestrator
Runs all enrichment clients in **parallel** via ``asyncio.gather``,
merges partial results into a single response dict,
and tracks which data sources succeeded vs. failed.

Target runtime: < 60 seconds total (all sources concurrent).
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Dict, List, Optional

from app.core.config import get_settings

from .apollo_client import ApolloClient
from .coingecko_client import CoinGeckoClient
from .defillama_client import DefiLlamaClient
from .hunter_client import HunterClient
from .rootdata_client import RootDataClient
from .twitter_client import TwitterClient

logger = logging.getLogger(__name__)

SOURCE_ROOTDATA = "rootdata"
SOURCE_DEFILLAMA = "defillama"
SOURCE_COINGECKO = "coingecko"
SOURCE_TWITTER = "twitter"
SOURCE_APOLLO = "apollo"
SOURCE_HUNTER = "hunter"

ALL_SOURCES = [
    SOURCE_ROOTDATA,
    SOURCE_DEFILLAMA,
    SOURCE_COINGECKO,
    SOURCE_TWITTER,
    SOURCE_APOLLO,
    SOURCE_HUNTER,
]


class EnrichmentOrchestrator:
    """Orchestrates parallel enrichment across all external data sources.

    Usage::

        orchestrator = EnrichmentOrchestrator()
        response = await orchestrator.enrich_lead(deal_id, project_name, ...)

    Each source runs in its own asyncio Task so a single failure does not
    block the others.
    """

    def __init__(self) -> None:
        self.rootdata = RootDataClient()
        self.defillama = DefiLlamaClient()
        self.coingecko = CoinGeckoClient()
        self.twitter = TwitterClient()
        self.apollo = ApolloClient()
        self.hunter = HunterClient()

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    async def enrich_lead(
        self,
        deal_id: str,
        project_name: str,
        ticker: str | None = None,
        twitter_handle: str | None = None,
        website_url: str | None = None,
    ) -> dict:
        """
        Enrich a deal by running all data sources concurrently.

        Parameters
        ----------
        deal_id: str
            Unique deal identifier.
        project_name: str
            Project name to search for.
        ticker: str | None
            Token ticker symbol.
        twitter_handle: str | None
            Twitter handle (without ``@``).
        website_url: str | None
            Project website URL.

        Returns
        -------
        dict
            Enrichment response with ``results`` (list of EnrichmentResult),
            ``total_sources``, ``hits``, ``runtime_ms``.
        """
        if not project_name:
            logger.warning("Cannot enrich: project_name is empty (deal_id=%s)", deal_id)
            return self._build_response(deal_id, [], 0)

        logger.info(
            "Starting parallel enrichment for '%s' (ticker=%s, twitter=%s, website=%s)",
            project_name, ticker, twitter_handle, website_url,
        )

        t0 = time.monotonic()

        # Launch ALL enrichment calls as concurrent tasks
        tasks = [
            asyncio.create_task(
                self._safe_enrich(SOURCE_ROOTDATA, self.rootdata.enrich(project_name, ticker)),
                name=f"enrich_{SOURCE_ROOTDATA}",
            ),
            asyncio.create_task(
                self._safe_enrich(SOURCE_DEFILLAMA, self.defillama.enrich(project_name, ticker)),
                name=f"enrich_{SOURCE_DEFILLAMA}",
            ),
            asyncio.create_task(
                self._safe_enrich(SOURCE_COINGECKO, self.coingecko.enrich(project_name, ticker)),
                name=f"enrich_{SOURCE_COINGECKO}",
            ),
            asyncio.create_task(
                self._safe_enrich(SOURCE_TWITTER, self._enrich_twitter(twitter_handle)),
                name=f"enrich_{SOURCE_TWITTER}",
            ),
            asyncio.create_task(
                self._safe_enrich(SOURCE_APOLLO, self.apollo.enrich(project_name)),
                name=f"enrich_{SOURCE_APOLLO}",
            ),
            asyncio.create_task(
                self._safe_enrich(SOURCE_HUNTER, self._enrich_hunter(website_url)),
                name=f"enrich_{SOURCE_HUNTER}",
            ),
        ]

        raw_results = await asyncio.gather(*tasks, return_exceptions=False)
        runtime_ms = int((time.monotonic() - t0) * 1000)

        # Build EnrichmentResult objects
        results: List[dict] = []
        hits = 0
        for source, result in zip(ALL_SOURCES, raw_results):
            if isinstance(result, Exception):
                results.append({
                    "source": source,
                    "status": "error",
                    "data": None,
                    "error": f"{type(result).__name__}: {result}",
                })
                logger.error("Source '%s' failed: %s", source, result)
            elif result is None:
                results.append({
                    "source": source,
                    "status": "miss",
                    "data": None,
                    "error": None,
                })
                logger.info("Source '%s' returned no data", source)
            else:
                results.append({
                    "source": source,
                    "status": "hit",
                    "data": result,
                    "error": None,
                })
                hits += 1

        logger.info(
            "Enrichment done for '%s': %s/%s hits in %dms",
            project_name, hits, len(ALL_SOURCES), runtime_ms,
        )

        return self._build_response(deal_id, results, hits, runtime_ms)

    # ------------------------------------------------------------------ #
    # Safe wrapper
    # ------------------------------------------------------------------ #

    async def _safe_enrich(self, source: str, coro: Any) -> Any:
        """Run a coroutine, returning either its result or the Exception."""
        try:
            return await coro
        except Exception as exc:
            logger.error("Source '%s' raised: %s", source, exc)
            return exc

    # ------------------------------------------------------------------ #
    # Conditional enrichers
    # ------------------------------------------------------------------ #

    async def _enrich_twitter(self, twitter_handle: str | None) -> dict | None:
        if not twitter_handle:
            logger.debug("Skipping Twitter: no handle")
            return None
        try:
            return await self.twitter.enrich(twitter_handle)
        except Exception:
            logger.exception("Twitter enrichment wrapper failed")
            return None

    async def _enrich_hunter(self, website_url: str | None) -> dict | None:
        if not website_url:
            logger.debug("Skipping Hunter: no website")
            return None
        try:
            return await self.hunter.enrich(website_url)
        except Exception:
            logger.exception("Hunter enrichment wrapper failed")
            return None

    # ------------------------------------------------------------------ #
    # Response builder
    # ------------------------------------------------------------------ #

    @staticmethod
    def _build_response(
        deal_id: str, results: List[dict], hits: int, runtime_ms: int = 0
    ) -> dict:
        return {
            "deal_id": deal_id,
            "results": results,
            "total_sources": len(ALL_SOURCES),
            "hits": hits,
            "runtime_ms": runtime_ms,
        }

    # ------------------------------------------------------------------ #
    # Lifecycle
    # ------------------------------------------------------------------ #

    async def close_all(self) -> None:
        await asyncio.gather(
            self.rootdata.close(),
            self.defillama.close(),
            self.coingecko.close(),
            self.twitter.close(),
            self.apollo.close(),
            self.hunter.close(),
            return_exceptions=True,
        )

    async def __aenter__(self) -> "EnrichmentOrchestrator":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close_all()
