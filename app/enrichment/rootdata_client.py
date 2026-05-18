"""
Luma DealFlow — RootData Async Client
Production-grade async client for RootData API.
https://api.rootdata.com/open

Auth    : API key in header ``apikey: {ROOTDATA_KEY}``
Extracts: project name, description, category, sub-category, team, investors,
          fundraising rounds, token data, social links, total raised.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

BASE_URL = "https://api.rootdata.com/open"
DEFAULT_TIMEOUT = 30.0


class RootDataClient:
    """Async client for the RootData API.

    Methods
    -------
    search_project(name: str) -> dict | None
        Search for a project by name or ticker via POST /ser_inv.
    get_project_details(project_id: str) -> dict | None
        Fetch detailed project info via POST /get_item.
    enrich(project_name: str, ticker: str | None = None) -> dict | None
        Search then fetch details; returns a flat dict of extracted fields.
    """

    def __init__(self, timeout: float | None = None) -> None:
        settings = get_settings()
        self._api_key = settings.rootdata_api_key or ""
        self._timeout = timeout or getattr(settings, 'ENRICHMENT_TIMEOUT_SECONDS', None) or DEFAULT_TIMEOUT
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={"apikey": self._api_key, "Accept": "application/json"},
            timeout=self._timeout,
            follow_redirects=True,
        )

    # ------------------------------------------------------------------ #
    # Low-level helpers
    # ------------------------------------------------------------------ #

    async def _post(self, path: str, payload: dict) -> dict | None:
        """POST JSON to RootData and return parsed JSON, or None on failure."""
        if not self._api_key:
            logger.warning("RootData API key not configured — skipping %s", path)
            return None
        try:
            response = await self._client.post(path, json=payload)
            response.raise_for_status()
            data = response.json()
            if isinstance(data, dict) and data.get("error"):
                logger.error("RootData API error on %s: %s", path, data.get("message"))
                return None
            return data
        except httpx.HTTPStatusError as exc:
            logger.error(
                "RootData HTTP %s on %s: %s",
                exc.response.status_code,
                path,
                exc.response.text[:500],
            )
            return None
        except httpx.TimeoutException:
            logger.error("RootData timeout on %s", path)
            return None
        except httpx.RequestError as exc:
            logger.error("RootData request error on %s: %s", path, str(exc))
            return None
        except Exception:
            logger.exception("RootData unexpected error on %s", path)
            return None

    # ------------------------------------------------------------------ #
    # API methods
    # ------------------------------------------------------------------ #

    async def search_project(self, name: str) -> dict | None:
        """Search for a project by name/ticker. Returns the best match."""
        result = await self._post("/ser_inv", {"name": name, "page": 1, "page_size": 10})
        if not result or not isinstance(result, dict):
            return None
        data = result.get("data", result.get("result", []))
        if isinstance(data, list) and data:
            return data[0]
        if isinstance(data, dict):
            return data
        return None

    async def get_project_details(self, project_id: str) -> dict | None:
        """Fetch detailed project information by project ID."""
        if not project_id:
            return None
        result = await self._post("/get_item", {"project_id": project_id})
        if not result or not isinstance(result, dict):
            return None
        return result.get("data", result)

    # ------------------------------------------------------------------ #
    # Enrichment
    # ------------------------------------------------------------------ #

    async def enrich(self, project_name: str, ticker: str | None = None) -> dict | None:
        """Search then fetch details. Returns a flat dict or None."""
        if not self._api_key:
            return None
        try:
            search_term = ticker or project_name
            project = await self.search_project(search_term)
            if not project:
                logger.info("RootData: no match for '%s'", search_term)
                return None

            project_id = project.get("project_id") or project.get("id")
            if not project_id:
                logger.warning("RootData: matched project but no project_id")
                return None

            details = await self.get_project_details(str(project_id))
            if not details:
                return None

            return self._parse(details)
        except Exception:
            logger.exception("RootData enrichment failed for '%s'", project_name)
            return None

    # ------------------------------------------------------------------ #
    # Parsing
    # ------------------------------------------------------------------ #

    @staticmethod
    def _parse_team(raw: List[Dict[str, Any]]) -> List[Dict[str, str]]:
        team: List[Dict[str, str]] = []
        for m in raw:
            if not isinstance(m, dict):
                continue
            entry: Dict[str, Any] = {
                "name": m.get("name") or m.get("full_name", ""),
                "role": m.get("role") or m.get("title", ""),
            }
            socials = {k: str(v) for k, v in m.items() if k in ("twitter", "linkedin", "github", "telegram") and v}
            if socials:
                entry["socials"] = socials
            team.append(entry)
        return team

    @staticmethod
    def _parse_investors(raw: Any) -> List[str]:
        if isinstance(raw, list):
            return [str(i) for i in raw if i]
        if isinstance(raw, dict):
            return [str(v) for v in raw.values() if v]
        return []

    @staticmethod
    def _parse_rounds(raw: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for r in raw:
            if not isinstance(r, dict):
                continue
            out.append({
                "round": r.get("round") or r.get("name", ""),
                "amount": r.get("amount") or r.get("raised"),
                "date": r.get("date") or r.get("announced_date", ""),
                "valuation": r.get("valuation"),
                "lead_investor": r.get("lead_investor") or r.get("lead", ""),
            })
        return out

    @staticmethod
    def _parse_token(raw: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "ticker": raw.get("ticker") or raw.get("symbol", ""),
            "contract_address": raw.get("contract_address") or raw.get("address", ""),
            "chain": raw.get("chain") or raw.get("platform", ""),
            "price": raw.get("price"),
            "market_cap": raw.get("market_cap"),
            "circulating_supply": raw.get("circulating_supply"),
            "total_supply": raw.get("total_supply"),
        }

    @staticmethod
    def _parse_socials(raw: Dict[str, Any]) -> Dict[str, str]:
        mapping = {"twitter": "twitter", "x": "twitter", "discord": "discord",
                   "telegram": "telegram", "github": "github", "website": "website",
                   "medium": "medium", "linkedin": "linkedin"}
        return {mapped: str(raw[k]) for k, mapped in mapping.items() if raw.get(k)}

    def _parse(self, d: dict) -> dict:
        """Convert raw RootData details into a flat enrichment dict."""
        raw_team = d.get("team_members") or d.get("team") or []
        raw_investors = d.get("investors") or d.get("backers", [])
        raw_rounds = d.get("fundraising_rounds") or d.get("funding_rounds") or []
        raw_token = d.get("token") or d.get("token_data") or {}
        raw_socials = d.get("socials") or d.get("social_links") or d or {}

        total_raised = d.get("total_raised") or d.get("total_funding")
        if isinstance(total_raised, str):
            try:
                total_raised = int(float(total_raised.replace("$", "").replace(",", "").strip()))
            except ValueError:
                total_raised = None

        return {
            "project_id": str(d.get("project_id") or d.get("id", "")),
            "description": d.get("description") or d.get("overview") or None,
            "category": d.get("category") or d.get("sector") or None,
            "sub_category": d.get("sub_category") or d.get("sub_sector") or None,
            "team": self._parse_team(raw_team) if isinstance(raw_team, list) else [],
            "investors": self._parse_investors(raw_investors),
            "fundraising_rounds": self._parse_rounds(raw_rounds) if isinstance(raw_rounds, list) else [],
            "token_data": self._parse_token(raw_token) if isinstance(raw_token, dict) else {},
            "social_links": self._parse_socials(raw_socials) if isinstance(raw_socials, dict) else {},
            "total_raised_usd": int(total_raised) if isinstance(total_raised, (int, float)) else None,
        }

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "RootDataClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()
