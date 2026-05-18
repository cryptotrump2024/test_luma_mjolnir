"""
Luma DealFlow — Hunter.io Async Client
Production-grade async client for Hunter.io API.
https://api.hunter.io/v2

Auth    : ``api_key`` query parameter.
Extracts: email_pattern, candidate_emails, deliverability_score.
Free tier: 25 searches / month.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

BASE_URL = "https://api.hunter.io/v2"
DEFAULT_TIMEOUT = 30.0


class HunterClient:
    """Async client for the Hunter.io email discovery API.

    Methods
    -------
    domain_search(domain: str) -> dict | None
        GET /domain-search — find email patterns and addresses.
    find_email(domain: str, first_name: str, last_name: str) -> dict | None
        GET /email-finder — find a specific person's email.
    enrich(website_url: str) -> dict | None
        Domain search; returns flat dict.
    """

    def __init__(self, timeout: float | None = None) -> None:
        settings = get_settings()
        self._api_key = settings.hunter_api_key or ""
        self._timeout = timeout or getattr(settings, 'ENRICHMENT_TIMEOUT_SECONDS', None) or DEFAULT_TIMEOUT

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
        if not self._api_key:
            logger.warning("Hunter API key not configured — skipping %s", path)
            return None
        query = dict(params or {})
        query["api_key"] = self._api_key
        try:
            response = await self._client.get(path, params=query)
            response.raise_for_status()
            data = response.json()
            if isinstance(data, dict):
                errs = data.get("errors")
                if errs:
                    logger.error("Hunter API error on %s: %s", path, errs)
                    return None
                if "data" in data:
                    return data
            return data
        except httpx.HTTPStatusError as exc:
            logger.error("Hunter HTTP %s on %s: %s", exc.response.status_code, path, exc.response.text[:500])
            return None
        except httpx.TimeoutException:
            logger.error("Hunter timeout on %s", path)
            return None
        except httpx.RequestError as exc:
            logger.error("Hunter request error on %s: %s", path, str(exc))
            return None
        except Exception:
            logger.exception("Hunter unexpected error on %s", path)
            return None

    # ------------------------------------------------------------------ #
    # Public API methods
    # ------------------------------------------------------------------ #

    async def domain_search(self, domain: str) -> dict | None:
        clean = self._clean_domain(domain)
        if not clean:
            return None
        return await self._get("/domain-search", params={"domain": clean})

    async def find_email(self, domain: str, first_name: str, last_name: str) -> dict | None:
        clean = self._clean_domain(domain)
        if not clean or not first_name or not last_name:
            return None
        return await self._get("/email-finder", params={
            "domain": clean,
            "first_name": first_name,
            "last_name": last_name,
        })

    @staticmethod
    def _clean_domain(url_or_domain: str) -> str:
        if not url_or_domain:
            return ""
        d = url_or_domain.lower().strip()
        d = d.replace("https://", "").replace("http://", "").replace("www.", "")
        return d.split("/")[0].split(":")[0].split("?")[0]

    # ------------------------------------------------------------------ #
    # Enrichment
    # ------------------------------------------------------------------ #

    async def enrich(self, website_url: str) -> dict | None:
        if not website_url:
            return None
        if not self._api_key:
            return None
        try:
            result = await self.domain_search(website_url)
            if not result:
                return None
            return self._parse(result)
        except Exception:
            logger.exception("Hunter enrichment failed for '%s'", website_url)
            return None

    # ------------------------------------------------------------------ #
    # Parsing
    # ------------------------------------------------------------------ #

    def _parse(self, result: dict) -> dict:
        data = result.get("data", {}) if isinstance(result, dict) else {}
        if not isinstance(data, dict):
            data = {}

        email_pattern: str | None = data.get("pattern") or None
        candidate_emails: List[str] = []
        scores: List[float] = []

        emails = data.get("emails", [])
        if isinstance(emails, list):
            for entry in emails:
                if not isinstance(entry, dict):
                    continue
                email = entry.get("value") or entry.get("email", "")
                if email and email not in candidate_emails:
                    candidate_emails.append(email)
                score = entry.get("confidence") or entry.get("score") or entry.get("deliverability_score")
                if isinstance(score, (int, float)):
                    scores.append(float(score))

        deliverability = round(sum(scores) / len(scores), 2) if scores else None

        meta = data.get("meta", {})
        if isinstance(meta, dict) and not email_pattern:
            email_pattern = meta.get("pattern") or meta.get("default_pattern")

        return {
            "email_pattern": email_pattern,
            "candidate_emails": candidate_emails[:20],
            "deliverability_score": deliverability,
        }

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "HunterClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()
