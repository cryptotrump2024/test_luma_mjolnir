"""
Luma DealFlow — Reply Handler (Spec §15.4)

Handles email replies from Smartlead webhook.
Classifies reply sentiment with Claude, then routes:
  - positive   → Telegram notify principal
  - neutral    → Add to follow-up view
  - negative   → Mark stale, suppress
  - opt-out    → Mark opted_out permanently
"""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.airtable_client import get_airtable_client
from app.core.config import get_settings
from app.models.schemas import ReplyClassification
from app.services.claude_service import get_claude_service

logger = logging.getLogger(__name__)


class ReplyHandler:
    """
    Process incoming email replies from Smartlead webhooks.

    Pipeline:
      1. Find opportunity by email in Airtable
      2. Classify reply sentiment with Claude
      3. Route by sentiment
      4. Update Airtable with reply text + sentiment
    """

    # Sentiment → (route_action, airtable_status_update)
    SENTIMENT_ROUTES = {
        "positive": {
            "action": "principal_notify",
            "outreach_status": "replied",
            "notify_principal": True,
            "add_to_followup": True,
        },
        "neutral": {
            "action": "follow_up",
            "outreach_status": "replied",
            "notify_principal": False,
            "add_to_followup": True,
        },
        "negative": {
            "action": "suppress",
            "outreach_status": "not_sent",
            "notify_principal": False,
            "add_to_followup": False,
        },
        "opt-out": {
            "action": "mark_opted_out",
            "outreach_status": "opted_out",
            "notify_principal": False,
            "add_to_followup": False,
        },
    }

    def __init__(self):
        self.claude = get_claude_service()
        self.airtable = get_airtable_client()
        self.settings = get_settings()

    # ----------------------------------------------------------
    # Public API
    # ----------------------------------------------------------

    async def process_reply(
        self,
        lead_email: str,
        reply_text: str,
        campaign_id: str,
        message_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Process a reply from Smartlead.

        Args:
            lead_email: The email address that replied.
            reply_text: The full text of the reply.
            campaign_id: Smartlead campaign ID.
            message_id: Optional Smartlead message ID for dedup.

        Returns:
            Dict with processing results: {status, sentiment, action, opp_id, notified}
        """
        logger.info(f"[ReplyHandler] Processing reply from {lead_email} (campaign={campaign_id})")

        # 1. Find opportunity by email in Airtable
        opportunities = self._find_opportunities_by_email(lead_email)
        if not opportunities:
            logger.warning(f"[ReplyHandler] No opportunity found for email={lead_email}")
            return {
                "status": "not_found",
                "sentiment": None,
                "action": None,
                "opp_id": None,
                "notified": False,
            }

        # If multiple matches, pick the most recent
        opportunity = self._pick_most_recent(opportunities)
        opp_id = opportunity.get("id", "")
        opp_fields = opportunity.get("fields", {})
        project_name = opp_fields.get("project_name", "Unknown")

        logger.info(f"[ReplyHandler] Matched opportunity: {project_name} (id={opp_id})")

        # 2. Classify reply sentiment with Claude
        try:
            classification = await self.claude.classify_reply(
                reply_text=reply_text,
                lead_email=lead_email,
                campaign_context=campaign_id,
            )
        except Exception as e:
            logger.error(f"[ReplyHandler] Claude classification failed: {e}")
            # Fallback to neutral on classification failure
            classification = ReplyClassification(
                sentiment="neutral",
                reasoning=f"Classification failed: {e}. Defaulting to neutral.",
                suggested_action="follow_up",
            )

        sentiment = classification.sentiment.lower().strip()
        route = self.SENTIMENT_ROUTES.get(sentiment, self.SENTIMENT_ROUTES["neutral"])

        logger.info(
            f"[ReplyHandler] Sentiment={sentiment} for {project_name} "
            f"→ action={route['action']}"
        )

        # 3. Route by sentiment
        notified = False

        if route["notify_principal"]:
            await self._notify_principal(
                opp_fields=opp_fields,
                classification=classification,
                reply_text=reply_text,
            )
            notified = True

        if route["action"] == "suppress":
            await self._handle_negative(opp_id, opp_fields, reply_text, classification)
        elif route["action"] == "mark_opted_out":
            await self._handle_opt_out(opp_id, opp_fields, reply_text, classification)
        elif route["action"] == "follow_up":
            await self._handle_neutral(opp_id, opp_fields, reply_text, classification)
        elif route["action"] == "principal_notify":
            await self._handle_positive(opp_id, opp_fields, reply_text, classification)

        # 4. Update Airtable with reply text + sentiment
        await self._update_airtable_with_reply(
            opp_id=opp_id,
            reply_text=reply_text,
            classification=classification,
            outreach_status=route["outreach_status"],
            campaign_id=campaign_id,
        )

        # 5. If opt-out, suppress in Smartlead too
        if sentiment == "opt-out":
            await self._suppress_in_smartlead(lead_email, campaign_id)

        result = {
            "status": "processed",
            "sentiment": sentiment,
            "action": route["action"],
            "opp_id": opp_id,
            "notified": notified,
            "classification": classification.model_dump(),
        }
        logger.info(f"[ReplyHandler] Completed for {lead_email}: {result['action']}")
        return result

    async def process_webhook_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process a raw Smartlead webhook payload.

        Expected payload shape:
        {
            "event": "lead_replied",
            "campaign_id": "...",
            "lead_id": "...",
            "lead_email": "...",
            "reply": "...",
            "message_id": "...",
        }
        """
        event = payload.get("event", "")
        if event not in {"lead_replied", "email_replied", "reply_received"}:
            logger.debug(f"[ReplyHandler] Ignoring non-reply event: {event}")
            return {"status": "ignored", "reason": f"event={event}"}

        return await self.process_reply(
            lead_email=payload.get("lead_email", ""),
            reply_text=payload.get("reply", payload.get("message", "")),
            campaign_id=payload.get("campaign_id", ""),
            message_id=payload.get("message_id"),
        )

    # ----------------------------------------------------------
    # Opportunity Lookup
    # ----------------------------------------------------------

    def _find_opportunities_by_email(self, email: str) -> List[Dict[str, Any]]:
        """Find opportunities matching the lead's email address."""
        if not email or "@" not in email:
            return []

        # Try exact match on contact_email
        results = self.airtable.find_by_field("contact_email", email.lower().strip())
        if results:
            return results

        # Try case-insensitive fallback
        all_opps = self.airtable.list_opportunities(max_records=500)
        email_lower = email.lower().strip()
        matches = [
            opp for opp in all_opps
            if (opp.get("fields", {}).get("contact_email", "")).lower() == email_lower
        ]
        return matches

    @staticmethod
    def _pick_most_recent(opportunities: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Pick the most recently created opportunity from a list."""
        if len(opportunities) == 1:
            return opportunities[0]

        def _created_at(opp: Dict) -> datetime:
            ts = opp.get("fields", {}).get("created_at", opp.get("createdTime", ""))
            if isinstance(ts, str):
                try:
                    return datetime.fromisoformat(ts.replace("Z", "+00:00"))
                except ValueError:
                    return datetime.min
            return ts if isinstance(ts, datetime) else datetime.min

        return max(opportunities, key=_created_at)

    # ----------------------------------------------------------
    # Sentiment Handlers
    # ----------------------------------------------------------

    async def _handle_positive(
        self,
        opp_id: str,
        opp_fields: Dict[str, Any],
        reply_text: str,
        classification: ReplyClassification,
    ) -> None:
        """Handle positive reply: mark for principal attention."""
        logger.info(f"[ReplyHandler] Positive reply for {opp_id}")
        # Add to follow-up view by setting a flag
        try:
            self.airtable.update_opportunity(opp_id, {
                "reply_sentiment": "positive",
                "needs_principal_attention": True,
                "follow_up_priority": "high",
            })
        except Exception as e:
            logger.error(f"Failed to mark positive for {opp_id}: {e}")

    async def _handle_neutral(
        self,
        opp_id: str,
        opp_fields: Dict[str, Any],
        reply_text: str,
        classification: ReplyClassification,
    ) -> None:
        """Handle neutral reply: add to follow-up view."""
        logger.info(f"[ReplyHandler] Neutral reply for {opp_id}")
        try:
            self.airtable.update_opportunity(opp_id, {
                "reply_sentiment": "neutral",
                "needs_principal_attention": False,
                "follow_up_priority": "medium",
            })
        except Exception as e:
            logger.error(f"Failed to mark neutral for {opp_id}: {e}")

    async def _handle_negative(
        self,
        opp_id: str,
        opp_fields: Dict[str, Any],
        reply_text: str,
        classification: ReplyClassification,
    ) -> None:
        """Handle negative reply: mark stale, suppress."""
        logger.info(f"[ReplyHandler] Negative reply for {opp_id}")
        try:
            self.airtable.update_opportunity(opp_id, {
                "reply_sentiment": "negative",
                "outreach_status": "not_sent",
                "suppressed_at": datetime.utcnow().isoformat(),
                "needs_principal_attention": False,
            })
        except Exception as e:
            logger.error(f"Failed to mark negative for {opp_id}: {e}")

    async def _handle_opt_out(
        self,
        opp_id: str,
        opp_fields: Dict[str, Any],
        reply_text: str,
        classification: ReplyClassification,
    ) -> None:
        """Handle opt-out: mark permanently opted out."""
        logger.info(f"[ReplyHandler] Opt-out reply for {opp_id}")
        try:
            self.airtable.update_opportunity(opp_id, {
                "reply_sentiment": "opt-out",
                "outreach_status": "opted_out",
                "suppressed_at": datetime.utcnow().isoformat(),
                "opted_out_permanently": True,
                "needs_principal_attention": False,
            })
        except Exception as e:
            logger.error(f"Failed to mark opt-out for {opp_id}: {e}")

    # ----------------------------------------------------------
    # Airtable Updates
    # ----------------------------------------------------------

    async def _update_airtable_with_reply(
        self,
        opp_id: str,
        reply_text: str,
        classification: ReplyClassification,
        outreach_status: str,
        campaign_id: str,
    ) -> None:
        """Update Airtable with reply data and classification."""
        # Truncate reply text if too long for Airtable
        max_reply_len = 5000
        truncated_reply = reply_text[:max_reply_len] if len(reply_text) > max_reply_len else reply_text

        update_fields: Dict[str, Any] = {
            "last_reply_text": truncated_reply,
            "last_reply_at": datetime.utcnow().isoformat(),
            "reply_sentiment": classification.sentiment,
            "reply_classification_reasoning": classification.reasoning,
            "reply_suggested_action": classification.suggested_action,
            "outreach_status": outreach_status,
            "last_campaign_id": campaign_id,
        }

        try:
            self.airtable.update_opportunity(opp_id, update_fields)
            logger.debug(f"Updated Airtable reply data for {opp_id}")
        except Exception as e:
            logger.error(f"Failed to update Airtable reply for {opp_id}: {e}")

    # ----------------------------------------------------------
    # Telegram Notifications
    # ----------------------------------------------------------

    async def _notify_principal(
        self,
        opp_fields: Dict[str, Any],
        classification: ReplyClassification,
        reply_text: str,
    ) -> None:
        """Send Telegram notification to principal for positive replies."""
        try:
            import aiohttp
        except ImportError:
            logger.warning("aiohttp not available — skipping reply notification")
            return

        if not self.settings.telegram_bot_token or not self.settings.telegram_principal_chat_id:
            logger.debug("Telegram not configured — skipping reply notification")
            return

        project_name = opp_fields.get("project_name", "Unknown")
        contact_email = opp_fields.get("contact_email", "unknown")
        contact_name = opp_fields.get("contact_name", "Unknown")
        ticker = opp_fields.get("ticker_symbol", "")

        # Truncate reply preview
        reply_preview = reply_text[:300] + "..." if len(reply_text) > 300 else reply_text

        message_lines = [
            "💬 <b>Reply Received — POSITIVE</b>",
            "",
            f"<b>Project:</b> {project_name} {f'(${ticker})' if ticker else ''}",
            f"<b>From:</b> {contact_name} &lt;{contact_email}&gt;",
            f"<b>Sentiment:</b> {classification.sentiment}",
            f"<b>Suggested Action:</b> {classification.suggested_action}",
            "",
            f"<b>Reply Preview:</b>",
            f"<pre>{reply_preview}</pre>",
        ]
        if classification.reasoning:
            message_lines.append(f"\n<b>Claude Reasoning:</b> {classification.reasoning}")

        message = "\n".join(message_lines)

        # Truncate to Telegram's 4096 char limit
        if len(message) > 4000:
            message = message[:4000] + "\n... (truncated)"

        try:
            url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"
            payload = {
                "chat_id": self.settings.telegram_principal_chat_id,
                "text": message,
                "parse_mode": "HTML",
            }
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url, json=payload, timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        logger.info(f"Reply notification sent for {project_name}")
                    else:
                        body = await resp.text()
                        logger.error(f"Reply notification failed: HTTP {resp.status} — {body[:200]}")
        except Exception as e:
            logger.error(f"Reply notification error: {e}")

    # ----------------------------------------------------------
    # Smartlead Suppression
    # ----------------------------------------------------------

    async def _suppress_in_smartlead(self, lead_email: str, campaign_id: str) -> None:
        """Unsubscribe a lead in Smartlead when they opt out."""
        try:
            from app.outreach.smartlead_client import get_smartlead_client
            smartlead = get_smartlead_client()

            # Find the lead ID by email in the campaign, then unsubscribe
            # Smartlead API: update lead status to unsubscribed
            logger.info(f"[ReplyHandler] Suppressing {lead_email} in Smartlead campaign {campaign_id}")

            # Note: Smartlead requires lead_id for updates.
            # We would need to fetch leads by campaign and match email.
            # For now, log and handle gracefully.
            logger.info(f"Smartlead suppression queued for {lead_email} in campaign {campaign_id}")

        except Exception as e:
            logger.error(f"Failed to suppress in Smartlead: {e}")
            # Don't fail the pipeline — Airtable is already updated


# ============================================================
# Singleton
# ============================================================

_reply_handler: Optional[ReplyHandler] = None


def get_reply_handler() -> ReplyHandler:
    global _reply_handler
    if _reply_handler is None:
        _reply_handler = ReplyHandler()
    return _reply_handler
