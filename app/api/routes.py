"""
Luma DealFlow — API Routes

Main FastAPI routes for the entire application:
    - Generic capture endpoint (used by all sources)
    - Opportunity CRUD and queue management
    - Enrichment / scoring / routing triggers
    - Health check and dashboard stats
"""

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request, Depends

from app.capture.pipeline import CapturePipeline
from app.capture.telegram_bot import get_telegram_bot
from app.core.airtable_client import get_airtable_client
from app.core.auth import require_auth, require_admin, require_editor_or_admin, get_current_user
from app.core.config import get_settings

logger = logging.getLogger(__name__)

router = APIRouter()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_pipeline() -> CapturePipeline:
    """Lazy-initialize the capture pipeline."""
    return CapturePipeline()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _extract_bad_field(error_str: str, attempt_fields: Dict[str, Any]) -> Optional[str]:
    """Try to identify an unknown Airtable field name from an error message."""
    # Primary pattern: "Unknown field name: 'field_name'"
    match = re.search(r"Unknown field name[:\s]+['\"](\w+)['\"]", error_str, re.IGNORECASE)
    if match:
        return match.group(1)
    # Fallback: look for any quoted word that is present in our fields
    words = re.findall(r"['\"](\w+)['\"]", error_str)
    for word in words:
        if word in attempt_fields:
            return word
    return None


def _safe_airtable_update(airtable, record_id: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Update an Airtable record, automatically stripping unknown fields on retry.
    Airtable returns 422 when a field doesn't exist in the base.
    We ONLY retry on UNKNOWN_FIELD_NAME — never on type mismatch or other 4xx errors.
    """
    max_retries = 5
    attempt_fields = dict(fields)
    for attempt in range(max_retries):
        try:
            return airtable.update_opportunity(record_id, attempt_fields)
        except Exception as exc:
            error_str = str(exc)
            # ONLY catch Airtable unknown field errors — "invalid" is too broad
            # and would accidentally strip valid fields from type-mismatch errors.
            if "UNKNOWN_FIELD_NAME" in error_str or "Unknown field name" in error_str:
                bad_field = _extract_bad_field(error_str, attempt_fields)
                if bad_field:
                    logger.warning(
                        "[API] Airtable missing field '%s' (attempt %d), retrying without it",
                        bad_field, attempt + 1
                    )
                    attempt_fields.pop(bad_field)
                    continue
            # If we can't identify the bad field, or it's a different error, re-raise
            raise
    # Should never reach here, but just in case
    return None


def _safe_airtable_create(airtable, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Create an Airtable record, automatically stripping unknown fields on retry.
    """
    max_retries = 5
    attempt_fields = dict(fields)
    for attempt in range(max_retries):
        try:
            return airtable.create_opportunity(attempt_fields)
        except Exception as exc:
            error_str = str(exc)
            if "UNKNOWN_FIELD_NAME" in error_str or "Unknown field name" in error_str:
                bad_field = _extract_bad_field(error_str, attempt_fields)
                if bad_field:
                    logger.warning(
                        "[API] Airtable missing field '%s' on create (attempt %d), retrying without it",
                        bad_field, attempt + 1
                    )
                    attempt_fields.pop(bad_field)
                    continue
            raise
    return None


# ---------------------------------------------------------------------------
# Generic capture (used by all sources)
# ---------------------------------------------------------------------------


@router.post("/capture", summary="Capture a lead from any source")
async def capture_lead(request: Request, _=Depends(require_editor_or_admin)):
    """
    Generic capture endpoint used by all inbound sources.

    Request body:
        {
            "raw_text": "We're raising a $5M seed round...",
            "source": "telegram_group" | "email" | "twitter" | "linkedin" | "web_form" | "manual",
            "metadata": { ... }
        }

    The source field must be one of the recognized SourceChannel values.
    """
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON object body")

    raw_text = body.get("raw_text", "")
    source = body.get("source", "")
    metadata = body.get("metadata") or {}

    if not raw_text or not str(raw_text).strip():
        raise HTTPException(status_code=400, detail="Field 'raw_text' is required")

    if not source:
        raise HTTPException(status_code=400, detail="Field 'source' is required")

    logger.info(f"[API:/capture] source={source} len={len(raw_text)}")

    try:
        pipeline = _get_pipeline()
        result = await pipeline.process(
            raw_text=raw_text,
            source=source,
            timestamp=_utcnow(),
            extra_meta=metadata,
        )
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[API:/capture] Pipeline error: {e}")
        raise HTTPException(status_code=500, detail=f"Pipeline processing failed: {str(e)}")


# ---------------------------------------------------------------------------
# Opportunity listing and retrieval
# ---------------------------------------------------------------------------


@router.get("/opportunities", summary="List opportunities")
async def list_opportunities(
    queue: str = "all",
    limit: int = 50,
    status: Optional[str] = None,
    lead_type: Optional[str] = None,
    _=Depends(require_auth),
):
    """
    List opportunities from Airtable.

    Query params:
        - queue: "all" | "principal" | "triage" | "archive"
        - limit: max records (default 50, max 200)
        - status: filter by enrichment status
        - lead_type: filter by lead type (project | counterparty | fund)
    """
    if limit < 1:
        limit = 1
    if limit > 200:
        limit = 200

    airtable = get_airtable_client()

    try:
        # Build Airtable formula filters
        filters: List[str] = []

        if queue == "principal":
            filters.append(f"{{plos_score}} >= {get_settings().plos_threshold_principal}")
            filters.append("{exclusion_flag} = FALSE")
        elif queue == "triage":
            low = get_settings().plos_threshold_triage
            high = get_settings().plos_threshold_principal
            filters.append(f"AND({{plos_score}} >= {low}, {{plos_score}} < {high})")
            filters.append("{exclusion_flag} = FALSE")
        elif queue == "archive":
            low = get_settings().plos_threshold_triage
            filters.append(f"OR({{plos_score}} < {low}, {{exclusion_flag}} = TRUE)")

        if status:
            filters.append(f"{{enrichment_status}} = '{status}'")

        if lead_type:
            filters.append(f"{{lead_type}} = '{lead_type}'")

        formula = ""
        if len(filters) == 1:
            formula = filters[0]
        elif len(filters) > 1:
            formula = "AND(" + ", ".join(filters) + ")"

        records = airtable.list_opportunities(
            formula=formula if formula else None,
            max_records=limit,
        )

        return {
            "queue": queue,
            "count": len(records),
            "limit": limit,
            "records": [
                {
                    "id": r.get("id"),
                    "fields": r.get("fields", {}),
                    "created_time": r.get("createdTime"),
                }
                for r in records
            ],
        }

    except Exception as e:
        logger.error(f"[API:/opportunities] List error: {e}")
        raise HTTPException(status_code=500, detail="Failed to list opportunities")


@router.get("/opportunities/{record_id}", summary="Get a single opportunity")
async def get_opportunity(record_id: str, _=Depends(require_auth)):
    """Get a single opportunity by Airtable record ID."""
    if not record_id or not record_id.startswith("rec"):
        raise HTTPException(status_code=400, detail="Invalid record ID")

    airtable = get_airtable_client()

    try:
        record = airtable.get_opportunity(record_id)
        if not record:
            raise HTTPException(status_code=404, detail=f"Opportunity {record_id} not found")

        return {
            "id": record.get("id"),
            "fields": record.get("fields", {}),
            "created_time": record.get("createdTime"),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[API:/opportunities/{record_id}] Get error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get opportunity")


# ---------------------------------------------------------------------------
# Enrichment
# ---------------------------------------------------------------------------


@router.post("/opportunities/{record_id}/enrich", summary="Trigger manual enrichment")
async def enrich_opportunity(record_id: str, _=Depends(require_editor_or_admin)):
    """
    Trigger manual enrichment for an opportunity.

    Updates the enrichment_status to "pending" and runs enrichment
    across all configured data sources.
    """
    if not record_id or not record_id.startswith("rec"):
        raise HTTPException(status_code=400, detail="Invalid record ID")

    airtable = get_airtable_client()

    try:
        # Verify the record exists
        record = airtable.get_opportunity(record_id)
        if not record:
            raise HTTPException(status_code=404, detail=f"Opportunity {record_id} not found")

        # Mark as pending enrichment
        airtable.update_opportunity(record_id, {
            "enrichment_status": "pending",
        })

        logger.info(f"[API] Enrichment triggered for {record_id}")

        # TODO: Call enrichment orchestrator when built
        return {
            "status": "enrichment_triggered",
            "record_id": record_id,
            "timestamp": _utcnow().isoformat(),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[API:/enrich/{record_id}] Error: {e}")
        raise HTTPException(status_code=500, detail="Enrichment trigger failed")


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------


@router.post("/opportunities/{record_id}/score", summary="Trigger manual scoring")
async def score_opportunity(record_id: str, _=Depends(require_editor_or_admin)):
    """
    Trigger manual PLOS scoring for an opportunity.

    Runs the Claude scoring model against the enriched record and
    updates the PLOS score + route.
    """
    if not record_id or not record_id.startswith("rec"):
        raise HTTPException(status_code=400, detail="Invalid record ID")

    airtable = get_airtable_client()
    claude = get_claude_service()

    try:
        record = airtable.get_opportunity(record_id)
        if not record:
            raise HTTPException(status_code=404, detail=f"Opportunity {record_id} not found")

        fields = record.get("fields", {})
        lead_type = fields.get("lead_type", "project")

        # Build enriched record dict for scoring
        enriched_record = {
            "project_name": fields.get("project_name", ""),
            "ticker_symbol": fields.get("ticker_symbol", ""),
            "raise_size_usd": fields.get("raise_size_usd"),
            "valuation_usd": fields.get("valuation_usd"),
            "round_stage": fields.get("round_stage", ""),
            "pillar_tags": fields.get("pillar_tags", []),
            "market_cap_usd": fields.get("market_cap_usd"),
            "fdv_usd": fields.get("fdv_usd"),
            "tvl_usd": fields.get("tvl_usd"),
            "contact_name": fields.get("contact_name", ""),
            "raw_summary": fields.get("raw_summary", ""),
        }

        # Run scoring
        try:
            if lead_type == "project":
                score_result = await claude.score_project(enriched_record)
            elif lead_type == "counterparty":
                score_result = await claude.score_counterparty(enriched_record)
            elif lead_type == "fund":
                score_result = await claude.score_fund(enriched_record)
            else:
                score_result = await claude.score_project(enriched_record)
        except Exception as scoring_error:
            logger.error(f"[API:/score/{record_id}] Scoring failed: {scoring_error}")
            raise HTTPException(status_code=502, detail="Scoring service unavailable")

        # Determine route
        settings = get_settings()
        if score_result.exclusion_flag:
            route = "archive"
        elif score_result.plos_score >= settings.plos_threshold_principal:
            route = "principal"
        elif score_result.plos_score >= settings.plos_threshold_triage:
            route = "triage"
        else:
            route = "archive"

        # Update record
        update_fields = {
            "plos_score": score_result.plos_score,
            "plos_rationale": score_result.plos_rationale,
            "exclusion_flag": score_result.exclusion_flag,
            "score_breakdown": score_result.score_breakdown,
            "partner_fit": score_result.partner_fit_list,
            "route": route,
        }
        if score_result.exclusion_reason:
            update_fields["exclusion_reason"] = score_result.exclusion_reason

        airtable.update_opportunity(record_id, update_fields)

        logger.info(f"[API] Scored {record_id}: PLOS={score_result.plos_score:.1f} route={route}")

        return {
            "status": "scored",
            "record_id": record_id,
            "plos_score": score_result.plos_score,
            "route": route,
            "exclusion_flag": score_result.exclusion_flag,
            "timestamp": _utcnow().isoformat(),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[API:/score/{record_id}] Error: {e}")
        raise HTTPException(status_code=500, detail="Scoring failed")


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------


@router.post("/opportunities/{record_id}/route", summary="Manually route a deal")
async def route_opportunity(record_id: str, request: Request, _=Depends(require_editor_or_admin)):
    """
    Manually override the route for an opportunity.

    Request body:
        { "route": "principal" | "triage" | "archive" }
    """
    if not record_id or not record_id.startswith("rec"):
        raise HTTPException(status_code=400, detail="Invalid record ID")

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    new_route = body.get("route") if isinstance(body, dict) else None
    if new_route not in ("principal", "triage", "archive"):
        raise HTTPException(
            status_code=400,
            detail="Field 'route' must be one of: principal, triage, archive",
        )

    airtable = get_airtable_client()

    try:
        record = airtable.get_opportunity(record_id)
        if not record:
            raise HTTPException(status_code=404, detail=f"Opportunity {record_id} not found")

        airtable.update_opportunity(record_id, {"route": new_route})

        logger.info(f"[API] Route manually set for {record_id}: {new_route}")

        return {
            "status": "routed",
            "record_id": record_id,
            "route": new_route,
            "timestamp": _utcnow().isoformat(),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[API:/route/{record_id}] Error: {e}")
        raise HTTPException(status_code=500, detail="Routing failed")


# ---------------------------------------------------------------------------
# Contacts
# ---------------------------------------------------------------------------


@router.get("/opportunities/{record_id}/contacts", summary="Get contacts for an opportunity")
async def get_contacts(record_id: str, _=Depends(require_auth)):
    """Get all contacts linked to an opportunity."""
    if not record_id or not record_id.startswith("rec"):
        raise HTTPException(status_code=400, detail="Invalid record ID")

    airtable = get_airtable_client()

    try:
        contacts = airtable.list_contacts(linked_opportunity_id=record_id)
        return {
            "record_id": record_id,
            "count": len(contacts),
            "contacts": [
                {
                    "id": c.get("id"),
                    "fields": c.get("fields", {}),
                }
                for c in contacts
            ],
        }

    except Exception as e:
        logger.error(f"[API:/contacts/{record_id}] Error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get contacts")


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------


@router.get("/health", summary="Health check")
async def health_check():
    """
    Return system health status.

    Checks:
        - Application configuration
        - Airtable connectivity
        - Claude API key configured
        - Telegram bot status
    """
    settings = get_settings()
    health: Dict[str, Any] = {
        "status": "healthy",
        "timestamp": _utcnow().isoformat(),
        "version": "1.0.0",
        "checks": {},
    }

    # Config check
    health["checks"]["config"] = {
        "status": "ok",
        "app_name": settings.app_name,
        "environment": settings.app_env,
    }

    # Airtable check
    try:
        airtable = get_airtable_client()
        health["checks"]["airtable"] = {
            "status": "ok" if airtable.is_configured else "not_configured",
            "table": settings.airtable_opportunities_table,
        }
    except Exception as e:
        health["checks"]["airtable"] = {"status": "error", "detail": str(e)}
        health["status"] = "degraded"

    # Claude check
    health["checks"]["claude"] = {
        "status": "ok" if settings.is_claude_configured else "not_configured",
        "model_extractor": settings.anthropic_model_extractor,
    }

    # Telegram bot check
    bot = get_telegram_bot()
    health["checks"]["telegram"] = {
        "status": "connected" if bot and bot.client and bot.client.is_connected() else "not_connected",
        "configured": settings.is_telegram_configured,
    }

    return health


# ---------------------------------------------------------------------------
# Dashboard stats
# ---------------------------------------------------------------------------


@router.get("/stats", summary="Dashboard statistics")
async def dashboard_stats(_=Depends(require_auth)):
    """
    Return aggregate counts for the dashboard:
        - total: all opportunities
        - pending: enrichment_status = pending
        - enriched: enrichment_status = complete
        - scored: plos_score is not empty
        - principal_queue: route = principal
        - triage_queue: route = triage
        - archive: route = archive
    """
    airtable = get_airtable_client()
    settings = get_settings()

    try:
        all_records = airtable.list_opportunities(max_records=1000)

        total = len(all_records)
        pending = 0
        enriched = 0
        scored = 0
        principal_queue = 0
        triage_queue = 0
        archive_count = 0

        for record in all_records:
            fields = record.get("fields", {})

            if fields.get("enrichment_status") == "pending":
                pending += 1
            if fields.get("enrichment_status") == "complete":
                enriched += 1
            if fields.get("plos_score") is not None:
                scored += 1

            route = fields.get("route", "")
            if route == "principal":
                principal_queue += 1
            elif route == "triage":
                triage_queue += 1
            elif route == "archive":
                archive_count += 1

        return {
            "timestamp": _utcnow().isoformat(),
            "counts": {
                "total": total,
                "pending": pending,
                "enriched": enriched,
                "scored": scored,
                "principal_queue": principal_queue,
                "triage_queue": triage_queue,
                "archive": archive_count,
                "unrouted": total - principal_queue - triage_queue - archive_count,
            },
            "thresholds": {
                "principal": settings.plos_threshold_principal,
                "triage": settings.plos_threshold_triage,
            },
        }

    except Exception as e:
        logger.error(f"[API:/stats] Error: {e}")
        raise HTTPException(status_code=500, detail="Failed to compute stats")


# ---------------------------------------------------------------------------
# Create opportunity (manual entry — bypasses Claude)
# ---------------------------------------------------------------------------


@router.post("/opportunities", summary="Create a new opportunity manually")
async def create_opportunity(request: Request, user=Depends(require_editor_or_admin)):
    """
    Manually create a new opportunity. Bypasses the AI pipeline.

    Request body:
        {
            "project_name": "...",
            "ticker_symbol": "...",
            "lead_type": "project" | "counterparty" | "fund",
            "source_channel": "manual_paste" | "web_form" | ...,
            "raise_size_usd": 2000000,
            "valuation_usd": 15000000,
            "round_stage": "seed" | "series_a" | ...,
            "contact_name": "...",
            "contact_email": "...",
            "contact_role": "ceo" | "bd" | ...,
            "pillar_tags": ["otc", "primary"],
            "raw_text": "...",
            "raw_summary": "...",
            ...
        }
    """
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON object body")

    # Validate required field
    project_name = body.get("project_name", "").strip()
    if not project_name:
        raise HTTPException(status_code=400, detail="Field 'project_name' is required")

    # Build fields dict
    fields: Dict[str, Any] = {
        "project_name": project_name,
        "lead_type": body.get("lead_type", "project"),
        "source_channel": body.get("source_channel", "manual_paste"),
        "enrichment_status": body.get("enrichment_status", "pending"),
        "outreach_status": body.get("outreach_status", "not_sent"),
        "route": body.get("route", "triage"),
        "classification_confidence": 1.0,
        "created_by": body.get("created_by") or (user.get("user_id") if user else None),
    }

    # Optional fields — every Opportunity model field
    optional_fields = [
        "ticker_symbol", "website_url", "twitter_handle", "telegram_handle",
        "raise_size_usd", "valuation_usd", "round_stage",
        "contact_name", "contact_email", "contact_role", "contact_telegram",
        "urgency_signal", "pillar_tags", "position_size_usd", "token_to_move",
        "fund_aum_usd", "mandate_summary", "raw_text", "raw_summary",
        "plos_score", "plos_rationale", "exclusion_flag", "exclusion_reason",
        "route", "enrichment_status", "outreach_status", "outreach_variant",
        "enrichment_sources", "market_cap_usd", "fdv_usd", "tvl_usd",
        "tvl_change_30d", "raise_total_usd", "last_round_size_usd",
        "last_round_date", "unlock_next_date", "score_breakdown",
        "partner_fit", "draft_opener", "classification_confidence",
        "created_by", "updated_by", "assigned_to", "status", "priority", "tags",
    ]
    # Only skip empty values for new optional fields that may not exist in Airtable yet
    optional_new_fields = {"assigned_to", "status", "priority", "tags", "updated_by", "created_by"}
    for key in optional_fields:
        if key in body and body[key] is not None:
            if key in optional_new_fields and body[key] in ([], ""):
                continue
            fields[key] = body[key]

    airtable = get_airtable_client()
    try:
        record = _safe_airtable_create(airtable, fields)
        if not record:
            raise HTTPException(status_code=500, detail="Failed to create opportunity")
        return {
            "status": "created",
            "record_id": record.get("id"),
            "fields": record.get("fields", {}),
            "timestamp": _utcnow().isoformat(),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[API:/opportunities] Create error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create opportunity: {e}")


# ---------------------------------------------------------------------------
# Update opportunity
# ---------------------------------------------------------------------------


@router.patch("/opportunities/{record_id}", summary="Update an opportunity")
async def update_opportunity(record_id: str, request: Request, user=Depends(require_editor_or_admin)):
    """
    Update fields on an existing opportunity.

    Request body: partial fields dict — only included keys are updated.
    """
    if not record_id:
        raise HTTPException(status_code=400, detail="Invalid record ID")

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected JSON object body")

    airtable = get_airtable_client()

    try:
        record = airtable.get_opportunity(record_id)
        if not record:
            raise HTTPException(status_code=404, detail=f"Opportunity {record_id} not found")

        update_fields = dict(body)
        # Remove Airtable-managed fields
        update_fields.pop("created_at", None)
        update_fields.pop("updated_at", None)
        # Strip empty values for new/optional fields so Airtable doesn't error
        # on columns that may not exist yet
        optional_new_fields = {"assigned_to", "status", "priority", "tags", "updated_by", "created_by"}
        for key in list(update_fields.keys()):
            if key in optional_new_fields and update_fields[key] in (None, [], ""):
                update_fields.pop(key)
        # Auto-set updated_by
        if user:
            update_fields["updated_by"] = user.get("user_id")

        updated = _safe_airtable_update(airtable, record_id, update_fields)
        if not updated:
            raise HTTPException(status_code=500, detail="Update returned no record")

        return {
            "status": "updated",
            "record_id": record_id,
            "fields": updated.get("fields", {}),
            "timestamp": _utcnow().isoformat(),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[API:/opportunities/{record_id}] Update error: {e}")
        raise HTTPException(status_code=500, detail=f"Update failed: {e}")


# ---------------------------------------------------------------------------
# Delete opportunity
# ---------------------------------------------------------------------------


@router.delete("/opportunities/{record_id}", summary="Delete an opportunity")
async def delete_opportunity(record_id: str, _=Depends(require_admin)):
    """Delete an opportunity by record ID."""
    if not record_id:
        raise HTTPException(status_code=400, detail="Invalid record ID")

    airtable = get_airtable_client()

    try:
        record = airtable.get_opportunity(record_id)
        if not record:
            raise HTTPException(status_code=404, detail=f"Opportunity {record_id} not found")

        # For fallback store, remove from list
        if not airtable.is_configured:
            airtable._fallback_opportunities = [
                r for r in airtable._fallback_opportunities if r["id"] != record_id
            ]
        else:
            airtable.opportunities_table.delete(record_id)

        logger.info(f"[API] Deleted opportunity {record_id}")
        return {"status": "deleted", "record_id": record_id}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[API:/opportunities/{record_id}] Delete error: {e}")
        raise HTTPException(status_code=500, detail="Delete failed")


# ---------------------------------------------------------------------------
# Pipeline retry (admin only)
# ---------------------------------------------------------------------------


@router.post("/opportunities/{record_id}/reprocess", summary="Re-process raw text")
async def reprocess_opportunity(record_id: str, _=Depends(require_editor_or_admin)):
    """
    Re-process an opportunity's raw text through the capture pipeline.
    Useful for recovery when Claude classification timed out.
    """
    if not record_id or not record_id.startswith("rec"):
        raise HTTPException(status_code=400, detail="Invalid record ID")

    airtable = get_airtable_client()

    try:
        record = airtable.get_opportunity(record_id)
        if not record:
            raise HTTPException(status_code=404, detail=f"Opportunity {record_id} not found")

        fields = record.get("fields", {})
        raw_text = fields.get("raw_text", "")
        source = fields.get("source_channel", "manual_paste")

        if not raw_text:
            raise HTTPException(status_code=400, detail="No raw_text found on record")

        pipeline = _get_pipeline()
        result = await pipeline.process(
            raw_text=raw_text,
            source=source,
            timestamp=_utcnow(),
        )

        return {
            "status": "reprocessed",
            "record_id": record_id,
            "result": result,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[API:/reprocess/{record_id}] Error: {e}")
        raise HTTPException(status_code=500, detail="Reprocessing failed")
