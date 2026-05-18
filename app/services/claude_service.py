"""
Luma DealFlow — Claude AI Service
Handles all Anthropic API interactions: classification, extraction,
scoring, decision-maker inference, outreach drafting.
"""

import asyncio
import json
import logging
from typing import Any, Dict, Optional, Type, TypeVar

from anthropic import AsyncAnthropic
from pydantic import BaseModel
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.models.schemas import (
    ClassificationResult,
    DecisionMakerResult,
    ExtractedFields,
    OutreachSequence,
    PLOSScoreResult,
    ReplyClassification,
)
from app.prompts import claude_prompts as prompts

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class ClaudeService:
    """Service for all Claude API interactions."""

    def __init__(self):
        self.settings = get_settings()
        self.client = AsyncAnthropic(api_key=self.settings.anthropic_api_key)

    @retry(
        retry=retry_if_exception_type((Exception,)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        reraise=True,
    )
    async def _call_claude(
        self,
        system_prompt: str,
        user_prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.1,
        max_tokens: int = 4000,
    ) -> str:
        """Execute a Claude API call with retry logic."""
        if not self.settings.is_claude_configured:
            logger.warning("Claude API key not configured — returning empty")
            return "{}"

        model = model or self.settings.anthropic_model_extractor
        try:
            response = await self.client.messages.create(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            content = response.content[0].text if response.content else "{}"
            logger.info(f"Claude call completed — model={model}, tokens={response.usage}")
            return content
        except Exception as e:
            logger.error(f"Claude API error: {e}")
            raise

    @staticmethod
    def _extract_json(text: str) -> str:
        """Extract JSON from Claude's response (handles markdown code blocks)."""
        text = text.strip()
        if text.startswith("```json"):
            text = text[7:]
        elif text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        return text.strip()

    @staticmethod
    def _safe_json_parse(text: str) -> Dict[str, Any]:
        """Safely parse JSON, return empty dict on failure."""
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            logger.error(f"Failed to parse JSON: {text[:200]}")
            return {}

    async def classify(self, source_channel: str, captured_timestamp: str, raw_text: str) -> ClassificationResult:
        """Classify incoming raw text into lead type."""
        user_prompt = prompts.classifier_user_prompt(source_channel, captured_timestamp, raw_text)
        raw_response = await self._call_claude(
            system_prompt=prompts.CLASSIFIER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            model=self.settings.anthropic_model_extractor,
            temperature=0.1,
        )
        parsed = self._safe_json_parse(self._extract_json(raw_response))
        return ClassificationResult(**parsed)

    async def extract(self, lead_type: str, source_channel: str, raw_text: str) -> ExtractedFields:
        """Extract structured fields from raw text."""
        user_prompt = prompts.extractor_user_prompt(lead_type, source_channel, raw_text)
        raw_response = await self._call_claude(
            system_prompt=prompts.EXTRACTOR_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            model=self.settings.anthropic_model_extractor,
            temperature=0.0,
        )
        parsed = self._safe_json_parse(self._extract_json(raw_response))
        return ExtractedFields(**parsed)

    async def infer_decision_makers(
        self, project_name: str, lead_type: str, team_json: str, enriched_contact_data_json: str = "{}"
    ) -> DecisionMakerResult:
        """Infer and rank decision makers for outreach."""
        user_prompt = prompts.decision_maker_user_prompt(project_name, lead_type, team_json, enriched_contact_data_json)
        raw_response = await self._call_claude(
            system_prompt=prompts.DECISION_MAKER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            model=self.settings.anthropic_model_extractor,
            temperature=0.2,
        )
        parsed = self._safe_json_parse(self._extract_json(raw_response))
        return DecisionMakerResult(**parsed)

    async def score_project(
        self, enriched_record: Dict, partner_mandates: Optional[Dict] = None, closed_lost_history: Optional[list] = None
    ) -> PLOSScoreResult:
        """Score a project lead with PLOS rubric."""
        record_json = json.dumps(enriched_record, default=str)
        mandates_json = json.dumps(partner_mandates or {}, default=str)
        history_json = json.dumps(closed_lost_history or [], default=str)
        user_prompt = prompts.scorer_project_user_prompt(record_json, mandates_json, history_json)
        raw_response = await self._call_claude(
            system_prompt=prompts.SCORER_PROJECT_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            model=self.settings.anthropic_model_scorer,
            temperature=0.2,
            max_tokens=4000,
        )
        parsed = self._safe_json_parse(self._extract_json(raw_response))
        return PLOSScoreResult(**parsed)

    async def score_counterparty(
        self, enriched_record: Dict, partner_mandates: Optional[Dict] = None, closed_lost_history: Optional[list] = None
    ) -> PLOSScoreResult:
        """Score a counterparty lead with PLOS rubric."""
        record_json = json.dumps(enriched_record, default=str)
        mandates_json = json.dumps(partner_mandates or {}, default=str)
        history_json = json.dumps(closed_lost_history or [], default=str)
        user_prompt = prompts.scorer_project_user_prompt(record_json, mandates_json, history_json)
        raw_response = await self._call_claude(
            system_prompt=prompts.SCORER_COUNTERPARTY_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            model=self.settings.anthropic_model_scorer,
            temperature=0.2,
            max_tokens=4000,
        )
        parsed = self._safe_json_parse(self._extract_json(raw_response))
        return PLOSScoreResult(**parsed)

    async def score_fund(
        self, enriched_record: Dict, partner_mandates: Optional[Dict] = None, closed_lost_history: Optional[list] = None
    ) -> PLOSScoreResult:
        """Score a fund lead with PLOS rubric."""
        record_json = json.dumps(enriched_record, default=str)
        mandates_json = json.dumps(partner_mandates or {}, default=str)
        history_json = json.dumps(closed_lost_history or [], default=str)
        user_prompt = prompts.scorer_fund_user_prompt(record_json, mandates_json, history_json)
        raw_response = await self._call_claude(
            system_prompt=prompts.SCORER_FUND_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            model=self.settings.anthropic_model_scorer,
            temperature=0.2,
            max_tokens=4000,
        )
        parsed = self._safe_json_parse(self._extract_json(raw_response))
        return PLOSScoreResult(**parsed)

    async def draft_outreach(
        self,
        lead_type: str,
        enriched_record: Dict,
        primary_dm: Optional[Dict] = None,
        pillar_hooks: str = "",
    ) -> OutreachSequence:
        """Draft 3-touch outreach sequence + Telegram opener."""
        record_json = json.dumps(enriched_record, default=str)
        dm_json = json.dumps(primary_dm or {}, default=str)
        user_prompt = prompts.outreach_drafter_user_prompt(lead_type, record_json, dm_json, pillar_hooks)
        raw_response = await self._call_claude(
            system_prompt=prompts.OUTREACH_DRAFTER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            model=self.settings.anthropic_model_drafter,
            temperature=0.6,
            max_tokens=4000,
        )
        parsed = self._safe_json_parse(self._extract_json(raw_response))
        return OutreachSequence(**parsed)

    async def classify_reply(self, reply_text: str, lead_email: str, campaign_context: str = "") -> ReplyClassification:
        """Classify reply sentiment from outreach responses."""
        user_prompt = prompts.reply_classifier_user_prompt(reply_text, lead_email, campaign_context)
        raw_response = await self._call_claude(
            system_prompt=prompts.REPLY_CLASSIFIER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            model=self.settings.anthropic_model_extractor,
            temperature=0.1,
        )
        parsed = self._safe_json_parse(self._extract_json(raw_response))
        return ReplyClassification(**parsed)

    async def enrich_with_timeout(self, func, *args, timeout: int = 30, **kwargs):
        """Run a Claude call with timeout."""
        try:
            return await asyncio.wait_for(func(*args, **kwargs), timeout=timeout)
        except asyncio.TimeoutError:
            logger.error(f"Claude call timed out after {timeout}s")
            raise


# Singleton
_claude_service: Optional[ClaudeService] = None


def get_claude_service() -> ClaudeService:
    global _claude_service
    if _claude_service is None:
        _claude_service = ClaudeService()
    return _claude_service
