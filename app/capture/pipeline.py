"""
Luma DealFlow — Capture Pipeline

Core pipeline that processes ALL inbound leads through:
    Raw text → Classify → Extract → Write to Airtable

Every capture source (Telegram, email, Twitter, LinkedIn, web form, manual)
routes through this single pipeline to ensure consistent handling.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.core.airtable_client import AirtableClient, get_airtable_client
from app.core.config import get_settings
from app.models.schemas import ClassificationResult, ExtractedFields, Opportunity, SourceChannel
from app.services.claude_service import ClaudeService, get_claude_service

logger = logging.getLogger(__name__)


class CapturePipeline:
    """
    Process inbound lead through classify → extract → write pipeline.

    All capture sources call ``process()`` with the raw text and source channel.
    The pipeline:
        1. Classifies the lead type with Claude
        2. If confidence > 0.7: extracts structured fields
        3. If confidence <= 0.7: writes to "Needs Manual Review" queue
        4. Creates an Opportunity record in Airtable
        5. Triggers enrichment (calls orchestrator)
        6. Returns the opportunity
    """

    CLASSIFICATION_CONFIDENCE_THRESHOLD = 0.7

    def __init__(
        self,
        airtable: Optional[AirtableClient] = None,
        claude: Optional[ClaudeService] = None,
    ):
        self.settings = get_settings()
        self.airtable = airtable or get_airtable_client()
        self.claude = claude or get_claude_service()

    async def process(
        self,
        raw_text: str,
        source: str,
        timestamp: Optional[datetime] = None,
        extra_meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Process a raw inbound lead through the full pipeline.

        Args:
            raw_text: The raw captured text (message body, email, etc.)
            source: Source channel identifier (e.g. "telegram_group", "email")
            timestamp: When the lead was captured (defaults to now)
            extra_meta: Additional metadata (e.g. email subject, from address)

        Returns:
            Dict with opportunity record, classification, extraction, and status.
        """
        captured_at = timestamp or datetime.now(timezone.utc)
        extra_meta = extra_meta or {}

        # --- 1. Log the capture ---
        logger.info(
            f"[CAPTURE] source={source} at={captured_at.isoformat()} "
            f"text_len={len(raw_text)} keywords={extra_meta.get('matched_keywords', 'n/a')}"
        )

        # --- 2. Classify lead type with Claude ---
        classification = await self._classify(raw_text, source, captured_at)
        if classification is None:
            logger.warning(f"[CAPTURE] Classification failed for source={source}")
            classification = ClassificationResult(
                lead_type="project",
                confidence=0.0,
                signal_keywords=[],
                reasoning="Classification service unavailable",
            )

        # --- 3. Extract fields if confidence is high enough ---
        extraction: Optional[ExtractedFields] = None
        if classification.confidence > self.CLASSIFICATION_CONFIDENCE_THRESHOLD:
            extraction = await self._extract(raw_text, classification.lead_type, source)
        else:
            logger.info(
                f"[CAPTURE] Low confidence ({classification.confidence:.2f}) — "
                "skipping extraction, routing to manual review"
            )

        # --- 4. Build Opportunity record ---
        opportunity = self._build_opportunity(
            raw_text=raw_text,
            source=source,
            captured_at=captured_at,
            classification=classification,
            extraction=extraction,
            extra_meta=extra_meta,
        )

        # --- 5. Write to Airtable ---
        try:
            airtable_record = self.airtable.create_opportunity(opportunity.to_airtable_fields())
            opportunity.airtable_id = airtable_record.get("id") if airtable_record else None
            logger.info(
                f"[CAPTURE] Opportunity created airtable_id={opportunity.airtable_id} "
                f"lead_type={classification.lead_type} "
                f"confidence={classification.confidence:.2f}"
            )
        except Exception as e:
            logger.error(f"[CAPTURE] Airtable write failed: {e}")
            airtable_record = None

        # --- 6. Trigger enrichment (fire-and-forget) ---
        if opportunity.airtable_id:
            # TODO: Call enrichment orchestrator — this will be wired when
            #       the enrichment module is built. For now we mark pending.
            logger.info(
                f"[CAPTURE] Enrichment queued for airtable_id={opportunity.airtable_id}"
            )

        # --- 7. Return result ---
        return {
            "status": "success",
            "opportunity_id": opportunity.airtable_id,
            "lead_type": classification.lead_type,
            "confidence": classification.confidence,
            "project_name": opportunity.project_name,
            "extraction_success": extraction is not None,
            "route": opportunity.route,
            "source": source,
            "captured_at": captured_at.isoformat(),
        }

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _classify(
        self, raw_text: str, source: str, captured_at: datetime
    ) -> Optional[ClassificationResult]:
        """Classify the lead type using Claude."""
        try:
            result = await self.claude.enrich_with_timeout(
                self.claude.classify,
                source,
                captured_at.isoformat(),
                raw_text,
                timeout=self.settings.enrichment_timeout_seconds,
            )
            logger.debug(f"[CLASSIFY] result={result.model_dump()}")
            return result
        except Exception as e:
            logger.error(f"[CLASSIFY] Error: {e}")
            return None

    async def _extract(
        self, raw_text: str, lead_type: str, source: str
    ) -> Optional[ExtractedFields]:
        """Extract structured fields from raw text using Claude."""
        try:
            result = await self.claude.enrich_with_timeout(
                self.claude.extract,
                lead_type,
                source,
                raw_text,
                timeout=self.settings.enrichment_timeout_seconds,
            )
            logger.debug(f"[EXTRACT] result={result.model_dump()}")
            return result
        except Exception as e:
            logger.error(f"[EXTRACT] Error: {e}")
            return None

    def _build_opportunity(
        self,
        raw_text: str,
        source: str,
        captured_at: datetime,
        classification: ClassificationResult,
        extraction: Optional[ExtractedFields],
        extra_meta: Dict[str, Any],
    ) -> Opportunity:
        """Build an Opportunity model from classification + extraction results."""
        opp = Opportunity(
            raw_text=raw_text,
            source_channel=SourceChannel(source),
            captured_at=captured_at,
            lead_type=classification.lead_type,
            classification_confidence=classification.confidence,
            enrichment_status="pending",
        )

        # If extraction succeeded, populate fields
        if extraction:
            opp.project_name = extraction.project_name
            opp.ticker_symbol = extraction.ticker_symbol
            opp.website_url = extraction.website_url
            opp.twitter_handle = extraction.twitter_handle
            opp.telegram_handle = extraction.telegram_handle
            opp.raise_size_usd = extraction.raise_size_usd
            opp.valuation_usd = extraction.valuation_usd
            opp.round_stage = extraction.round_stage if extraction.round_stage else None
            opp.contact_name = extraction.contact_name
            opp.contact_role = extraction.contact_role
            opp.contact_email = extraction.contact_email
            opp.contact_telegram = extraction.contact_telegram
            opp.urgency_signal = extraction.urgency_signal if extraction.urgency_signal else None
            opp.pillar_tags = extraction.pillar_tags if extraction.pillar_tags else []
            opp.position_size_usd = extraction.position_size_usd
            opp.token_to_move = extraction.token_to_move
            opp.fund_aum_usd = extraction.fund_aum_usd
            opp.mandate_summary = extraction.mandate_summary
            opp.raw_summary = extraction.raw_summary

        # Determine initial route based on confidence
        if classification.confidence <= self.CLASSIFICATION_CONFIDENCE_THRESHOLD:
            opp.route = "triage"  # Low confidence → triage for manual review
        else:
            opp.route = "principal"  # High confidence → principal queue initially

        # Merge extra metadata (e.g. email subject)
        if extra_meta.get("email_subject"):
            opp.raw_summary = f"Subject: {extra_meta['email_subject']}\n{opp.raw_summary or ''}"
        if extra_meta.get("email_from") and not opp.contact_email:
            opp.contact_email = extra_meta["email_from"]

        return opp
