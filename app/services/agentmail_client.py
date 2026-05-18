"""Luma DealFlow — AgentMail.to Integration
Email inbox API built for AI agents. Free tier: 3 inboxes, 3,000 emails/month.
Handles send, receive, threading, and webhook processing.
"""

from __future__ import annotations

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

# AgentMail API base URL
BASE_URL = "https://api.agentmail.to/v1"

# Webhook event types
WEBHOOK_EVENTS_RECEIVED = "email.received"
WEBHOOK_EVENTS_SENT = "email.sent"
WEBHOOK_EVENTS_THREAD_UPDATED = "thread.updated"
ALL_WEBHOOK_EVENTS = [
    WEBHOOK_EVENTS_RECEIVED,
    WEBHOOK_EVENTS_SENT,
    WEBHOOK_EVENTS_THREAD_UPDATED,
]


class AgentMailClient:
    """Async client for the AgentMail.to email API.

    Provides methods for inbox management, sending/receiving emails,
    thread operations, and webhook configuration.
    """

    def __init__(self, api_key: Optional[str] = None) -> None:
        settings = get_settings()
        self.api_key = api_key or getattr(settings, "agentmail_api_key", "")
        self.base_url = BASE_URL
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )

    @property
    def is_configured(self) -> bool:
        """Return True if the client has an API key configured."""
        return bool(self.api_key)

    # ------------------------------------------------------------------
    # Internal request helper
    # ------------------------------------------------------------------

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError,)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    async def _request(
        self,
        method: str,
        path: str,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Make an authenticated request to the AgentMail API.

        Automatically retries on HTTP errors with exponential backoff.

        Args:
            method: HTTP method (GET, POST, DELETE).
            path: API path (e.g. '/inboxes').
            **kwargs: Extra arguments passed to httpx.

        Returns:
            Parsed JSON response dict. Empty dict if not configured.

        Raises:
            httpx.HTTPStatusError: On 4xx/5xx after all retries.
            httpx.RequestError: On connection-level failures.
        """
        if not self.is_configured:
            logger.warning("AgentMail not configured — skipping %s %s", method, path)
            return {}

        try:
            response = await self._client.request(method, path, **kwargs)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:
            body_preview = exc.response.text[:500]
            logger.error(
                "AgentMail API error: %d — %s",
                exc.response.status_code,
                body_preview,
            )
            raise
        except httpx.RequestError as exc:
            logger.error("AgentMail request failed: %s", exc)
            raise

    # ------------------------------------------------------------------
    # Inbox management
    # ------------------------------------------------------------------

    async def create_inbox(
        self,
        username: str,
        display_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a new email inbox.

        Args:
            username: Local part of the email address.
            display_name: Optional display name for the inbox.

        Returns:
            Dict with at least 'inbox_id' and 'email_address'.
        """
        payload: Dict[str, Any] = {"username": username}
        if display_name:
            payload["displayName"] = display_name
        return await self._request("POST", "/inboxes", json=payload)

    async def list_inboxes(self) -> List[Dict[str, Any]]:
        """List all inboxes associated with the API key.

        Returns:
            List of inbox dicts.
        """
        result = await self._request("GET", "/inboxes")
        return result.get("inboxes", [])

    async def get_inbox(self, inbox_id: str) -> Dict[str, Any]:
        """Get details for a specific inbox.

        Args:
            inbox_id: The inbox identifier.

        Returns:
            Inbox detail dict.
        """
        return await self._request("GET", f"/inboxes/{inbox_id}")

    async def delete_inbox(self, inbox_id: str) -> Dict[str, Any]:
        """Delete an inbox permanently.

        Args:
            inbox_id: The inbox to delete.

        Returns:
            API response dict.
        """
        return await self._request("DELETE", f"/inboxes/{inbox_id}")

    # ------------------------------------------------------------------
    # Sending
    # ------------------------------------------------------------------

    async def send_email(
        self,
        inbox_id: str,
        to: str,
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
        cc: Optional[List[str]] = None,
        bcc: Optional[List[str]] = None,
        reply_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send an email from an inbox.

        Args:
            inbox_id: Sender inbox ID.
            to: Recipient email address.
            subject: Email subject line.
            body_text: Plain-text body.
            body_html: Optional HTML body.
            cc: Optional CC recipients.
            bcc: Optional BCC recipients.
            reply_to: Optional reply-to address.

        Returns:
            API response dict with sent message metadata.
        """
        payload: Dict[str, Any] = {
            "to": [to] if isinstance(to, str) else to,
            "subject": subject,
            "body": body_text,
        }
        if body_html:
            payload["htmlBody"] = body_html
        if cc:
            payload["cc"] = cc
        if bcc:
            payload["bcc"] = bcc
        if reply_to:
            payload["replyTo"] = reply_to

        return await self._request(
            "POST",
            f"/inboxes/{inbox_id}/send",
            json=payload,
        )

    async def send_bulk(
        self,
        inbox_id: str,
        recipients: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Send emails to multiple recipients sequentially.

        Args:
            inbox_id: Sender inbox ID.
            recipients: List of dicts with keys: to, subject, body_text,
                        and optionally body_html, cc, bcc, reply_to.

        Returns:
            List of API response dicts (one per recipient).
        """
        results: List[Dict[str, Any]] = []
        for rec in recipients:
            try:
                result = await self.send_email(
                    inbox_id=inbox_id,
                    to=rec["to"],
                    subject=rec["subject"],
                    body_text=rec["body_text"],
                    body_html=rec.get("body_html"),
                    cc=rec.get("cc"),
                    bcc=rec.get("bcc"),
                    reply_to=rec.get("reply_to"),
                )
                results.append(result)
            except Exception as exc:
                logger.error("Bulk send failed for %s: %s", rec.get("to"), exc)
                results.append({"error": str(exc), "to": rec.get("to")})
        return results

    # ------------------------------------------------------------------
    # Receiving / Threads
    # ------------------------------------------------------------------

    async def list_threads(
        self,
        inbox_id: str,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """List threads in an inbox.

        Args:
            inbox_id: Inbox to query.
            limit: Maximum number of threads to return.

        Returns:
            List of thread dicts.
        """
        result = await self._request(
            "GET",
            f"/inboxes/{inbox_id}/threads",
            params={"limit": limit},
        )
        return result.get("threads", [])

    async def get_thread(
        self,
        inbox_id: str,
        thread_id: str,
    ) -> Dict[str, Any]:
        """Get a thread with all its messages.

        Args:
            inbox_id: Inbox containing the thread.
            thread_id: Thread identifier.

        Returns:
            Thread dict with embedded messages.
        """
        return await self._request(
            "GET",
            f"/inboxes/{inbox_id}/threads/{thread_id}",
        )

    async def list_messages(
        self,
        inbox_id: str,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """List recent messages in an inbox.

        Args:
            inbox_id: Inbox to query.
            limit: Maximum number of messages to return.

        Returns:
            List of message dicts.
        """
        result = await self._request(
            "GET",
            f"/inboxes/{inbox_id}/messages",
            params={"limit": limit},
        )
        return result.get("messages", [])

    async def get_message(
        self,
        inbox_id: str,
        message_id: str,
    ) -> Dict[str, Any]:
        """Get a single message.

        Args:
            inbox_id: Inbox containing the message.
            message_id: Message identifier.

        Returns:
            Message dict.
        """
        return await self._request(
            "GET",
            f"/inboxes/{inbox_id}/messages/{message_id}",
        )

    # ------------------------------------------------------------------
    # Webhooks (inbound processing)
    # ------------------------------------------------------------------

    async def create_webhook(
        self,
        url: str,
        events: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Create a webhook for receiving email events.

        Args:
            url: Your endpoint URL to receive webhooks.
            events: List of event types to subscribe to.
                    Defaults to all email events.

        Returns:
            Webhook registration dict.
        """
        event_list = events or ALL_WEBHOOK_EVENTS
        return await self._request(
            "POST",
            "/webhooks",
            json={"url": url, "events": event_list},
        )

    async def list_webhooks(self) -> List[Dict[str, Any]]:
        """List all registered webhooks.

        Returns:
            List of webhook dicts.
        """
        result = await self._request("GET", "/webhooks")
        return result.get("webhooks", [])

    async def delete_webhook(self, webhook_id: str) -> Dict[str, Any]:
        """Delete a webhook by ID.

        Args:
            webhook_id: Webhook to delete.

        Returns:
            API response dict.
        """
        return await self._request("DELETE", f"/webhooks/{webhook_id}")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    async def get_replies_since(
        self,
        inbox_id: str,
        since_timestamp: str,
    ) -> List[Dict[str, Any]]:
        """Get all replies received since a given ISO timestamp.

        Args:
            inbox_id: Inbox to poll.
            since_timestamp: ISO 8601 timestamp string.

        Returns:
            List of inbound message dicts received since the timestamp.
        """
        messages = await self.list_messages(inbox_id, limit=100)
        return [
            m for m in messages if m.get("receivedAt", "") > since_timestamp
        ]

    async def get_reply_count_since(
        self,
        inbox_id: str,
        since_timestamp: str,
    ) -> int:
        """Count replies since a given timestamp.

        Args:
            inbox_id: Inbox to poll.
            since_timestamp: ISO 8601 timestamp string.

        Returns:
            Number of inbound replies.
        """
        replies = await self.get_replies_since(inbox_id, since_timestamp)
        return len(replies)

    async def poll_for_replies(
        self,
        inbox_id: str,
        since_timestamp: str,
        max_results: int = 100,
    ) -> List[Dict[str, Any]]:
        """Poll an inbox for new replies with pagination awareness.

        Args:
            inbox_id: Inbox to poll.
            since_timestamp: ISO 8601 timestamp string.
            max_results: Cap on total results to return.

        Returns:
            List of new inbound message dicts.
        """
        all_replies: List[Dict[str, Any]] = []
        page_size = 50
        offset = 0

        while len(all_replies) < max_results:
            result = await self._request(
                "GET",
                f"/inboxes/{inbox_id}/messages",
                params={"limit": page_size, "offset": offset},
            )
            messages = result.get("messages", [])
            if not messages:
                break

            new_replies = [
                m
                for m in messages
                if m.get("receivedAt", "") > since_timestamp
            ]
            all_replies.extend(new_replies[: max_results - len(all_replies)])

            # If oldest message in page is before since, we're done
            if messages[-1].get("receivedAt", "") <= since_timestamp:
                break

            offset += page_size

        return all_replies

    async def close(self) -> None:
        """Close the underlying HTTP client. Call on shutdown."""
        await self._client.aclose()

    async def __aenter__(self) -> "AgentMailClient":
        return self

    async def __aexit__(self, *exc_info: Any) -> None:
        await self.close()


# Singleton
_client: Optional[AgentMailClient] = None


def get_agentmail_client() -> AgentMailClient:
    """Get the singleton AgentMailClient instance.

    Returns:
        AgentMailClient singleton.
    """
    global _client  # noqa: PLW0603
    if _client is None:
        _client = AgentMailClient()
    return _client
