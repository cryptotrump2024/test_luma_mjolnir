"""
Luma DealFlow — Apollo.io Async Client
Production-grade async client for Apollo.io API.
https://api.apollo.io/v1

Auth    : ``X-Api-Key`` header.
Extracts: contacts (name, title, email, linkedin_url), organisation data.
Free tier: 10 000 credits / month.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

BASE_URL = "https://api.apollo.io/v1"
DEFAULT_TIMEOUT = 30.0

PRIORITY_ROLES = [
    "founder", "ceo", "cto", "cfo", "coo", "chief",
    "head", "vp", "vice president", "director",
    "bd", "business development", "partnerships",
    "growth", "treasury", "token", "investor relations",
]


class ApolloClient:
    """Async client for the Apollo.io API.

    Methods
    -------
    search_people(company_name: str, role: str | None = None) -> dict | None
        POST /mixed_people/search.
    enrich_person(name: str, company: str) -> dict | None
        POST /people/match.
    enrich(project_name: str) -> dict | None
        Search for key contacts; returns flat dict.
    """

    def __init__(self, timeout: float | None = None) -> None:
        settings = get_settings()
        self._api_key = settings.apollo_api_key or ""
        self._timeout = timeout or getattr(settings, 'ENRICHMENT_TIMEOUT_SECONDS', None) or DEFAULT_TIMEOUT

        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "X-Api-Key": self._api_key,
            },
            timeout=self._timeout,
            follow_redirects=True,
        )

    # ------------------------------------------------------------------ #
    # Low-level helpers
    # ------------------------------------------------------------------ #

    async def _request(
        self, method: str, path: str, json_body: dict | None = None, params: dict | None = None
    ) -> dict | None:
        if not self._api_key:
            logger.warning("Apollo API key not configured — skipping %s", path)
            return None
        try:
            if method.upper() == "POST":
                response = await self._client.post(path, json=json_body, params=params)
            else:
                response = await self._client.get(path, params=params)
            response.raise_for_status()
            data = response.json()
            if isinstance(data, dict):
                error = data.get("error") or data.get("errors")
                if error:
                    logger.error("Apollo API error on %s: %s", path, error)
                    return None
            return data
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 422:
                logger.info("Apollo: no match for %s", path)
                return None
            logger.error("Apollo HTTP %s on %s: %s", exc.response.status_code, path, exc.response.text[:500])
            return None
        except httpx.TimeoutException:
            logger.error("Apollo timeout on %s", path)
            return None
        except httpx.RequestError as exc:
            logger.error("Apollo request error on %s: %s", path, str(exc))
            return None
        except Exception:
            logger.exception("Apollo unexpected error on %s", path)
            return None

    # ------------------------------------------------------------------ #
    # Public API methods
    # ------------------------------------------------------------------ #

    async def search_people(self, company_name: str, role: str | None = None) -> dict | None:
        if not company_name:
            return None
        payload: Dict[str, Any] = {
            "q_organization_domains": company_name.lower().replace(" ", ""),
            "page": 1,
            "per_page": 25,
        }
        if role:
            payload["person_titles[]"] = [role]
        return await self._request("POST", "/mixed_people/search", json_body=payload)

    async def enrich_person(self, name: str, company: str) -> dict | None:
        if not name or not company:
            return None
        domain = company.lower().replace(" ", "").replace("https://", "").replace("http://", "").replace("www.", "").split("/")[0]
        payload = {
            "first_name": name.split()[0] if name else "",
            "last_name": " ".join(name.split()[1:]) if " " in name else "",
            "domain": domain,
        }
        data = await self._request("POST", "/people/match", json_body=payload)
        if isinstance(data, dict) and "person" in data:
            return data["person"]
        return data if isinstance(data, dict) else None

    # ------------------------------------------------------------------ #
    # Enrichment
    # ------------------------------------------------------------------ #

    async def enrich(self, project_name: str) -> dict | None:
        if not project_name:
            return None
        if not self._api_key:
            return None
        try:
            all_contacts: List[Dict[str, Any]] = []

            # Broad search
            broad = await self.search_people(project_name)
            if broad and isinstance(broad, dict):
                contacts = broad.get("contacts") or broad.get("people") or []
                if isinstance(contacts, list):
                    all_contacts.extend(contacts)

            # Targeted role searches if few results
            if len(all_contacts) < 3:
                for role in ("CEO", "Founder", "BD", "CTO"):
                    if len(all_contacts) >= 5:
                        break
                    result = await self.search_people(project_name, role=role)
                    if result and isinstance(result, dict):
                        contacts = result.get("contacts") or result.get("people") or []
                        if isinstance(contacts, list):
                            for c in contacts:
                                if not any(existing.get("name") == c.get("name") for existing in all_contacts):
                                    all_contacts.append(c)

            return self._parse(all_contacts)
        except Exception:
            logger.exception("Apollo enrichment failed for '%s'", project_name)
            return None

    # ------------------------------------------------------------------ #
    # Parsing
    # ------------------------------------------------------------------ #

    def _parse(self, contacts: List[Dict[str, Any]]) -> dict:
        parsed: List[Dict[str, Any]] = []
        seen: set = set()

        for c in contacts:
            if not isinstance(c, dict):
                continue
            name = c.get("name") or c.get("full_name", "")
            if not name or name in seen:
                continue
            seen.add(name)

            title = c.get("title") or c.get("headline") or c.get("job_title", "")
            email = c.get("email") or c.get("work_email") or c.get("email_address", "")
            linkedin = c.get("linkedin_url") or c.get("linkedin", "")
            if not linkedin:
                li_id = c.get("linkedin_public_id") or c.get("li_public_id", "")
                if li_id:
                    linkedin = f"https://linkedin.com/in/{li_id}"
            twitter = c.get("twitter_url") or c.get("twitter", "")

            parsed.append({
                "name": name,
                "title": title,
                "email": email,
                "linkedin_url": linkedin,
                "twitter_url": twitter,
                "priority_score": self._score_role(title),
            })

        parsed.sort(key=lambda x: x.get("priority_score", 0), reverse=True)
        for p in parsed:
            p.pop("priority_score", None)

        return {"contacts": parsed[:10]}

    @staticmethod
    def _score_role(title: str) -> int:
        t = title.lower()
        for keyword, points in [
            ("founder", 10), ("ceo", 10), ("chief executive", 10),
            ("cfo", 8), ("cto", 8), ("coo", 8), ("president", 8),
            ("head of", 7), ("vp ", 7), ("vice president", 7),
            ("director", 6), ("bd", 6), ("business development", 6),
            ("partnerships", 6), ("growth", 5), ("treasury", 5),
            ("token", 5), ("investor relations", 5),
        ]:
            if keyword in t:
                return points
        return 0

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "ApolloClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()
