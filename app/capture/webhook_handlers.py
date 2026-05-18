"""Webhook handlers for external integrations (n8n, Airtable, forms)."""

from fastapi import APIRouter, Request, HTTPException, Header, BackgroundTasks
from typing import Optional
import logging
import hmac
import hashlib

from app.models.schemas import WebhookPayload, WebhookResponse

router = APIRouter(tags=["webhooks"])
logger = logging.getLogger(__name__)


async def _process_n8n_payload(payload: dict) -> str:
    """Process an incoming n8n workflow payload."""
    logger.info(f"Processing n8n payload: {payload.get('event', 'unknown')}")
    # TODO: Implement actual processing
    return "processed"


async def _process_airtable_webhook(payload: dict) -> str:
    """Process an Airtable webhook payload."""
    logger.info(f"Processing Airtable webhook: {payload.get('event', 'unknown')}")
    # TODO: Implement actual processing
    return "processed"


async def _process_form_submission(payload: dict) -> str:
    """Process a deal submission form payload."""
    logger.info(f"Processing form submission from: {payload.get('submitter_email', 'unknown')}")
    # TODO: Implement actual processing
    return "processed"


# ─── n8n Webhook ────────────────────────────────

@router.post("/n8n")
async def n8n_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_n8n_signature: Optional[str] = Header(None),
):
    """Receive n8n workflow trigger payloads."""
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    event = payload.get("event", "unknown")
    logger.info(f"n8n webhook received: event={event}")

    processed_id = await _process_n8n_payload(payload)

    return WebhookResponse(
        received=True,
        event=event,
        message="Payload received and processing",
        processed_id=processed_id,
    )


# ─── Airtable Webhook ───────────────────────────

@router.post("/airtable")
async def airtable_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_airtable_signature: Optional[str] = Header(None),
):
    """Receive Airtable change event webhooks."""
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    event = payload.get("event", "unknown")
    logger.info(f"Airtable webhook received: event={event}")

    processed_id = await _process_airtable_webhook(payload)

    return WebhookResponse(
        received=True,
        event=event,
        message="Airtable event received",
        processed_id=processed_id,
    )


# ─── Form Submission ────────────────────────────

@router.post("/submit")
async def form_submission(
    request: Request,
    background_tasks: BackgroundTasks,
):
    """Receive deal submission form entries."""
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    logger.info(f"Form submission received from: {payload.get('submitter_email', 'unknown')}")

    processed_id = await _process_form_submission(payload)

    return WebhookResponse(
        received=True,
        event="form_submission",
        message="Submission received and queued for processing",
        processed_id=processed_id,
    )


# ─── Generic Webhook (catch-all) ────────────────

@router.post("/{source}")
async def generic_webhook(
    source: str,
    request: Request,
    background_tasks: BackgroundTasks,
):
    """Generic webhook receiver for any source."""
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    logger.info(f"Generic webhook from {source}: {payload.get('event', 'unknown')}")

    return WebhookResponse(
        received=True,
        event=payload.get("event", "unknown"),
        message=f"Webhook from {source} received",
    )
