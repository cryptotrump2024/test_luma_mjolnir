"""
Luma DealFlow — FastAPI Application Entry Point
Web3 capital solutions deal flow automation system
"""

from fastapi import FastAPI, Request, HTTPException, Form, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

import logging
import datetime
import random

# Import routers
from app.api.routes import router as api_router
from app.capture.webhook_handlers import router as webhook_router

# Real data layer
from app.core.airtable_client import get_airtable_client
from app.core.config import get_settings
from app.core.auth import authenticate, set_auth_cookie, clear_auth_cookie, require_auth, redirect_to_login, get_user, get_current_user
from app.core.formatting import format_usd

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s — %(name)s — %(levelname)s — %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Luma DealFlow",
    description="Web3 capital solutions deal flow automation",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)


@app.on_event("startup")
async def startup_event():
    """Run schema validation and color sync on startup."""
    try:
        client = get_airtable_client()
        if client.is_configured:
            client.setup_schema()
    except Exception as exc:
        logger.warning(f"Startup schema sync failed (non-critical): {exc}")


# Include routers
app.include_router(api_router, prefix="/api/v1")
app.include_router(webhook_router, prefix="/webhooks")

# Templates
templates = Jinja2Templates(directory="app/dashboard/templates")
templates.env.filters["usd"] = format_usd


# ────────────────────────────────
# Data helpers
# ────────────────────────────────

def _record_to_dict(record: dict) -> dict:
    """Flatten an Airtable-style record into a template-friendly dict."""
    fields = record.get("fields", {})
    result = {
        "id": record.get("id", ""),
        "created_at": fields.get("created_at", record.get("createdTime", "")),
        "updated_at": fields.get("updated_at", ""),
    }
    # Map Airtable field names to template field names
    mapping = {
        "project_name": "project_name",
        "ticker_symbol": "ticker",
        "lead_type": "type",
        "source_channel": "source",
        "plos_score": "plos",
        "enrichment_status": "enrichment_status",
        "outreach_status": "outreach_status",
        "route": "route",
        "status": "status",
        "raw_text": "raw_text",
        "raw_summary": "raw_summary",
        "raise_size_usd": "raise_size_usd",
        "valuation_usd": "valuation_usd",
        "round_stage": "round_stage",
        "contact_name": "contact_name",
        "contact_email": "contact_email",
        "contact_role": "contact_role",
        "contact_telegram": "contact_telegram",
        "pillar_tags": "pillar_tags",
        "position_size_usd": "position_size_usd",
        "token_to_move": "token_to_move",
        "fund_aum_usd": "fund_aum_usd",
        "mandate_summary": "mandate_summary",
        "exclusion_flag": "exclusion_flag",
        "exclusion_reason": "exclusion_reason",
        "plos_rationale": "plos_rationale",
        "classification_confidence": "classification_confidence",
        "website_url": "website_url",
        "twitter_handle": "twitter_handle",
        "telegram_handle": "telegram_handle",
        "market_cap_usd": "market_cap_usd",
        "fdv_usd": "fdv_usd",
        "tvl_usd": "tvl_usd",
        "tvl_change_30d": "tvl_change_30d",
        "raise_total_usd": "raise_total_usd",
        "last_round_size_usd": "last_round_size_usd",
        "last_round_date": "last_round_date",
        "unlock_next_date": "unlock_next_date",
        "enrichment_sources": "enrichment_sources",
        "outreach_variant": "outreach_variant",
        "draft_opener": "draft_opener",
        "assigned_to": "assigned_to",
        "priority": "priority",
        "tags": "tags",
        "created_by": "created_by",
        "updated_by": "updated_by",
        "contact_role": "contact_role",
        "position_size_usd": "position_size_usd",
        "token_to_move": "token_to_move",
        "fund_aum_usd": "fund_aum_usd",
        "decision_makers": "decision_makers",
        "partner_fit": "partner_fit",
        "sequence_subject_1": "sequence_subject_1",
        "sequence_body_1": "sequence_body_1",
        "sequence_subject_2": "sequence_subject_2",
        "sequence_body_2": "sequence_body_2",
        "sequence_subject_3": "sequence_subject_3",
        "sequence_body_3": "sequence_body_3",
        "telegram_opener": "telegram_opener",
        "captured_at": "captured_at",
    }
    for src, dst in mapping.items():
        if src in fields:
            result[dst] = fields[src]
    # Ensure defaults
    result.setdefault("project_name", "Untitled")
    result.setdefault("ticker", "")
    result.setdefault("type", "project")
    result.setdefault("source", "manual_paste")
    result.setdefault("plos", None)
    result.setdefault("status", "new")
    result.setdefault("enrichment_status", "pending")
    result.setdefault("outreach_status", "not_sent")
    result.setdefault("route", "")
    result.setdefault("raw_text", "")
    result.setdefault("assigned_to", "")
    result.setdefault("priority", "")
    result.setdefault("tags", [])
    result.setdefault("contact_role", "")
    result.setdefault("position_size_usd", None)
    result.setdefault("token_to_move", "")
    result.setdefault("fund_aum_usd", None)
    result.setdefault("decision_makers", [])
    result.setdefault("partner_fit", [])
    result.setdefault("sequence_subject_1", "")
    result.setdefault("sequence_body_1", "")
    result.setdefault("sequence_subject_2", "")
    result.setdefault("sequence_body_2", "")
    result.setdefault("sequence_subject_3", "")
    result.setdefault("sequence_body_3", "")
    result.setdefault("telegram_opener", "")
    result.setdefault("captured_at", "")
    return result


def _get_all_opportunities() -> list:
    """Fetch all opportunities from the data store."""
    try:
        client = get_airtable_client()
        records = client.list_opportunities(max_records=1000)
        return [_record_to_dict(r) for r in records]
    except Exception as e:
        logger.error(f"[MAIN] Failed to load opportunities: {e}")
        return []


def _compute_stats(opportunities: list) -> dict:
    """Compute dashboard stats from real opportunity data."""
    from datetime import datetime, timezone
    total = len(opportunities)
    pending_enrichment = sum(1 for o in opportunities if o.get("enrichment_status") == "pending")
    principal_queue = sum(1 for o in opportunities if o.get("route") == "principal")
    triage_queue = sum(1 for o in opportunities if o.get("route") == "triage")
    archive_queue = sum(1 for o in opportunities if o.get("route") == "archive")
    scored = [o for o in opportunities if o.get("plos") is not None]
    avg_plos = round(sum(o["plos"] for o in scored) / len(scored), 1) if scored else 0.0

    # Reply rate: count replied / count sent
    sent = sum(1 for o in opportunities if o.get("outreach_status") in ("sequenced", "sent", "replied"))
    replied = sum(1 for o in opportunities if o.get("outreach_status") == "replied")
    reply_rate = round((replied / sent) * 100, 1) if sent else 0.0

    # Today counts
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    enriched_today = 0
    outreach_sent_today = 0
    for o in opportunities:
        updated = o.get("updated_at", "")[:10]
        if updated == today:
            if o.get("enrichment_status") == "complete":
                enriched_today += 1
            if o.get("outreach_status") in ("sequenced", "sent"):
                outreach_sent_today += 1

    return {
        "total_leads": total,
        "pending_enrichment": pending_enrichment,
        "principal_queue": principal_queue,
        "triage_queue": triage_queue,
        "archive_queue": archive_queue,
        "reply_rate": reply_rate,
        "avg_plos": avg_plos,
        "enriched_today": enriched_today,
        "outreach_sent_today": outreach_sent_today,
    }


def _build_enrichment_stats(opportunities: list) -> dict:
    """Compute enrichment stats from real data."""
    total = len(opportunities)
    pending = sum(1 for o in opportunities if o.get("enrichment_status") == "pending")
    failed = sum(1 for o in opportunities if o.get("enrichment_status") == "failed")
    partial = sum(1 for o in opportunities if o.get("enrichment_status") == "partial")
    complete = sum(1 for o in opportunities if o.get("enrichment_status") == "complete")

    # Build source hit stats
    source_counts = {}
    for o in opportunities:
        sources = o.get("enrichment_sources") or []
        for s in sources:
            source_counts[s] = source_counts.get(s, 0) + 1

    sources_list = []
    for name, hits in source_counts.items():
        sources_list.append({
            "name": name.replace("_", " ").title(),
            "total": total,
            "hits": hits,
            "hit_rate": round((hits / total) * 100, 1) if total else 0,
        })

    # Recent runs from actual records
    recent = []
    for o in opportunities:
        if o.get("enrichment_status") in ("complete", "partial", "failed"):
            recent.append({
                "id": o["id"],
                "record": o.get("project_name", "Unknown"),
                "status": o.get("enrichment_status", "unknown"),
                "sources_hit": len(o.get("enrichment_sources", [])),
                "timestamp": o.get("updated_at", ""),
            })
    recent.sort(key=lambda x: x["timestamp"], reverse=True)

    return {
        "total_enriched": complete + partial,
        "pending": pending,
        "failed": failed,
        "sources": sources_list or [],
        "recent_runs": recent[:5],
    }


def _build_outreach_stats(opportunities: list) -> dict:
    """Compute outreach stats from real data."""
    sent = sum(1 for o in opportunities if o.get("outreach_status") in ("sequenced", "sent"))
    replied = sum(1 for o in opportunities if o.get("outreach_status") == "replied")
    opted_out = sum(1 for o in opportunities if o.get("outreach_status") == "opted_out")
    reply_rate = round((replied / sent) * 100, 1) if sent else 0.0

    # Build real sequences from outreach_variant values
    sequences = {}
    for o in opportunities:
        variant = o.get("outreach_variant") or "unspecified"
        if variant not in sequences:
            sequences[variant] = {"name": variant.replace("_", " ").title(), "sent": 0, "replied": 0, "opted_out": 0}
        if o.get("outreach_status") in ("sequenced", "sent", "replied"):
            sequences[variant]["sent"] += 1
        if o.get("outreach_status") == "replied":
            sequences[variant]["replied"] += 1
        if o.get("outreach_status") == "opted_out":
            sequences[variant]["opted_out"] += 1

    for seq in sequences.values():
        seq["rate"] = round((seq["replied"] / seq["sent"]) * 100, 1) if seq["sent"] else 0.0

    # Recent replies
    recent_replies = []
    for o in opportunities:
        if o.get("outreach_status") == "replied":
            preview = o.get("last_reply_text", "") or "Reply received"
            if len(preview) > 120:
                preview = preview[:117] + "..."
            recent_replies.append({
                "project": o.get("project_name", "Unknown"),
                "contact": o.get("contact_email") or o.get("contact_name", "unknown"),
                "sentiment": o.get("reply_sentiment") or "neutral",
                "preview": preview,
                "time": o.get("updated_at", ""),
            })

    # Sent includes anyone who was sequenced, sent, or replied
    sent = sum(1 for o in opportunities if o.get("outreach_status") in ("sequenced", "sent", "replied"))
    reply_rate = round((replied / sent) * 100, 1) if sent else 0.0

    return {
        "sent": sent,
        "replied": replied,
        "opted_out": opted_out,
        "reply_rate": reply_rate,
        "sequences": list(sequences.values()),
        "recent_replies": recent_replies[:5],
    }


def _build_detail_enrichment(fields: dict) -> dict:
    """Build enrichment display data from flat fields."""
    return {
        "twitter": {
            "handle": fields.get("twitter_handle") or "—",
        },
        "market_data": {
            "market_cap": fields.get("market_cap_usd"),
            "fdv": fields.get("fdv_usd"),
            "tvl": fields.get("tvl_usd"),
            "tvl_change_30d": fields.get("tvl_change_30d"),
            "listed": bool(fields.get("market_cap_usd") or fields.get("fdv_usd")),
        },
        "raise_data": {
            "raise_total": fields.get("raise_total_usd"),
            "last_round_size": fields.get("last_round_size_usd"),
            "last_round_date": fields.get("last_round_date") or "—",
        },
    }


def _build_detail_score_breakdown(fields: dict) -> dict:
    """Build score breakdown from stored score_breakdown dict."""
    breakdown = fields.get("score_breakdown")
    if breakdown and isinstance(breakdown, dict):
        return breakdown
    return {}


def _build_detail_contacts(fields: dict) -> list:
    """Build contacts list from flat fields."""
    contacts = []
    if fields.get("contact_name"):
        contacts.append({
            "name": fields["contact_name"],
            "role": fields.get("contact_role", "other"),
            "email": fields.get("contact_email", ""),
            "source": "enrichment",
        })
    return contacts


def _build_opportunity_detail(record: dict) -> dict:
    """Build full detail dict from a raw Airtable record."""
    fields = record.get("fields", {})
    d = _record_to_dict(record)
    d["extracted_fields"] = {
        "raise_amount": format_usd(fields.get("raise_size_usd")),
        "valuation": f"{format_usd(fields.get('valuation_usd'))} FDV" if fields.get("valuation_usd") else "—",
        "token_type": "—",
        "stage": fields.get("round_stage", "—") or "—",
        "team_size": "—",
        "chain": "—",
        "launch_date": "—",
        "position_size": format_usd(fields.get("position_size_usd")),
        "fund_aum": format_usd(fields.get("fund_aum_usd")),
    }
    d["enrichment"] = _build_detail_enrichment(fields)
    d["score_breakdown"] = _build_detail_score_breakdown(fields)
    d["contacts"] = _build_detail_contacts(fields)
    return d


# ────────────────────────────────
# Mock data generators (fallback only)
# ────────────────────────────────

def _mock_stats():
    return {
        "total_leads": 0,
        "pending_enrichment": 0,
        "principal_queue": 0,
        "triage_queue": 0,
        "reply_rate": 0.0,
        "avg_plos": 0.0,
        "enriched_today": 0,
        "outreach_sent_today": 0,
        "system_health": "healthy",
    }


def _mock_opportunities(count=20, queue="all"):
    return []


def _mock_enrichment_stats():
    return {"total_enriched": 0, "pending": 0, "failed": 0, "avg_runtime_ms": 0, "sources": [], "recent_runs": []}


def _mock_outreach_stats():
    return {"sent": 0, "replied": 0, "opted_out": 0, "reply_rate": 0.0, "sequences": [], "recent_replies": []}


def _mock_opportunity_detail(record_id: str):
    return {
        "id": record_id,
        "project_name": "Not Found",
        "ticker": "",
        "plos": 0,
        "route": "",
        "type": "",
        "source": "",
        "status": "",
        "raw_text": "",
        "assigned_to": "",
        "priority": "",
        "tags": [],
        "contact_role": "",
        "position_size_usd": None,
        "token_to_move": "",
        "fund_aum_usd": None,
        "decision_makers": [],
        "partner_fit": [],
        "sequence_subject_1": "",
        "sequence_body_1": "",
        "sequence_subject_2": "",
        "sequence_body_2": "",
        "sequence_subject_3": "",
        "sequence_body_3": "",
        "telegram_opener": "",
        "captured_at": "",
        "extracted_fields": {},
        "enrichment": {},
        "score_breakdown": {},
        "contacts": [],
    }


# ────────────────────────────────
# Auth Routes
# ────────────────────────────────

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Login form."""
    response = templates.TemplateResponse(request, "login.html", {"error": None})
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.post("/login", response_class=HTMLResponse)
async def login_submit(request: Request, user_id: str = Form(""), password: str = Form("")):
    """Process login."""
    logger.info("[LOGIN] Attempt: user_id=%s", user_id)
    user = authenticate(user_id, password)
    if not user:
        logger.warning("[LOGIN] Failed: user_id=%s", user_id)
        response = templates.TemplateResponse(request, "login.html", {
            "error": "Invalid username or password",
        }, status_code=401)
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        return response
    response = RedirectResponse(url="/", status_code=302)
    set_auth_cookie(response, user_id)
    logger.info("[LOGIN] Success: user_id=%s", user_id)
    return response


@app.get("/logout")
async def logout(request: Request):
    """Clear cookie and redirect to login."""
    response = RedirectResponse(url="/login", status_code=302)
    clear_auth_cookie(response)
    return response


# ────────────────────────────────
# Page Routes
# ────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Main dashboard page."""
    if redirect_to_login(request):
        return RedirectResponse(url="/login", status_code=302)
    user = get_current_user(request)
    auth_user = user or {"user_id": "", "name": "", "access_role": "editor"}
    opportunities = _get_all_opportunities()
    stats = _compute_stats(opportunities) if opportunities else _mock_stats()
    enrichment_stats = _build_enrichment_stats(opportunities) if opportunities else _mock_enrichment_stats()
    outreach_stats = _build_outreach_stats(opportunities) if opportunities else _mock_outreach_stats()

    response = templates.TemplateResponse(request, "dashboard.html", {
        "active_page": "dashboard",
        "stats": stats,
        "opportunities": opportunities[:20],
        "enrichment_stats": enrichment_stats,
        "outreach_stats": outreach_stats,
        "user": auth_user,
    })
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.get("/opportunities", response_class=HTMLResponse)
async def opportunities_page(request: Request, queue: str = "all"):
    """Opportunities list page with queue filtering."""
    if redirect_to_login(request):
        return RedirectResponse(url="/login", status_code=302)
    user = get_current_user(request)
    auth_user = user or {"user_id": "", "name": "", "access_role": "editor"}
    all_opps = _get_all_opportunities()

    if queue == "principal":
        opportunities = [o for o in all_opps if o.get("route") == "principal"]
    elif queue == "triage":
        opportunities = [o for o in all_opps if o.get("route") == "triage"]
    elif queue == "archive":
        opportunities = [o for o in all_opps if o.get("route") == "archive"]
    elif queue == "excluded":
        opportunities = [o for o in all_opps if o.get("exclusion_flag")]
    else:
        opportunities = all_opps

    stats = _compute_stats(all_opps) if all_opps else _mock_stats()

    queue_labels = {
        "all": "All Opportunities",
        "principal": "Principal Queue (≥7)",
        "triage": "Triage Queue (4–7)",
        "archive": "Archive (<4)",
        "excluded": "Excluded",
    }

    response = templates.TemplateResponse(request, "opportunities.html", {
        "active_page": "opportunities",
        "queue": queue,
        "queue_label": queue_labels.get(queue, "All"),
        "opportunities": opportunities,
        "stats": stats,
        "user": auth_user,
    })
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.get("/opportunities/{record_id}", response_class=HTMLResponse)
async def opportunity_detail(request: Request, record_id: str):
    """Single opportunity detail page."""
    if redirect_to_login(request):
        return RedirectResponse(url="/login", status_code=302)
    user = get_current_user(request)
    auth_user = user or {"user_id": "", "name": "", "access_role": "editor"}
    client = get_airtable_client()
    record = client.get_opportunity(record_id)
    all_opps = _get_all_opportunities()
    stats = _compute_stats(all_opps) if all_opps else _mock_stats()

    if record:
        opportunity = _build_opportunity_detail(record)
    else:
        opportunity = _mock_opportunity_detail(record_id)

    response = templates.TemplateResponse(request, "opportunity_detail.html", {
        "active_page": "opportunities",
        "opportunity": opportunity,
        "stats": stats,
        "user": auth_user,
    })
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.get("/enrichment", response_class=HTMLResponse)
async def enrichment_page(request: Request):
    """Enrichment status and monitoring page."""
    if redirect_to_login(request):
        return RedirectResponse(url="/login", status_code=302)
    user = get_current_user(request)
    auth_user = user or {"user_id": "", "name": "", "access_role": "editor"}
    opportunities = _get_all_opportunities()
    enrichment_stats = _build_enrichment_stats(opportunities) if opportunities else _mock_enrichment_stats()
    stats = _compute_stats(opportunities) if opportunities else _mock_stats()

    response = templates.TemplateResponse(request, "enrichment.html", {
        "active_page": "enrichment",
        "enrichment_stats": enrichment_stats,
        "stats": stats,
        "user": auth_user,
    })
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.get("/outreach", response_class=HTMLResponse)
async def outreach_page(request: Request):
    """Outreach status page."""
    if redirect_to_login(request):
        return RedirectResponse(url="/login", status_code=302)
    user = get_current_user(request)
    auth_user = user or {"user_id": "", "name": "", "access_role": "editor"}
    opportunities = _get_all_opportunities()
    outreach_stats = _build_outreach_stats(opportunities) if opportunities else _mock_outreach_stats()
    stats = _compute_stats(opportunities) if opportunities else _mock_stats()

    response = templates.TemplateResponse(request, "outreach.html", {
        "active_page": "outreach",
        "outreach_stats": outreach_stats,
        "stats": stats,
        "user": auth_user,
    })
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


# ────────────────────────────────
# Health Check
# ────────────────────────────────

@app.get("/health")
async def health_check():
    return {"status": "ok", "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()}
