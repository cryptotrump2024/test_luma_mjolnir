"""
Luma DealFlow — Smartlead API Client (Spec §15)

Async HTTP client for Smartlead email campaign management.
Handles campaign creation, lead management, sequence updates, and analytics.
"""

import logging
from typing import Any, Dict, List, Optional

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class SmartleadAPIError(Exception):
    """Raised when Smartlead API returns an error."""

    def __init__(self, message: str, status_code: int = 0, response_body: str = ""):
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body


class SmartleadClient:
    """
    Async client for the Smartlead API v1.

    Base URL: https://server.smartlead.ai/api/v1
    All endpoints require ?api_key= query parameter.
    """

    def __init__(self):
        self.settings = get_settings()
        self.base_url = self.settings.smartlead_base_url.rstrip("/")
        self.api_key = self.settings.smartlead_api_key
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key) and bool(self.base_url)

    def _client_instance(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(30.0, connect=10.0),
                headers={"Content-Type": "application/json"},
            )
        return self._client

    def _url(self, path: str) -> str:
        """Build a Smartlead API URL with the API key."""
        separator = "&" if "?" in path else "?"
        return f"{self.base_url}{path}{separator}api_key={self.api_key}"

    # ----------------------------------------------------------
    # Core HTTP (with retry)
    # ----------------------------------------------------------

    @retry(
        retry=retry_if_exception_type((httpx.NetworkError, httpx.TimeoutException)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    async def _get(self, path: str) -> Dict[str, Any]:
        """Execute a GET request against the Smartlead API."""
        if not self.is_configured:
            logger.warning("Smartlead not configured — GET returning empty")
            return {}

        client = self._client_instance()
        url = self._url(path)
        try:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPStatusError as e:
            body = e.response.text[:500] if e.response else ""
            logger.error(f"Smartlead GET {path} failed: HTTP {e.response.status_code} — {body}")
            raise SmartleadAPIError(f"GET {path} failed", e.response.status_code, body)
        except Exception as e:
            logger.error(f"Smartlead GET {path} error: {e}")
            raise

    @retry(
        retry=retry_if_exception_type((httpx.NetworkError, httpx.TimeoutException)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    async def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a POST request against the Smartlead API."""
        if not self.is_configured:
            logger.warning("Smartlead not configured — POST returning empty")
            return {}

        client = self._client_instance()
        url = self._url(path)
        try:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPStatusError as e:
            body = e.response.text[:500] if e.response else ""
            logger.error(f"Smartlead POST {path} failed: HTTP {e.response.status_code} — {body}")
            raise SmartleadAPIError(f"POST {path} failed", e.response.status_code, body)
        except Exception as e:
            logger.error(f"Smartlead POST {path} error: {e}")
            raise

    @retry(
        retry=retry_if_exception_type((httpx.NetworkError, httpx.TimeoutException)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    async def _patch(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a PATCH request against the Smartlead API."""
        if not self.is_configured:
            logger.warning("Smartlead not configured — PATCH returning empty")
            return {}

        client = self._client_instance()
        url = self._url(path)
        try:
            resp = await client.patch(url, json=payload)
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPStatusError as e:
            body = e.response.text[:500] if e.response else ""
            logger.error(f"Smartlead PATCH {path} failed: HTTP {e.response.status_code} — {body}")
            raise SmartleadAPIError(f"PATCH {path} failed", e.response.status_code, body)
        except Exception as e:
            logger.error(f"Smartlead PATCH {path} error: {e}")
            raise

    # ----------------------------------------------------------
    # Campaign Management
    # ----------------------------------------------------------

    async def create_campaign(self, name: str, sequence_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Create a new Smartlead campaign.

        Args:
            name: Campaign name.
            sequence_data: Optional initial sequence data with email templates.

        Returns:
            Campaign dict including 'id' field.
        """
        logger.info(f"[Smartlead] Creating campaign: {name}")
        payload = {"name": name}
        if sequence_data:
            payload.update(sequence_data)

        result = await self._post("/campaigns", payload)
        campaign_id = result.get("id") or result.get("campaign_id")
        if campaign_id:
            logger.info(f"[Smartlead] Campaign created: {campaign_id}")
        return result

    async def list_campaigns(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """List all campaigns, optionally filtered by status."""
        path = "/campaigns"
        if status:
            path = f"{path}?status={status}"
        result = await self._get(path)
        return result if isinstance(result, list) else result.get("data", [])

    async def get_campaign(self, campaign_id: str) -> Dict[str, Any]:
        """Get a single campaign by ID."""
        return await self._get(f"/campaigns/{campaign_id}")

    async def update_campaign(self, campaign_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Update campaign-level settings."""
        return await self._patch(f"/campaigns/{campaign_id}", updates)

    # ----------------------------------------------------------
    # Lead Management
    # ----------------------------------------------------------

    async def add_lead_to_campaign(
        self,
        campaign_id: str,
        lead: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Add a lead to a campaign.

        Args:
            campaign_id: Smartlead campaign ID.
            lead: Dict with keys: email (required), first_name, last_name,
                  company_name, custom_fields, etc.

        Returns:
            Lead creation response from Smartlead.
        """
        logger.info(f"[Smartlead] Adding lead {lead.get('email', 'unknown')} to campaign {campaign_id}")
        path = f"/campaigns/{campaign_id}/leads"
        result = await self._post(path, lead)
        logger.debug(f"[Smartlead] Lead added: {result.get('id', 'unknown')}")
        return result

    async def add_leads_bulk(
        self,
        campaign_id: str,
        leads: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Add multiple leads to a campaign in a single batch call.

        Args:
            campaign_id: Smartlead campaign ID.
            leads: List of lead dicts, each with at minimum an 'email' key.

        Returns:
            Bulk creation response.
        """
        logger.info(f"[Smartlead] Adding {len(leads)} leads to campaign {campaign_id}")
        path = f"/campaigns/{campaign_id}/leads/bulk"
        payload = {"leads": leads}
        result = await self._post(path, payload)
        logger.info(f"[Smartlead] Bulk add result: {result.get('added', len(leads))} added")
        return result

    async def get_lead(self, lead_id: str) -> Dict[str, Any]:
        """Get a lead by ID."""
        return await self._get(f"/leads/{lead_id}")

    async def update_lead(self, lead_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Update a lead record."""
        return await self._patch(f"/leads/{lead_id}", updates)

    async def delete_lead_from_campaign(self, campaign_id: str, lead_id: str) -> Dict[str, Any]:
        """Remove a lead from a specific campaign."""
        return await self._post(f"/campaigns/{campaign_id}/leads/{lead_id}/delete", {})

    async def update_lead_status(
        self,
        campaign_id: str,
        lead_id: str,
        status: str,
    ) -> Dict[str, Any]:
        """
        Update lead status in a campaign.

        Status values: active, paused, unsubscribed, bounced, completed
        """
        path = f"/campaigns/{campaign_id}/leads/{lead_id}/status"
        return await self._patch(path, {"status": status})

    async def mark_lead_unsubscribed(self, campaign_id: str, lead_id: str) -> Dict[str, Any]:
        """Mark a lead as unsubscribed (opt-out)."""
        return await self.update_lead_status(campaign_id, lead_id, "unsubscribed")

    # ----------------------------------------------------------
    # Sequence / Template Management
    # ----------------------------------------------------------

    async def update_sequence(
        self,
        campaign_id: str,
        sequences: List[Dict[str, str]],
    ) -> Dict[str, Any]:
        """
        Update email sequence templates for a campaign.

        Args:
            campaign_id: Smartlead campaign ID.
            sequences: List of dicts with keys:
                - subject: str
                - body: str
                - delay_days: int (days after previous touch)
                - id: str (optional, for updating existing)

        Returns:
            Updated sequence response.
        """
        logger.info(f"[Smartlead] Updating sequence for campaign {campaign_id} ({len(sequences)} touches)")
        path = f"/campaigns/{campaign_id}/sequences"
        payload = {"sequences": sequences}
        result = await self._patch(path, payload)
        logger.info(f"[Smartlead] Sequence updated for campaign {campaign_id}")
        return result

    async def get_sequence(self, campaign_id: str) -> List[Dict[str, Any]]:
        """Get current sequence for a campaign."""
        path = f"/campaigns/{campaign_id}/sequences"
        result = await self._get(path)
        return result if isinstance(result, list) else result.get("sequences", [])

    # ----------------------------------------------------------
    # Campaign Scheduling
    # ----------------------------------------------------------

    async def schedule_campaign(
        self,
        campaign_id: str,
        schedule_settings: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Schedule or reschedule a campaign.

        Args:
            campaign_id: Smartlead campaign ID.
            schedule_settings: Dict with keys like:
                - start_date: ISO date string
                - timezone: str (e.g. "America/New_York")
                - daily_limit: int
                - sending_window: {start, end}
        """
        path = f"/campaigns/{campaign_id}/schedule"
        return await self._patch(path, schedule_settings)

    async def pause_campaign(self, campaign_id: str) -> Dict[str, Any]:
        """Pause a running campaign."""
        return await self._patch(f"/campaigns/{campaign_id}/status", {"status": "paused"})

    async def resume_campaign(self, campaign_id: str) -> Dict[str, Any]:
        """Resume a paused campaign."""
        return await self._patch(f"/campaigns/{campaign_id}/status", {"status": "active"})

    async def stop_campaign(self, campaign_id: str) -> Dict[str, Any]:
        """Stop a campaign permanently."""
        return await self._patch(f"/campaigns/{campaign_id}/status", {"status": "stopped"})

    # ----------------------------------------------------------
    # Analytics
    # ----------------------------------------------------------

    async def get_campaign_stats(self, campaign_id: str) -> Dict[str, Any]:
        """
        Get campaign statistics.

        Returns dict with:
            - sent: total emails sent
            - delivered: successfully delivered
            - opened: unique opens
            - clicked: unique clicks
            - replied: replies received
            - bounced: bounces
            - unsubscribed: opt-outs
        """
        logger.info(f"[Smartlead] Fetching stats for campaign {campaign_id}")
        result = await self._get(f"/campaigns/{campaign_id}/statistics")
        logger.debug(f"[Smartlead] Stats: {result}")
        return result

    async def get_campaign_analytics(
        self,
        campaign_id: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get detailed campaign analytics with optional date range."""
        path = f"/campaigns/{campaign_id}/analytics"
        params = []
        if start_date:
            params.append(f"start_date={start_date}")
        if end_date:
            params.append(f"end_date={end_date}")
        if params:
            path = f"{path}?{'&'.join(params)}"
        return await self._get(path)

    async def get_lead_replies(self, campaign_id: str, lead_id: str) -> List[Dict[str, Any]]:
        """Get all replies for a specific lead in a campaign."""
        result = await self._get(f"/campaigns/{campaign_id}/leads/{lead_id}/replies")
        return result if isinstance(result, list) else result.get("replies", [])

    # ----------------------------------------------------------
    # Webhook Configuration
    # ----------------------------------------------------------

    async def get_webhooks(self) -> List[Dict[str, Any]]:
        """List configured webhooks."""
        result = await self._get("/webhooks")
        return result if isinstance(result, list) else result.get("webhooks", [])

    async def create_webhook(self, url: str, events: List[str]) -> Dict[str, Any]:
        """
        Create a new webhook subscription.

        Args:
            url: The webhook endpoint URL.
            events: List of event types to subscribe to.
                    e.g. ["lead_replied", "email_opened", "email_clicked",
                          "lead_unsubscribed", "email_bounced"]
        """
        logger.info(f"[Smartlead] Creating webhook for {url} (events: {events})")
        return await self._post("/webhooks", {"url": url, "events": events})

    async def delete_webhook(self, webhook_id: str) -> Dict[str, Any]:
        """Delete a webhook by ID."""
        return await self._post(f"/webhooks/{webhook_id}/delete", {})

    # ----------------------------------------------------------
    # Email Accounts
    # ----------------------------------------------------------

    async def list_email_accounts(self) -> List[Dict[str, Any]]:
        """List connected email accounts / sender identities."""
        result = await self._get("/email-accounts")
        return result if isinstance(result, list) else result.get("data", [])

    async def get_email_account(self, account_id: str) -> Dict[str, Any]:
        """Get a specific email account."""
        return await self._get(f"/email-accounts/{account_id}")

    # ----------------------------------------------------------
    # Lifecycle
    # ----------------------------------------------------------

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()


# ============================================================
# Singleton
# ============================================================

_smartlead_client: Optional[SmartleadClient] = None


def get_smartlead_client() -> SmartleadClient:
    global _smartlead_client
    if _smartlead_client is None:
        _smartlead_client = SmartleadClient()
    return _smartlead_client
