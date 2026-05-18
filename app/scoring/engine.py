"""
Luma DealFlow — PLOS Scoring Engine (Spec §11)

Applies hard exclusion rules FIRST, then routes by PLOS threshold:
  >=7  → principal
  4-7  → triage
  <4   → archive

Supports all 3 lead types (project, counterparty, fund) with distinct rubrics.
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.airtable_client import get_airtable_client
from app.core.config import get_settings
from app.core.formatting import format_usd
from app.models.schemas import (
    ExclusionReason,
    LeadType,
    Opportunity,
    OutreachSequence,
    PLOSScoreResult,
    ReplyClassification,
)
from app.services.claude_service import get_claude_service

logger = logging.getLogger(__name__)


# ============================================================
# Exclusion Rule Checkers (§11.1)
# ============================================================

EXCLUDED_JURISDICTIONS = {
    "north korea", "iran", "syria", "cuba", "crimea", "donetsk", "luhansk",
    "myanmar", "afghanistan", "belarus", "venezuela", "zimbabwe",
}

SANCTIONED_REGIONS = {
    "kp", "ir", "sy", "cu", "ua-43", "ua-14", "mm", "af", "by", "ve", "zw",
}


def _has_sanctioned_jurisdiction(enriched: Dict[str, Any]) -> bool:
    """Check if jurisdiction is in a sanctioned region."""
    jurisdiction = str(enriched.get("jurisdiction", "")).lower()
    region_code = str(enriched.get("region_code", "")).lower()
    return (
        any(j in jurisdiction for j in EXCLUDED_JURISDICTIONS)
        or region_code in SANCTIONED_REGIONS
    )


def _has_rug_history(enriched: Dict[str, Any]) -> bool:
    """Check for documented rug/exit scam in enrichment or tags."""
    tags = enriched.get("tags", [])
    if isinstance(tags, str):
        tags = [t.strip().lower() for t in tags.split(",")]
    tags_lower = [str(t).lower() for t in tags]
    return any(t in tags_lower for t in {"rug", "scam", "exit scam", "honeypot", "exploit"})


def _raise_below_threshold(lead_type: str, raise_size: Optional[int], settings) -> bool:
    """Check if raise size is below desk minimum for the lead type."""
    if raise_size is None:
        return True  # Unknown raise = fails threshold
    if lead_type == "project" and raise_size < settings.min_raise_size_primary:
        return True
    if lead_type == "counterparty" and raise_size < settings.min_raise_size_otc:
        return True
    if lead_type == "fund" and raise_size < settings.min_raise_size_lending:
        return True
    return False


def _no_pillar_fit(pillar_tags: List[str]) -> bool:
    """Check if there is absolutely no pillar fit."""
    return not pillar_tags or len(pillar_tags) == 0


def _pseudonymous_no_track_record(enriched: Dict[str, Any]) -> bool:
    """Check if founder is pseudonymous with no verifiable track record."""
    is_pseudonymous = enriched.get("is_pseudonymous", False)
    has_track_record = enriched.get("has_track_record", False)
    team_doxxed = enriched.get("team_doxxed", False)
    return is_pseudonymous and not has_track_record and not team_doxxed


def _recently_closed_lost(
    project_name: str,
    closed_lost_history: Optional[List[Dict]],
) -> bool:
    """Check if same project was closed-lost <90 days with no material change."""
    if not closed_lost_history:
        return False
    cutoff = datetime.utcnow() - timedelta(days=90)
    for record in closed_lost_history:
        closed_at = record.get("closed_at")
        if not closed_at:
            continue
        if isinstance(closed_at, str):
            try:
                closed_at = datetime.fromisoformat(closed_at.replace("Z", "+00:00"))
            except ValueError:
                continue
        if closed_at > cutoff and not record.get("material_change", False):
            return True
    return False


def _token_security_failed(enriched: Dict[str, Any]) -> bool:
    """Check if token contract failed security check."""
    security_status = str(enriched.get("token_security_status", "")).lower()
    return security_status in {"failed", "fail", "compromised", "vulnerable", "high risk"}


def _wallet_provenance_failed(enriched: Dict[str, Any]) -> bool:
    """Check if wallet provenance is unverifiable or sanctioned (counterparty only)."""
    wallet_status = str(enriched.get("wallet_provenance_status", "")).lower()
    return wallet_status in {"unverifiable", "sanctioned", "blocked", "failed"}


def _unverifiable_fund(enriched: Dict[str, Any]) -> bool:
    """Check if fund AUM is unverifiable with no track record (fund only)."""
    aum_verifiable = enriched.get("aum_verifiable", False)
    has_track_record = enriched.get("has_track_record", False)
    return not aum_verifiable and not has_track_record


def _bad_faith_behavior(enriched: Dict[str, Any]) -> bool:
    """Check for documented bad-faith behavior in CRM history (fund only)."""
    crm_tags = enriched.get("crm_tags", [])
    if isinstance(crm_tags, str):
        crm_tags = [t.strip().lower() for t in crm_tags.split(",")]
    crm_tags_lower = [str(t).lower() for t in crm_tags]
    return "bad_faith" in crm_tags_lower or "bad faith" in crm_tags_lower


# ============================================================
# Scoring Engine
# ============================================================

class ScoringEngine:
    """
    PLOS (Proprietary Lead Origination Score) scoring engine.

    Pipeline:
      1. Read opportunity from Airtable
      2. Build enriched_record from Airtable fields
      3. Apply hard exclusions BEFORE scoring
      4. Route to correct scorer based on lead_type
      5. Update Airtable with score, breakdown, exclusion flag
      6. Route based on score
      7. If not excluded: draft outreach
      8. Return result
    """

    def __init__(self):
        self.claude = get_claude_service()
        self.airtable = get_airtable_client()
        self.settings = get_settings()

    # ----------------------------------------------------------
    # Public API
    # ----------------------------------------------------------

    async def score_opportunity(self, opp_id: str) -> PLOSScoreResult:
        """
        Score a single opportunity end-to-end.

        Args:
            opp_id: Airtable record ID of the opportunity.

        Returns:
            PLOSScoreResult with score, breakdown, exclusion flag, and routing.
        """
        logger.info(f"[score_opportunity] Starting for opp_id={opp_id}")

        # 1. Read opportunity from Airtable
        raw_opp = self.airtable.get_opportunity(opp_id)
        if not raw_opp:
            logger.error(f"Opportunity {opp_id} not found in Airtable")
            return PLOSScoreResult(
                exclusion_flag=True,
                exclusion_reason=ExclusionReason.NO_PILLAR_FIT,
                plos_score=0.0,
                plos_rationale="Opportunity not found in Airtable — archival route.",
            )

        fields = raw_opp.get("fields", {})
        lead_type_str = fields.get("lead_type", "project")

        # 2. Build enriched_record JSON from Airtable fields
        enriched_record = self._build_enriched_record(fields)
        logger.debug(f"[score_opportunity] enriched_record keys={list(enriched_record.keys())}")

        # 3. Apply hard exclusions FIRST (before any scoring)
        exclusion = self._apply_hard_exclusions(lead_type_str, enriched_record, fields)
        if exclusion:
            logger.info(f"[score_opportunity] HARD EXCLUSION triggered: {exclusion.exclusion_reason}")
            await self._update_airtable_with_score(opp_id, exclusion, fields)
            route = self._route(exclusion.plos_score, True)
            await self._update_airtable_route(opp_id, route)
            return exclusion

        # 4. Route to correct scorer based on lead_type
        logger.info(f"[score_opportunity] No exclusion — routing to {lead_type_str} scorer")
        score_result = await self._route_to_scorer(lead_type_str, enriched_record)

        # 5. Update Airtable with score, breakdown, exclusion flag
        await self._update_airtable_with_score(opp_id, score_result, fields)

        # 6. Route based on score
        route = self._route(score_result.plos_score, score_result.exclusion_flag)
        await self._update_airtable_route(opp_id, route)
        logger.info(f"[score_opportunity] Routed to: {route} (PLOS={score_result.plos_score})")

        # 7. If not excluded and score >= triage threshold: draft outreach
        if not score_result.exclusion_flag and score_result.plos_score >= self.settings.plos_threshold_triage:
            try:
                outreach = await self.claude.draft_outreach(
                    lead_type=lead_type_str,
                    enriched_record=enriched_record,
                )
                await self._update_airtable_with_outreach(opp_id, outreach)

                # Notify principal if high score
                if route == "principal":
                    await self._notify_principal(fields, score_result, outreach)
            except Exception as e:
                logger.error(f"Outreach drafting failed for {opp_id}: {e}")
                # Don't fail the whole pipeline — score is still saved

        logger.info(f"[score_opportunity] Completed for opp_id={opp_id} — PLOS={score_result.plos_score}, route={route}")
        return score_result

    async def score_batch(self, opp_ids: List[str]) -> List[PLOSScoreResult]:
        """Score multiple opportunities concurrently."""
        import asyncio
        tasks = [self.score_opportunity(oid) for oid in opp_ids]
        return await asyncio.gather(*tasks, return_exceptions=True)

    # ----------------------------------------------------------
    # Routing
    # ----------------------------------------------------------

    def _route(self, plos_score: float, exclusion_flag: bool) -> str:
        """
        Route based on PLOS score and exclusion status.

        Returns:
            "principal" | "triage" | "archive"
        """
        if exclusion_flag or plos_score < self.settings.plos_threshold_triage:
            return "archive"
        elif plos_score >= self.settings.plos_threshold_principal:
            return "principal"
        else:
            return "triage"

    # ----------------------------------------------------------
    # Hard Exclusions (§11.1)
    # ----------------------------------------------------------

    def _apply_hard_exclusions(
        self,
        lead_type: str,
        enriched_record: Dict[str, Any],
        fields: Dict[str, Any],
    ) -> Optional[PLOSScoreResult]:
        """
        Apply all hard exclusion rules BEFORE scoring.
        Returns PLOSScoreResult with exclusion if triggered, None otherwise.
        """
        # Rule 1: Pseudonymous founder + no track record
        if _pseudonymous_no_track_record(enriched_record):
            return PLOSScoreResult(
                exclusion_flag=True,
                exclusion_reason=ExclusionReason.PSEUDONYMOUS_NO_TRACK_RECORD,
                plos_score=0.0,
                plos_rationale="Pseudonymous founder with no verifiable track record — excluded per §11.1.",
            )

        # Rule 2: Raise size below threshold
        raise_size = enriched_record.get("raise_size_usd")
        if _raise_below_threshold(lead_type, raise_size, self.settings):
            threshold = (
                self.settings.min_raise_size_otc if lead_type == "counterparty"
                else self.settings.min_raise_size_lending if lead_type == "fund"
                else self.settings.min_raise_size_primary
            )
            return PLOSScoreResult(
                exclusion_flag=True,
                exclusion_reason=ExclusionReason.RAISE_TOO_SMALL,
                plos_score=0.0,
                plos_rationale=f"Raise size ${raise_size or 'unknown'} below desk minimum ({format_usd(threshold)}) — excluded per §11.1.",
            )

        # Rule 3: No pillar fit at all
        pillar_tags = enriched_record.get("pillar_tags", [])
        if _no_pillar_fit(pillar_tags):
            return PLOSScoreResult(
                exclusion_flag=True,
                exclusion_reason=ExclusionReason.NO_PILLAR_FIT,
                plos_score=0.0,
                plos_rationale="No pillar fit identified — excluded per §11.1.",
            )

        # Rule 4: Region in sanctioned jurisdiction
        if _has_sanctioned_jurisdiction(enriched_record):
            return PLOSScoreResult(
                exclusion_flag=True,
                exclusion_reason=ExclusionReason.SANCTIONED_JURISDICTION,
                plos_score=0.0,
                plos_rationale="Sanctioned jurisdiction detected — excluded per §11.1.",
            )

        # Rule 5: Documented rug/exit scam history
        if _has_rug_history(enriched_record):
            return PLOSScoreResult(
                exclusion_flag=True,
                exclusion_reason=ExclusionReason.RUG_HISTORY,
                plos_score=0.0,
                plos_rationale="Documented rug/exit scam history — excluded per §11.1.",
            )

        # Rule 6: Same project closed-lost <90 days with no material change
        project_name = enriched_record.get("project_name", "")
        closed_lost_history = enriched_record.get("closed_lost_history", [])
        if _recently_closed_lost(project_name, closed_lost_history):
            return PLOSScoreResult(
                exclusion_flag=True,
                exclusion_reason=ExclusionReason.RECENTLY_CLOSED_LOST,
                plos_score=0.0,
                plos_rationale="Same project closed-lost <90 days with no material change — excluded per §11.1.",
            )

        # Rule 7: Token contract failed security check
        if _token_security_failed(enriched_record):
            return PLOSScoreResult(
                exclusion_flag=True,
                exclusion_reason=ExclusionReason.TOKEN_SECURITY_FAIL,
                plos_score=0.0,
                plos_rationale="Token contract failed security check — excluded per §11.1.",
            )

        # Counterparty-specific: Wallet provenance unverifiable or sanctioned
        if lead_type == "counterparty" and _wallet_provenance_failed(enriched_record):
            return PLOSScoreResult(
                exclusion_flag=True,
                exclusion_reason=ExclusionReason.WALLET_PROVENANCE_FAIL,
                plos_score=0.0,
                plos_rationale="Wallet provenance unverifiable or sanctioned — excluded per §11.1.",
            )

        # Fund-specific: Unverifiable AUM + no track record
        if lead_type == "fund" and _unverifiable_fund(enriched_record):
            return PLOSScoreResult(
                exclusion_flag=True,
                exclusion_reason=ExclusionReason.UNVERIFIABLE_FUND,
                plos_score=0.0,
                plos_rationale="Fund AUM unverifiable with no track record — excluded per §11.1.",
            )

        # Fund-specific: Documented bad-faith behavior
        if lead_type == "fund" and _bad_faith_behavior(enriched_record):
            return PLOSScoreResult(
                exclusion_flag=True,
                exclusion_reason=ExclusionReason.BAD_FAITH,
                plos_score=0.0,
                plos_rationale="Documented bad-faith behavior in CRM history — excluded per §11.1.",
            )

        return None

    # ----------------------------------------------------------
    # Scorer Routing
    # ----------------------------------------------------------

    async def _route_to_scorer(
        self,
        lead_type: str,
        enriched_record: Dict[str, Any],
    ) -> PLOSScoreResult:
        """Route to the appropriate Claude scorer based on lead type."""
        partner_mandates = self._load_partner_mandates()
        closed_lost_history = enriched_record.get("closed_lost_history", [])

        if lead_type == "counterparty":
            return await self.claude.score_counterparty(
                enriched_record,
                partner_mandates=partner_mandates,
                closed_lost_history=closed_lost_history,
            )
        elif lead_type == "fund":
            return await self.claude.score_fund(
                enriched_record,
                partner_mandates=partner_mandates,
                closed_lost_history=closed_lost_history,
            )
        else:
            # Default to project scorer
            return await self.claude.score_project(
                enriched_record,
                partner_mandates=partner_mandates,
                closed_lost_history=closed_lost_history,
            )

    # ----------------------------------------------------------
    # Enriched Record Builder
    # ----------------------------------------------------------

    def _build_enriched_record(self, fields: Dict[str, Any]) -> Dict[str, Any]:
        """
        Build the enriched_record dict from Airtable fields for the scorer.
        This flattens all available data into a single JSON-compatible dict.
        """
        record: Dict[str, Any] = {}

        # Core fields
        record["project_name"] = fields.get("project_name", "")
        record["ticker_symbol"] = fields.get("ticker_symbol", "")
        record["lead_type"] = fields.get("lead_type", "project")
        record["source_channel"] = fields.get("source_channel", "")
        record["raw_text"] = fields.get("raw_text", "")
        record["raw_summary"] = fields.get("raw_summary", "")

        # Financials
        record["raise_size_usd"] = fields.get("raise_size_usd")
        record["valuation_usd"] = fields.get("valuation_usd")
        record["position_size_usd"] = fields.get("position_size_usd")
        record["fund_aum_usd"] = fields.get("fund_aum_usd")
        record["round_stage"] = fields.get("round_stage", "")

        # Token
        record["token_to_move"] = fields.get("token_to_move", "")
        record["ticker_symbol"] = fields.get("ticker_symbol", "")

        # Pillar fit
        record["pillar_tags"] = fields.get("pillar_tags", [])
        record["mandate_summary"] = fields.get("mandate_summary", "")

        # Urgency
        record["urgency_signal"] = fields.get("urgency_signal", "")

        # Enrichment data
        record["market_cap_usd"] = fields.get("market_cap_usd")
        record["fdv_usd"] = fields.get("fdv_usd")
        record["tvl_usd"] = fields.get("tvl_usd")
        record["tvl_change_30d"] = fields.get("tvl_change_30d")
        record["raise_total_usd"] = fields.get("raise_total_usd")
        record["last_round_size_usd"] = fields.get("last_round_size_usd")
        record["last_round_date"] = fields.get("last_round_date")
        record["last_round_investor"] = fields.get("last_round_investor", "")
        record["unlock_next_date"] = fields.get("unlock_next_date")

        # Team / credibility
        record["team"] = fields.get("team", [])
        record["founders"] = fields.get("founders", [])
        record["is_pseudonymous"] = fields.get("is_pseudonymous", False)
        record["team_doxxed"] = fields.get("team_doxxed", False)
        record["has_track_record"] = fields.get("has_track_record", False)
        record["prior_exits"] = fields.get("prior_exits", [])

        # Traction signals
        record["twitter_followers"] = fields.get("twitter_followers")
        record["discord_members"] = fields.get("discord_members")
        record["onchain_users_30d"] = fields.get("onchain_users_30d")
        record["revenue_30d"] = fields.get("revenue_30d")

        # Token health
        record["token_security_status"] = fields.get("token_security_status", "")
        record["wallet_provenance_status"] = fields.get("wallet_provenance_status", "")
        record["vesting_status"] = fields.get("vesting_status", "")
        record["unlock_schedule"] = fields.get("unlock_schedule", [])

        # Jurisdiction
        record["jurisdiction"] = fields.get("jurisdiction", "")
        record["region_code"] = fields.get("region_code", "")

        # Fund-specific
        record["aum_verifiable"] = fields.get("aum_verifiable", False)
        record["crm_tags"] = fields.get("crm_tags", [])
        record["fund_type"] = fields.get("fund_type", "")
        record["investment_thesis"] = fields.get("investment_thesis", "")
        record["last_deal_date"] = fields.get("last_deal_date")

        # Tags / flags
        record["tags"] = fields.get("tags", [])

        # Closed-lost history (if pre-fetched)
        record["closed_lost_history"] = fields.get("closed_lost_history", [])

        # Decision makers
        record["decision_makers"] = fields.get("decision_makers", [])

        return record

    # ----------------------------------------------------------
    # Partner Mandates
    # ----------------------------------------------------------

    def _load_partner_mandates(self) -> Dict[str, Any]:
        """Load current partner mandates from config."""
        import json
        mandates: Dict[str, Any] = {}
        try:
            t1 = json.loads(self.settings.partners_t1)
            t2 = json.loads(self.settings.partners_t2)
            t3 = json.loads(self.settings.partners_t3)
            mandates["tier_1"] = t1 if isinstance(t1, list) else []
            mandates["tier_2"] = t2 if isinstance(t2, list) else []
            mandates["tier_3"] = t3 if isinstance(t3, list) else []
        except json.JSONDecodeError:
            logger.warning("Partner mandates JSON parse failed — using empty lists")
            mandates = {"tier_1": [], "tier_2": [], "tier_3": []}
        return mandates

    # ----------------------------------------------------------
    # Airtable Updates
    # ----------------------------------------------------------

    async def _update_airtable_with_score(
        self,
        opp_id: str,
        score: PLOSScoreResult,
        original_fields: Dict[str, Any],
    ) -> None:
        """Update Airtable record with PLOS score, breakdown, and exclusion info."""
        update_fields: Dict[str, Any] = {
            "plos_score": score.plos_score,
            "plos_rationale": score.plos_rationale or "",
            "exclusion_flag": score.exclusion_flag,
            "score_breakdown": score.score_breakdown if score.score_breakdown else {},
        }
        if score.exclusion_reason:
            update_fields["exclusion_reason"] = (
                score.exclusion_reason
                if isinstance(score.exclusion_reason, ExclusionReason)
                else str(score.exclusion_reason)
            )
        if score.partner_fit_list:
            update_fields["partner_fit"] = score.partner_fit_list

        try:
            self.airtable.update_opportunity(opp_id, update_fields)
            logger.debug(f"Updated Airtable score for {opp_id}: PLOS={score.plos_score}")
        except Exception as e:
            logger.error(f"Failed to update Airtable score for {opp_id}: {e}")

    async def _update_airtable_route(self, opp_id: str, route: str) -> None:
        """Update the routing field in Airtable."""
        try:
            self.airtable.update_opportunity(opp_id, {"route": route})
        except Exception as e:
            logger.error(f"Failed to update route for {opp_id}: {e}")

    async def _update_airtable_with_outreach(
        self,
        opp_id: str,
        outreach: OutreachSequence,
    ) -> None:
        """Update Airtable with drafted outreach sequence."""
        update_fields: Dict[str, Any] = {
            "outreach_status": "sequenced",
            "outreach_variant": outreach.variant.value if hasattr(outreach.variant, "value") else str(outreach.variant),
            "sequence_subject_1": outreach.subject_1,
            "sequence_body_1": outreach.body_1,
            "sequence_subject_2": outreach.subject_2,
            "sequence_body_2": outreach.body_2,
            "sequence_subject_3": outreach.subject_3,
            "sequence_body_3": outreach.body_3,
            "telegram_opener": outreach.telegram_opener,
        }
        try:
            self.airtable.update_opportunity(opp_id, update_fields)
            logger.info(f"Updated outreach draft for {opp_id}")
        except Exception as e:
            logger.error(f"Failed to update outreach for {opp_id}: {e}")

    # ----------------------------------------------------------
    # Telegram Notifications
    # ----------------------------------------------------------

    async def _notify_principal(
        self,
        opp: Dict[str, Any],
        score: PLOSScoreResult,
        outreach: Optional[OutreachSequence] = None,
    ) -> None:
        """
        Send Telegram notification to principal with deal details + draft opener.
        """
        try:
            import aiohttp
        except ImportError:
            logger.warning("aiohttp not available — skipping Telegram notification")
            return

        if not self.settings.telegram_bot_token or not self.settings.telegram_principal_chat_id:
            logger.debug("Telegram not configured — skipping principal notification")
            return

        project_name = opp.get("project_name", "Unknown")
        ticker = opp.get("ticker_symbol", "")
        lead_type = opp.get("lead_type", "project")
        raise_size = opp.get("raise_size_usd")
        raise_str = format_usd(raise_size) if raise_size else "unknown"

        # Build message
        lines = [
            f"🔔 <b>Principal Alert — PLOS {score.plos_score:.1f}</b>",
            "",
            f"<b>Project:</b> {project_name} {f'(${ticker})' if ticker else ''}",
            f"<b>Type:</b> {lead_type}",
            f"<b>Raise:</b> {raise_str}",
            f"<b>Route:</b> principal",
            "",
            f"<b>Score Breakdown:</b>",
        ]
        for dim, val in (score.score_breakdown or {}).items():
            lines.append(f"  • {dim}: {val}")
        if score.partner_fit_list:
            lines.append(f"\n<b>Partner Fit:</b> {', '.join(score.partner_fit_list)}")
        if score.plos_rationale:
            lines.append(f"\n<b>Rationale:</b> {score.plos_rationale[:200]}")
        if outreach and outreach.telegram_opener:
            lines.append(f"\n<b>Opener:</b> {outreach.telegram_opener}")

        message = "\n".join(lines)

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
                async with session.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status == 200:
                        logger.info(f"Principal notified for {project_name} (PLOS={score.plos_score})")
                    else:
                        body = await resp.text()
                        logger.error(f"Telegram notify failed: HTTP {resp.status} — {body[:200]}")
        except Exception as e:
            logger.error(f"Telegram notification error: {e}")

    async def notify_reply_to_principal(self, opp: Dict[str, Any], reply_classification: ReplyClassification) -> None:
        """Send Telegram notification when a positive reply is received."""
        try:
            import aiohttp
        except ImportError:
            logger.warning("aiohttp not available — skipping reply notification")
            return

        if not self.settings.telegram_bot_token or not self.settings.telegram_principal_chat_id:
            return

        project_name = opp.get("project_name", "Unknown")
        contact_email = opp.get("contact_email", "unknown")

        message = (
            f"💬 <b>Reply Received — {reply_classification.sentiment.upper()}</b>\n\n"
            f"<b>Project:</b> {project_name}\n"
            f"<b>From:</b> {contact_email}\n"
            f"<b>Sentiment:</b> {reply_classification.sentiment}\n"
            f"<b>Action:</b> {reply_classification.suggested_action}\n"
        )
        if reply_classification.reasoning:
            message += f"\n<b>Reasoning:</b> {reply_classification.reasoning}"

        try:
            url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"
            payload = {
                "chat_id": self.settings.telegram_principal_chat_id,
                "text": message,
                "parse_mode": "HTML",
            }
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status == 200:
                        logger.info(f"Reply notification sent for {project_name}")
                    else:
                        logger.error(f"Reply notification failed: HTTP {resp.status}")
        except Exception as e:
            logger.error(f"Reply notification error: {e}")


# ============================================================
# Singleton
# ============================================================

_scoring_engine: Optional[ScoringEngine] = None


def get_scoring_engine() -> ScoringEngine:
    global _scoring_engine
    if _scoring_engine is None:
        _scoring_engine = ScoringEngine()
    return _scoring_engine
