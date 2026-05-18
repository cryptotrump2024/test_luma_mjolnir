"""
Luma DealFlow — Twitter API Async Client
Production-grade async client for TwitterAPI.io.
https://api.twitterapi.io

Auth    : ``X-API-Key`` header.
Extracts: follower_count, recent_tweet_count, last_active, mentions_count,
          narrative_keywords.
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections import Counter
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

BASE_URL = "https://api.twitterapi.io/twitter"
DEFAULT_TIMEOUT = 30.0

NARRATIVE_KEYWORDS = [
    "funding", "raise", "seed", "series a", "valuation",
    "partnership", "launch", "mainnet", "testnet", "token",
    "airdrop", " DeFi ", "NFT", "L2", "rollup", "zk",
    "governance", "DAO", "staking", "yield", "protocol",
    "ecosystem", "grant", "hackathon", "roadmap", "milestone",
    "TGE", "IDO", "ICO", "OTC", "strategic", "allocation",
]


class TwitterClient:
    """Async client for the TwitterAPI.io service.

    Methods
    -------
    get_user_info(handle: str) -> dict | None
        Fetch profile via GET /user/info.
    get_recent_tweets(handle: str) -> list[dict] | None
        Fetch recent tweets via GET /user/last_tweets.
    enrich(twitter_handle: str) -> dict | None
        Fetch profile + tweets in parallel; returns flat dict.
    """

    def __init__(self, timeout: float | None = None) -> None:
        settings = get_settings()
        self._api_key = settings.twitter_api_key or ""
        self._timeout = timeout or getattr(settings, 'ENRICHMENT_TIMEOUT_SECONDS', None) or DEFAULT_TIMEOUT

        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={"Accept": "application/json", "X-API-Key": self._api_key},
            timeout=self._timeout,
            follow_redirects=True,
        )

    # ------------------------------------------------------------------ #
    # Low-level helpers
    # ------------------------------------------------------------------ #

    async def _get(self, path: str, params: dict | None = None) -> dict | None:
        if not self._api_key:
            logger.warning("Twitter API key not configured — skipping %s", path)
            return None
        try:
            response = await self._client.get(path, params=params)
            response.raise_for_status()
            data = response.json()
            if isinstance(data, dict) and "data" in data:
                inner = data["data"]
                if isinstance(inner, dict):
                    inner["_meta"] = {k: v for k, v in data.items() if k != "data"}
                return inner
            return data
        except httpx.HTTPStatusError as exc:
            logger.error("Twitter HTTP %s on %s: %s", exc.response.status_code, path, exc.response.text[:500])
            return None
        except httpx.TimeoutException:
            logger.error("Twitter timeout on %s", path)
            return None
        except httpx.RequestError as exc:
            logger.error("Twitter request error on %s: %s", path, str(exc))
            return None
        except Exception:
            logger.exception("Twitter unexpected error on %s", path)
            return None

    # ------------------------------------------------------------------ #
    # Public API methods
    # ------------------------------------------------------------------ #

    async def get_user_info(self, handle: str) -> dict | None:
        clean = handle.lstrip("@").strip()
        if not clean:
            return None
        return await self._get("/user/info", params={"userName": clean})

    async def get_recent_tweets(self, handle: str) -> List[dict] | None:
        clean = handle.lstrip("@").strip()
        if not clean:
            return None
        data = await self._get("/user/last_tweets", params={"userName": clean})
        if not data:
            return None
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            tweets = data.get("tweets") or data.get("data") or data.get("results", [])
            if isinstance(tweets, list):
                return tweets
        return None

    # ------------------------------------------------------------------ #
    # Enrichment
    # ------------------------------------------------------------------ #

    async def enrich(self, twitter_handle: str) -> dict | None:
        if not twitter_handle or not self._api_key:
            return None
        try:
            clean = twitter_handle.lstrip("@").strip()
            profile, tweets = await asyncio.gather(
                self.get_user_info(clean),
                self.get_recent_tweets(clean),
            )
            return self._parse(profile, tweets)
        except Exception:
            logger.exception("Twitter enrichment failed for '%s'", twitter_handle)
            return None

    # ------------------------------------------------------------------ #
    # Parsing
    # ------------------------------------------------------------------ #

    def _parse(self, profile: dict | None, tweets: List[dict] | None) -> dict:
        follower_count: int | None = None
        last_active: str | None = None

        if isinstance(profile, dict):
            for key in ("followers_count", "followers", "public_metrics.followers_count"):
                val = profile.get(key)
                if val is not None:
                    try:
                        follower_count = int(val)
                        break
                    except (ValueError, TypeError):
                        continue
            if follower_count is None:
                pm = profile.get("public_metrics", {})
                if isinstance(pm, dict):
                    fc = pm.get("followers_count")
                    if fc is not None:
                        follower_count = int(fc)
            status = profile.get("status")
            if isinstance(status, dict):
                last_active = status.get("created_at") or status.get("date")

        recent_tweet_count = 0
        mentions_count = 0
        narrative_keywords: List[str] = []

        if isinstance(tweets, list):
            recent_tweet_count = len(tweets)
            all_text_lower = ""
            most_recent_date: str | None = None

            for t in tweets:
                if not isinstance(t, dict):
                    continue
                text = t.get("text") or t.get("full_text", "")
                all_text_lower += f" {text.lower()}"
                mentions_count += len(re.findall(r"@\w+", text))
                tweet_date = t.get("created_at") or t.get("date")
                if tweet_date and not most_recent_date:
                    most_recent_date = str(tweet_date)

            if most_recent_date and not last_active:
                last_active = most_recent_date

            counts = Counter()
            for kw in NARRATIVE_KEYWORDS:
                c = all_text_lower.count(kw.lower())
                if c > 0:
                    counts[kw] = c
            narrative_keywords = [kw for kw, _ in counts.most_common(10)]

        return {
            "follower_count": follower_count,
            "recent_tweet_count": recent_tweet_count,
            "last_active": last_active,
            "mentions_count": mentions_count,
            "narrative_keywords": narrative_keywords,
        }

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "TwitterClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()
