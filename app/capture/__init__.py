"""
Luma DealFlow — Capture Layer

Handles all inbound lead capture from multiple channels:
- Telegram (via Telethon userbot)
- Email webhooks (Cloudflare/Mailgun)
- Twitter webhooks
- LinkedIn webhooks
- Manual paste (web form / Telegram bot)

All capture flows route through CapturePipeline for classify → extract → write.
"""

from app.capture.pipeline import CapturePipeline

__all__ = ["CapturePipeline"]
