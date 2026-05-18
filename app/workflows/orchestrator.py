"""
Luma DealFlow — Workflow Orchestrator (Spec §10, §17)

Orchestrates all workflows:
  - Inbound:  capture → classify → extract → enrich → score → route → outreach draft
  - Outbound: weekly batch hunting
  - Recalibration: monthly performance report

Also manages scheduled jobs:
  - Weekly outbound batch (Sundays 09:00 UTC)
  - Monthly recalibration (1st of month 10:00 UTC)
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from app.core.airtable_client import get_airtable_client
from app.core.config import get_settings
from app.models.schemas import ClassificationResult, ExtractedFields, Opportunity, OutreachSequence
from app.scoring.engine import get_scoring_engine
from app.services.claude_service import get_claude_service

logger = logging.getLogger(__name__)


class WorkflowOrchestrator:
    """
    Central orchestrator for all Luma DealFlow workflows.

    Inbound Pipeline (§10):
      1. Capture raw text from source channel
      2. Classify lead type with Claude
      3. Extract structured fields with Claude
      4. Enrich via parallel external sources
      5. Score with PLOS rubric
      6. Route (principal / triage / archive)
      7. Draft outreach if qualified

    Outbound Pipeline (§16):
      - Run weekly outbound hunting batch

    Recalibration (§17):
      - Generate monthly performance report
    """

    def __init__(self):
        self.settings = get_settings()
        self.claude = get_claude_service()
        self.airtable = get_airtable_client()
        self.scoring = get_scoring_engine()
        self._scheduler_started = False
        self._scheduled_tasks: List[asyncio.Task] = []

    # ============================================================
    # INBOUND PIPELINE
    # ============================================================

    async def run_inbound_pipeline(
        self,
        raw_text: str,
        source: str,
        source_metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Run the full inbound pipeline end-to-end.

        Args:
            raw_text: The raw captured text.
            source: Source channel identifier (e.g., "telegram_group").
            source_metadata: Optional extra metadata (e.g., message_id, group_name).

        Returns:
            Dict with pipeline results including opportunity ID and routing.
        """
        logger.info(f"[Orchestrator] Inbound pipeline started — source={source}")
        pipeline_start = datetime.utcnow()

        result: Dict[str, Any] = {
            "status": "initiated",
            "source": source,
            "pipeline_steps": [],
            "errors": [],
        }

        try:
            # --------------------------------------------------
            # Step 1: Capture — store raw record in Airtable
            # --------------------------------------------------
            logger.info("[Orchestrator] Step 1: Capture")
            capture_ts = datetime.utcnow().isoformat()
            opp_record = self._create_raw_opportunity(raw_text, source, capture_ts, source_metadata)
            opp_id = opp_record.get("id", "")
            result["opportunity_id"] = opp_id
            result["pipeline_steps"].append({"step": "capture", "status": "ok", "opp_id": opp_id})
            logger.info(f"[Orchestrator] Created opportunity: {opp_id}")

            # --------------------------------------------------
            # Step 2: Classify lead type with Claude
            # --------------------------------------------------
            logger.info("[Orchestrator] Step 2: Classify")
            classification = await self.claude.classify(source, capture_ts, raw_text)
            lead_type = classification.lead_type.value if hasattr(classification.lead_type, "value") else str(classification.lead_type)

            self.airtable.update_opportunity(opp_id, {
                "lead_type": lead_type,
                "classification_confidence": classification.confidence,
            })
            result["classification"] = classification.model_dump()
            result["pipeline_steps"].append({
                "step": "classify",
                "status": "ok",
                "lead_type": lead_type,
                "confidence": classification.confidence,
            })
            logger.info(f"[Orchestrator] Classified as {lead_type} (conf={classification.confidence:.2f})")

            # --------------------------------------------------
            # Step 3: Extract structured fields with Claude
            # --------------------------------------------------
            logger.info("[Orchestrator] Step 3: Extract")
            extracted = await self.claude.extract(lead_type, source, raw_text)
            self._update_opportunity_with_extraction(opp_id, extracted)
            result["extraction"] = extracted.model_dump()
            result["pipeline_steps"].append({"step": "extract", "status": "ok"})
            logger.info(f"[Orchestrator] Extracted fields for {extracted.project_name or 'unknown'}")

            # --------------------------------------------------
            # Step 4: Enrich via parallel external sources
            # --------------------------------------------------
            logger.info("[Orchestrator] Step 4: Enrich")
            enrichment = await self._run_parallel_enrichment(opp_id, extracted)
            result["enrichment"] = enrichment
            result["pipeline_steps"].append({
                "step": "enrich",
                "status": enrichment.get("status", "unknown"),
                "sources": enrichment.get("sources_hit", []),
            })
            logger.info(f"[Orchestrator] Enrichment complete — sources={enrichment.get('sources_hit', [])}")

            # --------------------------------------------------
            # Step 5: Score with PLOS rubric
            # --------------------------------------------------
            logger.info("[Orchestrator] Step 5: Score")
            score_result = await self.scoring.score_opportunity(opp_id)
            result["score"] = score_result.model_dump()
            result["pipeline_steps"].append({
                "step": "score",
                "status": "ok",
                "plos_score": score_result.plos_score,
                "exclusion_flag": score_result.exclusion_flag,
            })
            logger.info(f"[Orchestrator] PLOS={score_result.plos_score:.1f}, excluded={score_result.exclusion_flag}")

            # --------------------------------------------------
            # Step 6: Route (already done by scoring engine)
            # --------------------------------------------------
            route = self.scoring._route(score_result.plos_score, score_result.exclusion_flag)
            result["route"] = route
            result["pipeline_steps"].append({"step": "route", "status": "ok", "route": route})
            logger.info(f"[Orchestrator] Route: {route}")

            # --------------------------------------------------
            # Step 7: Draft outreach if qualified
            # --------------------------------------------------
            if not score_result.exclusion_flag and score_result.plos_score >= self.settings.plos_threshold_triage:
                logger.info("[Orchestrator] Step 7: Draft outreach")
                try:
                    outreach = await self._draft_outreach(opp_id, lead_type)
                    result["outreach"] = outreach.model_dump() if outreach else None
                    result["pipeline_steps"].append({
                        "step": "outreach_draft",
                        "status": "ok" if outreach else "skipped",
                    })
                except Exception as e:
                    logger.error(f"Outreach drafting failed: {e}")
                    result["errors"].append(f"outreach_draft: {e}")
                    result["pipeline_steps"].append({"step": "outreach_draft", "status": "error", "error": str(e)})
            else:
                result["pipeline_steps"].append({"step": "outreach_draft", "status": "skipped", "reason": "excluded or below threshold"})

            result["status"] = "completed"

        except Exception as e:
            logger.exception(f"[Orchestrator] Inbound pipeline failed: {e}")
            result["status"] = "failed"
            result["errors"].append(str(e))
            result["pipeline_steps"].append({"step": "pipeline", "status": "error", "error": str(e)})

        duration = (datetime.utcnow() - pipeline_start).total_seconds()
        result["duration_seconds"] = duration
        logger.info(f"[Orchestrator] Inbound pipeline complete in {duration:.1f}s — status={result['status']}")
        return result

    # ============================================================
    # OUTBOUND PIPELINE
    # ============================================================

    async def run_outbound_pipeline(self) -> Dict[str, Any]:
        """
        Run the weekly outbound hunting batch.
        Delegates to OutboundHunter.
        """
        logger.info("[Orchestrator] Starting outbound pipeline")
        from app.outreach.outbound_hunter import get_outbound_hunter
        hunter = get_outbound_hunter()
        result = await hunter.run_weekly_batch()
        logger.info(f"[Orchestrator] Outbound pipeline complete: {result.get('qualified', 0)} qualified")
        return result

    # ============================================================
    # RECALIBRATION
    # ============================================================

    async def run_recalibration(self) -> Dict[str, Any]:
        """
        Generate monthly recalibration report (§17).

        Analyzes:
          - Pipeline volume (inbound vs outbound)
          - PLOS distribution
          - Conversion rates (score → meeting → close)
          - Reply rates by variant
          - Top performing sources

        Returns:
            Dict with recalibration report data.
        """
        logger.info("[Orchestrator] Starting monthly recalibration")
        start_time = datetime.utcnow()
        report: Dict[str, Any] = {"generated_at": start_time.isoformat(), "period": "monthly"}

        try:
            # Get date range (last 30 days)
            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=30)

            # Fetch all opportunities in date range
            # Using created_at filter via formula
            formula = f"IS_AFTER(CREATED_TIME(), '{start_date.strftime('%Y-%m-%d')}')"
            opportunities = self.airtable.list_opportunities(formula=formula, max_records=1000)

            report["total_opportunities"] = len(opportunities)

            # --- Pipeline Volume ---
            inbound = [o for o in opportunities if o.get("fields", {}).get("source_channel") != "outbound"]
            outbound = [o for o in opportunities if o.get("fields", {}).get("source_channel") == "outbound"]
            report["volume"] = {
                "inbound": len(inbound),
                "outbound": len(outbound),
                "total": len(opportunities),
            }

            # --- PLOS Distribution ---
            scored = [o for o in opportunities if o.get("fields", {}).get("plos_score") is not None]
            plos_scores = [o["fields"]["plos_score"] for o in scored]
            report["plos_distribution"] = {
                "count_scored": len(scored),
                "mean": sum(plos_scores) / len(plos_scores) if plos_scores else 0,
                "median": sorted(plos_scores)[len(plos_scores) // 2] if plos_scores else 0,
                "principal": len([s for s in plos_scores if s >= self.settings.plos_threshold_principal]),
                "triage": len([s for s in plos_scores if self.settings.plos_threshold_triage <= s < self.settings.plos_threshold_principal]),
                "archive": len([s for s in plos_scores if s < self.settings.plos_threshold_triage]),
            }

            # --- Exclusion Analysis ---
            excluded = [o for o in opportunities if o.get("fields", {}).get("exclusion_flag")]
            exclusion_reasons: Dict[str, int] = {}
            for o in excluded:
                reason = o.get("fields", {}).get("exclusion_reason", "unknown")
                exclusion_reasons[reason] = exclusion_reasons.get(reason, 0) + 1
            report["exclusions"] = {
                "count": len(excluded),
                "reasons": exclusion_reasons,
            }

            # --- Conversion Funnel ---
            # score → outreach_sent → replied → meeting → closed
            outreach_sent = [o for o in opportunities if o.get("fields", {}).get("outreach_status") == "sequenced"]
            replied = [o for o in opportunities if o.get("fields", {}).get("outreach_status") == "replied"]
            principal_routed = [o for o in opportunities if o.get("fields", {}).get("route") == "principal"]

            report["funnel"] = {
                "scored": len(scored),
                "principal_routed": len(principal_routed),
                "outreach_sent": len(outreach_sent),
                "replied": len(replied),
                "reply_rate": (len(replied) / len(outreach_sent) * 100) if outreach_sent else 0,
                "scored_to_principal_rate": (len(principal_routed) / len(scored) * 100) if scored else 0,
            }

            # --- Reply Sentiment Breakdown ---
            reply_sentiments: Dict[str, int] = {}
            for o in replied:
                sentiment = o.get("fields", {}).get("reply_sentiment", "unknown")
                reply_sentiments[sentiment] = reply_sentiments.get(sentiment, 0) + 1
            report["reply_sentiments"] = reply_sentiments

            # --- Top Sources ---
            source_counts: Dict[str, int] = {}
            for o in opportunities:
                src = o.get("fields", {}).get("source_channel", "unknown")
                source_counts[src] = source_counts.get(src, 0) + 1
            report["top_sources"] = dict(
                sorted(source_counts.items(), key=lambda x: x[1], reverse=True)[:10]
            )

            # --- Lead Type Distribution ---
            type_counts: Dict[str, int] = {}
            for o in opportunities:
                lt = o.get("fields", {}).get("lead_type", "unknown")
                type_counts[lt] = type_counts.get(lt, 0) + 1
            report["lead_type_distribution"] = type_counts

            # --- Avg PLOS by Source ---
            source_scores: Dict[str, List[float]] = {}
            for o in scored:
                src = o.get("fields", {}).get("source_channel", "unknown")
                score = o["fields"]["plos_score"]
                if src not in source_scores:
                    source_scores[src] = []
                source_scores[src].append(score)

            report["avg_plos_by_source"] = {
                src: round(sum(scores) / len(scores), 2)
                for src, scores in source_scores.items()
                if scores
            }

            report["status"] = "completed"

            # Notify principal with summary
            await self._send_recalibration_report(report)

        except Exception as e:
            logger.exception(f"[Orchestrator] Recalibration failed: {e}")
            report["status"] = "failed"
            report["errors"] = [str(e)]

        duration = (datetime.utcnow() - start_time).total_seconds()
        report["duration_seconds"] = duration
        logger.info(f"[Orchestrator] Recalibration complete in {duration:.1f}s")
        return report

    # ============================================================
    # SCHEDULING
    # ============================================================

    async def start_scheduler(self) -> None:
        """
        Start background scheduled tasks:
          - Weekly outbound batch (Sundays 09:00 UTC)
          - Monthly recalibration (1st of month 10:00 UTC)
        """
        if self._scheduler_started:
            logger.warning("Scheduler already started — skipping")
            return

        logger.info("[Orchestrator] Starting scheduler")
        self._scheduler_started = True

        # Try aiocron for cron-like scheduling
        try:
            from aiocron import crontab

            # Weekly outbound: Sundays at 09:00 UTC
            @crontab("0 9 * * 0", start=False)
            async def weekly_outbound():
                logger.info("[Scheduler] Triggering weekly outbound batch")
                try:
                    await self.run_outbound_pipeline()
                except Exception as e:
                    logger.exception(f"[Scheduler] Weekly outbound failed: {e}")

            # Monthly recalibration: 1st of month at 10:00 UTC
            @crontab("0 10 1 * *", start=False)
            async def monthly_recalibration():
                logger.info("[Scheduler] Triggering monthly recalibration")
                try:
                    await self.run_recalibration()
                except Exception as e:
                    logger.exception(f"[Scheduler] Monthly recalibration failed: {e}")

            weekly_outbound.start()
            monthly_recalibration.start()
            logger.info("[Orchestrator] aiocron scheduler started (weekly outbound + monthly recalibration)")

        except ImportError:
            logger.warning("aiocron not installed — falling back to asyncio.sleep scheduler")
            await self._start_fallback_scheduler()

    async def _start_fallback_scheduler(self) -> None:
        """Fallback scheduler using asyncio.sleep for environments without aiocron."""
        async def scheduler_loop():
            while True:
                now = datetime.utcnow()

                # Check if it's Sunday 09:00 UTC
                if now.weekday() == 6 and now.hour == 9 and now.minute < 5:
                    logger.info("[Fallback Scheduler] Triggering weekly outbound batch")
                    try:
                        await self.run_outbound_pipeline()
                    except Exception as e:
                        logger.exception(f"[Fallback Scheduler] Weekly outbound failed: {e}")

                # Check if it's 1st of month 10:00 UTC
                if now.day == 1 and now.hour == 10 and now.minute < 5:
                    logger.info("[Fallback Scheduler] Triggering monthly recalibration")
                    try:
                        await self.run_recalibration()
                    except Exception as e:
                        logger.exception(f"[Fallback Scheduler] Monthly recalibration failed: {e}")

                # Sleep for 4 minutes to avoid tight loop
                await asyncio.sleep(240)

        task = asyncio.create_task(scheduler_loop())
        self._scheduled_tasks.append(task)
        logger.info("[Orchestrator] Fallback scheduler started")

    async def stop_scheduler(self) -> None:
        """Stop all scheduled tasks."""
        logger.info("[Orchestrator] Stopping scheduler")
        for task in self._scheduled_tasks:
            task.cancel()
        self._scheduled_tasks = []
        self._scheduler_started = False

    # ============================================================
    # PIPELINE HELPERS
    # ============================================================

    def _create_raw_opportunity(
        self,
        raw_text: str,
        source: str,
        capture_ts: str,
        source_metadata: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Create a raw opportunity record in Airtable."""
        fields = {
            "raw_text": raw_text,
            "source_channel": source,
            "captured_at": capture_ts,
            "enrichment_status": "pending",
            "outreach_status": "not_sent",
            "exclusion_flag": False,
        }
        if source_metadata:
            # Store metadata in a structured way
            for key, value in source_metadata.items():
                if isinstance(value, (str, int, float, bool)):
                    fields[f"meta_{key}"] = value

        record = self.airtable.create_opportunity(fields)
        return record or {"id": f"rec_fallback_{datetime.utcnow().timestamp()}", "fields": fields}

    def _update_opportunity_with_extraction(
        self,
        opp_id: str,
        extracted: ExtractedFields,
    ) -> None:
        """Update Airtable with extracted fields."""
        update_fields: Dict[str, Any] = {}

        if extracted.project_name:
            update_fields["project_name"] = extracted.project_name
        if extracted.ticker_symbol:
            update_fields["ticker_symbol"] = extracted.ticker_symbol
        if extracted.website_url:
            update_fields["website_url"] = extracted.website_url
        if extracted.twitter_handle:
            update_fields["twitter_handle"] = extracted.twitter_handle
        if extracted.telegram_handle:
            update_fields["telegram_handle"] = extracted.telegram_handle
        if extracted.raise_size_usd is not None:
            update_fields["raise_size_usd"] = extracted.raise_size_usd
        if extracted.valuation_usd is not None:
            update_fields["valuation_usd"] = extracted.valuation_usd
        if extracted.round_stage:
            update_fields["round_stage"] = extracted.round_stage.value if hasattr(extracted.round_stage, "value") else str(extracted.round_stage)
        if extracted.contact_name:
            update_fields["contact_name"] = extracted.contact_name
        if extracted.contact_role:
            update_fields["contact_role"] = extracted.contact_role
        if extracted.contact_email:
            update_fields["contact_email"] = extracted.contact_email
        if extracted.contact_telegram:
            update_fields["contact_telegram"] = extracted.contact_telegram
        if extracted.urgency_signal:
            update_fields["urgency_signal"] = extracted.urgency_signal.value if hasattr(extracted.urgency_signal, "value") else str(extracted.urgency_signal)
        if extracted.pillar_tags:
            update_fields["pillar_tags"] = [
                t.value if hasattr(t, "value") else str(t)
                for t in extracted.pillar_tags
            ]
        if extracted.position_size_usd is not None:
            update_fields["position_size_usd"] = extracted.position_size_usd
        if extracted.token_to_move:
            update_fields["token_to_move"] = extracted.token_to_move
        if extracted.fund_aum_usd is not None:
            update_fields["fund_aum_usd"] = extracted.fund_aum_usd
        if extracted.mandate_summary:
            update_fields["mandate_summary"] = extracted.mandate_summary
        if extracted.raw_summary:
            update_fields["raw_summary"] = extracted.raw_summary

        if update_fields:
            self.airtable.update_opportunity(opp_id, update_fields)

    async def _run_parallel_enrichment(
        self,
        opp_id: str,
        extracted: ExtractedFields,
    ) -> Dict[str, Any]:
        """
        Run enrichment from multiple sources in parallel.
        Returns enrichment results summary.
        """
        sources_hit: List[str] = []
        enrichment_data: Dict[str, Any] = {}
        errors: List[str] = []

        # Build list of enrichment tasks
        tasks = []
        task_names = []

        if self.settings.rootdata_api_key and extracted.project_name:
            tasks.append(self._enrich_rootdata(extracted.project_name, extracted.ticker_symbol))
            task_names.append("rootdata")

        if self.settings.coingecko_api_key and extracted.ticker_symbol:
            tasks.append(self._enrich_coingecko(extracted.ticker_symbol))
            task_names.append("coingecko")

        if extracted.project_name:
            tasks.append(self._enrich_defillama(extracted.project_name))
            task_names.append("defillama")

        if self.settings.twitter_api_key and extracted.twitter_handle:
            tasks.append(self._enrich_twitter(extracted.twitter_handle))
            task_names.append("twitter")

        if self.settings.apollo_api_key and extracted.project_name:
            tasks.append(self._enrich_apollo(extracted.project_name))
            task_names.append("apollo")

        if not tasks:
            return {
                "status": "skipped",
                "sources_hit": [],
                "reason": "no enrichment sources configured",
            }

        # Run all enrichment tasks in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)

        update_fields: Dict[str, Any] = {}

        for i, (name, result) in enumerate(zip(task_names, results)):
            if isinstance(result, Exception):
                errors.append(f"{name}: {result}")
                continue

            if result:
                sources_hit.append(name)
                enrichment_data[name] = result

                # Map enrichment data to Airtable fields
                if name == "rootdata":
                    if result.get("total_raised_usd"):
                        update_fields["raise_total_usd"] = result["total_raised_usd"]
                    if result.get("team"):
                        update_fields["team"] = result["team"]

                elif name == "coingecko":
                    if result.get("market_cap_usd"):
                        update_fields["market_cap_usd"] = result["market_cap_usd"]
                    if result.get("fdv_usd"):
                        update_fields["fdv_usd"] = result["fdv_usd"]

                elif name == "defillama":
                    if result.get("tvl_usd"):
                        update_fields["tvl_usd"] = result["tvl_usd"]
                    if result.get("treasury_usd"):
                        update_fields["treasury_usd"] = result["treasury_usd"]
                    if result.get("next_unlock_date"):
                        update_fields["unlock_next_date"] = result["next_unlock_date"]

        # Update enrichment status
        if sources_hit:
            update_fields["enrichment_status"] = "complete" if len(sources_hit) >= 3 else "partial"
        else:
            update_fields["enrichment_status"] = "failed"

        update_fields["enrichment_sources"] = sources_hit

        # Update Airtable
        try:
            self.airtable.update_opportunity(opp_id, update_fields)
        except Exception as e:
            errors.append(f"airtable_update: {e}")

        return {
            "status": update_fields["enrichment_status"],
            "sources_hit": sources_hit,
            "data": enrichment_data,
            "errors": errors,
        }

    async def _enrich_rootdata(self, project_name: str, ticker: Optional[str]) -> Optional[Dict[str, Any]]:
        """Enrich from RootData API."""
        if not self.settings.rootdata_api_key:
            return None
        try:
            import httpx
            async with httpx.AsyncClient(timeout=self.settings.enrichment_timeout_seconds) as client:
                resp = await client.get(
                    "https://api.rootdata.com/open/search_name",
                    headers={"Apikey": self.settings.rootdata_api_key},
                    params={"query": project_name or ticker or ""},
                    timeout=self.settings.enrichment_timeout_seconds,
                )
                if resp.status_code != 200:
                    return None
                data = resp.json()
                if not data.get("result"):
                    return None
                project = data["result"][0]
                return {
                    "project_id": project.get("id"),
                    "description": project.get("description"),
                    "category": project.get("tag"),
                    "team": project.get("team", []),
                    "investors": [i.get("name", "") for i in project.get("investors", [])],
                    "fundraising_rounds": project.get("fundraisingRounds", []),
                    "total_raised_usd": project.get("totalRaised"),
                }
        except Exception as e:
            logger.debug(f"RootData enrichment error: {e}")
            return None

    async def _enrich_coingecko(self, ticker: str) -> Optional[Dict[str, Any]]:
        """Enrich from CoinGecko API."""
        if not ticker:
            return None
        try:
            import httpx
            async with httpx.AsyncClient(timeout=self.settings.enrichment_timeout_seconds) as client:
                resp = await client.get(
                    "https://api.coingecko.com/api/v3/search",
                    params={"query": ticker},
                    timeout=self.settings.enrichment_timeout_seconds,
                )
                if resp.status_code != 200:
                    return None
                search_data = resp.json()
                coins = search_data.get("coins", [])
                if not coins:
                    return None
                coin_id = coins[0]["id"]
                detail_resp = await client.get(
                    f"https://api.coingecko.com/api/v3/coins/{coin_id}",
                    params={"localization": "false", "tickers": "false", "market_data": "true"},
                    timeout=self.settings.enrichment_timeout_seconds,
                )
                if detail_resp.status_code != 200:
                    return None
                detail = detail_resp.json()
                market_data = detail.get("market_data", {})
                return {
                    "coin_id": coin_id,
                    "market_cap_usd": market_data.get("market_cap", {}).get("usd"),
                    "fdv_usd": market_data.get("fully_diluted_valuation", {}).get("usd"),
                    "current_price": market_data.get("current_price", {}).get("usd"),
                    "volume_24h": market_data.get("total_volume", {}).get("usd"),
                    "circulating_supply": market_data.get("circulating_supply"),
                    "total_supply": market_data.get("total_supply"),
                }
        except Exception as e:
            logger.debug(f"CoinGecko enrichment error: {e}")
            return None

    async def _enrich_defillama(self, project_name: str) -> Optional[Dict[str, Any]]:
        """Enrich from DefiLlama API."""
        if not project_name:
            return None
        try:
            import httpx
            slug = project_name.lower().replace(" ", "-").replace("_", "-")
            async with httpx.AsyncClient(timeout=self.settings.enrichment_timeout_seconds) as client:
                resp = await client.get(
                    f"https://api.llama.fi/protocol/{slug}",
                    timeout=self.settings.enrichment_timeout_seconds,
                )
                if resp.status_code != 200:
                    return None
                data = resp.json()
                return {
                    "tvl_usd": data.get("tvl"),
                    "treasury_usd": data.get("treasury"),
                    "unlock_schedule": data.get("unlocks", []),
                    "next_unlock_date": data.get("nextUnlockDate"),
                }
        except Exception as e:
            logger.debug(f"DefiLlama enrichment error: {e}")
            return None

    async def _enrich_twitter(self, handle: str) -> Optional[Dict[str, Any]]:
        """Enrich from Twitter API."""
        return None  # Placeholder

    async def _enrich_apollo(self, project_name: str) -> Optional[Dict[str, Any]]:
        """Enrich from Apollo.io."""
        return None  # Placeholder

    async def _draft_outreach(
        self,
        opp_id: str,
        lead_type: str,
    ) -> Optional[OutreachSequence]:
        """Draft outreach sequence for an opportunity."""
        opp = self.airtable.get_opportunity(opp_id)
        if not opp:
            return None

        fields = opp.get("fields", {})
        enriched_record = self.scoring._build_enriched_record(fields)

        # Infer decision makers
        team = fields.get("team", [])
        team_json = json.dumps(team, default=str) if team else "[]"

        dm_result = await self.claude.infer_decision_makers(
            project_name=fields.get("project_name", "Unknown"),
            lead_type=lead_type,
            team_json=team_json,
        )

        primary_dm = dm_result.decision_makers[0] if dm_result.decision_makers else None

        # Build pillar hooks
        pillar_tags = fields.get("pillar_tags", [])
        pillar_hooks = ", ".join(str(t) for t in pillar_tags) if pillar_tags else "capital solutions"

        # Draft outreach
        outreach = await self.claude.draft_outreach(
            lead_type=lead_type,
            enriched_record=enriched_record,
            primary_dm=primary_dm.model_dump() if primary_dm else None,
            pillar_hooks=pillar_hooks,
        )

        # Update Airtable
        self.airtable.update_opportunity(opp_id, {
            "outreach_status": "sequenced",
            "outreach_variant": lead_type,
            "sequence_subject_1": outreach.subject_1,
            "sequence_body_1": outreach.body_1,
            "sequence_subject_2": outreach.subject_2,
            "sequence_body_2": outreach.body_2,
            "sequence_subject_3": outreach.subject_3,
            "sequence_body_3": outreach.body_3,
            "telegram_opener": outreach.telegram_opener,
        })

        return outreach

    # ============================================================
    # NOTIFICATIONS
    # ============================================================

    async def _send_recalibration_report(self, report: Dict[str, Any]) -> None:
        """Send the monthly recalibration report to the principal via Telegram."""
        try:
            import aiohttp
        except ImportError:
            logger.warning("aiohttp not available — skipping recalibration report")
            return

        if not self.settings.telegram_bot_token or not self.settings.telegram_principal_chat_id:
            logger.debug("Telegram not configured — skipping recalibration report")
            return

        lines = [
            "📊 <b>Monthly Recalibration Report</b>",
            f"<b>Period:</b> Last 30 days",
            f"<b>Generated:</b> {report.get('generated_at', '')[:10]}",
            "",
            "<b>Pipeline Volume</b>",
            f"  Total: {report.get('volume', {}).get('total', 0)}",
            f"  Inbound: {report.get('volume', {}).get('inbound', 0)}",
            f"  Outbound: {report.get('volume', {}).get('outbound', 0)}",
            "",
            "<b>PLOS Distribution</b>",
            f"  Scored: {report.get('plos_distribution', {}).get('count_scored', 0)}",
            f"  Mean: {report.get('plos_distribution', {}).get('mean', 0):.2f}",
            f"  Principal: {report.get('plos_distribution', {}).get('principal', 0)}",
            f"  Triage: {report.get('plos_distribution', {}).get('triage', 0)}",
            f"  Archive: {report.get('plos_distribution', {}).get('archive', 0)}",
            "",
            "<b>Conversion Funnel</b>",
            f"  Scored → Principal: {report.get('funnel', {}).get('scored_to_principal_rate', 0):.1f}%",
            f"  Outreach → Reply: {report.get('funnel', {}).get('reply_rate', 0):.1f}%",
            "",
            "<b>Top Sources</b>",
        ]
        for source, count in list(report.get("top_sources", {}).items())[:5]:
            lines.append(f"  {source}: {count}")

        message = "\n".join(lines)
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
                        logger.info("Recalibration report sent to principal")
                    else:
                        logger.error(f"Recalibration report failed: HTTP {resp.status}")
        except Exception as e:
            logger.error(f"Recalibration report error: {e}")


# ============================================================
# Singleton
# ============================================================

_orchestrator: Optional[WorkflowOrchestrator] = None


def get_orchestrator() -> WorkflowOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = WorkflowOrchestrator()
    return _orchestrator
