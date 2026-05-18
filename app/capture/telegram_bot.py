"""
Luma DealFlow — Telegram Userbot

A Telethon-based userbot (connects as a real Telegram user, not a bot account)
that monitors configured groups/channels for deal-flow keywords and forwards
matching messages into the classify → extract → write pipeline.

Uses:
    - TELEGRAM_API_ID / TELEGRAM_API_HASH / TELEGRAM_PHONE for user auth
    - TELEGRAM_KEYWORDS for message filtering
    - TELEGRAM_PRINCIPAL_CHAT_ID for high-PLOS score alerts
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

try:
    from telethon import TelegramClient, events
    from telethon.errors import SessionPasswordNeededError
    TELETHON_AVAILABLE = True
except ImportError:
    TELETHON_AVAILABLE = False
    TelegramClient = None
    events = None
    SessionPasswordNeededError = None

from app.capture.pipeline import CapturePipeline
from app.core.config import get_settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Singleton pipeline instance (shared across handlers)
# ---------------------------------------------------------------------------

_pipeline: Optional[CapturePipeline] = None


def _get_pipeline() -> CapturePipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = CapturePipeline()
    return _pipeline


# ---------------------------------------------------------------------------
# TelegramUserBot
# ---------------------------------------------------------------------------


class TelegramUserBot:
    """
    Telethon-based Telegram userbot for deal-flow capture.

    Connects as a user account, listens to messages in joined groups/channels,
    filters by configured keywords, and routes matches to CapturePipeline.
    """

    def __init__(self):
        self.settings = get_settings()
        self.client: Optional[TelegramClient] = None
        self._handlers_registered = False
        self._keywords: List[str] = self.settings.telegram_keywords or []
        self._principal_chat_id: Optional[str] = (
            self.settings.telegram_principal_chat_id or None
        )

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def start(self) -> None:
        """
        Initialize the Telegram client and start listening for messages.

        Raises:
            RuntimeError: if Telegram credentials are not configured.
        """
        if not self.settings.is_telegram_configured:
            raise RuntimeError(
                "Telegram not configured — set TELEGRAM_API_ID, "
                "TELEGRAM_API_HASH, and TELEGRAM_PHONE"
            )

        session_path = (
            f"/tmp/{self.settings.telegram_session_name}"
        )
        self.client = TelegramClient(
            session_path,
            self.settings.telegram_api_id,
            self.settings.telegram_api_hash,
        )

        logger.info(
            f"[TELEGRAM] Starting userbot — session={session_path} "
            f"phone={self.settings.telegram_phone}"
        )

        await self.client.start(
            phone=self.settings.telegram_phone,
            code_callback=self._code_callback,
            password_callback=self._password_callback,
        )

        me = await self.client.get_me()
        logger.info(f"[TELEGRAM] Connected as {me.first_name} (@{me.username})")

        # Register message handlers
        self._register_handlers()

    async def stop(self) -> None:
        """Gracefully disconnect the Telegram client."""
        if self.client and self.client.is_connected():
            logger.info("[TELEGRAM] Disconnecting userbot...")
            await self.client.disconnect()
            logger.info("[TELEGRAM] Disconnected")

    # ------------------------------------------------------------------
    # Handlers
    # ------------------------------------------------------------------

    def _register_handlers(self) -> None:
        """Register Telethon event handlers."""
        if self._handlers_registered:
            return
        if self.client is None:
            raise RuntimeError("Client not initialized — call start() first")

        if not TELETHON_AVAILABLE or events is None:
            logger.warning("Telethon not available — skipping handler registration")
            return

        @self.client.on(events.NewMessage(incoming=True))
        async def _on_new_message(event) -> None:
            await self.message_handler(event)

        @self.client.on(events.MessageEdited(incoming=True))
        async def _on_edited_message(event) -> None:
            # Edited messages: re-process if they now match keywords
            await self.message_handler(event, is_edit=True)

        self._handlers_registered = True
        logger.info("[TELEGRAM] Message handlers registered")

    async def message_handler(
        self,
        event,
        is_edit: bool = False,
    ) -> None:
        """
        Handle a new or edited Telegram message.

        Filters by keywords and routes matching messages to the pipeline.
        """
        try:
            message = event.message
            if not message or not message.text:
                return

            text = message.text.strip()
            source_chat = ""

            # Resolve chat name
            try:
                chat = await event.get_chat()
                source_chat = getattr(chat, "title", None) or getattr(chat, "username", None) or str(chat.id)
            except Exception:
                source_chat = str(event.chat_id) if event.chat_id else "unknown"

            # Keyword filtering
            matched_keywords = self._match_keywords(text)
            if not matched_keywords:
                return  # Silently skip non-matching messages

            action = "EDITED" if is_edit else "NEW"
            logger.info(
                f"[TELEGRAM:{action}] chat={source_chat} "
                f"keywords={matched_keywords} len={len(text)}"
            )

            # Route through the pipeline
            await process_telegram_message(
                message_text=text,
                source_chat=source_chat,
                timestamp=message.date,
                extra_meta={
                    "matched_keywords": matched_keywords,
                    "message_id": message.id,
                    "chat_id": event.chat_id,
                    "is_edit": is_edit,
                    "sender_id": message.sender_id,
                },
            )

        except Exception as e:
            logger.error(f"[TELEGRAM] Message handler error: {e}", exc_info=True)

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------

    async def send_principal_notification(self, text: str) -> None:
        """
        Send a high-PLOS alert to the principal's Telegram chat.

        Args:
            text: The notification message text.
        """
        if not self._principal_chat_id:
            logger.warning("[TELEGRAM] No principal chat ID configured — skipping alert")
            return

        if not self.client or not self.client.is_connected():
            logger.warning("[TELEGRAM] Client not connected — skipping alert")
            return

        try:
            await self.client.send_message(
                self._principal_chat_id,
                f"🔔 **Principal Alert**\n\n{text}",
                parse_mode="markdown",
            )
            logger.info(f"[TELEGRAM] Principal notification sent")
        except Exception as e:
            logger.error(f"[TELEGRAM] Failed to send principal notification: {e}")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _match_keywords(self, text: str) -> List[str]:
        """
        Check if the message text contains any configured keywords.

        Returns a list of matched keywords (empty if none match).
        """
        text_lower = text.lower()
        return [kw for kw in self._keywords if kw in text_lower]

    @staticmethod
    async def _code_callback() -> str:
        """Prompt for the Telegram login code (for first-time auth)."""
        logger.info("[TELEGRAM] Login code required — prompting...")
        # In production, this should be handled via a pre-authorized session
        # or a secure code delivery mechanism. This fallback logs the need.
        return input("Enter Telegram login code: ")

    @staticmethod
    async def _password_callback() -> str:
        """Prompt for 2FA password if required."""
        logger.info("[TELEGRAM] 2FA password required — prompting...")
        return input("Enter 2FA password: ")


# ---------------------------------------------------------------------------
# Public entry-point used by the pipeline caller
# ---------------------------------------------------------------------------


async def process_telegram_message(
    message_text: str,
    source_chat: str,
    timestamp: Optional[datetime] = None,
    extra_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Process a captured Telegram message through the capture pipeline.

    This is the bridge between the Telegram bot layer and the core pipeline.
    All Telegram-captured messages flow through here.

    Args:
        message_text: The raw message text.
        source_chat: Name or ID of the source chat/group.
        timestamp: When the message was sent (defaults to now).
        extra_meta: Additional metadata (keywords, message_id, etc.)

    Returns:
        Pipeline result dict with status, opportunity_id, lead_type, etc.
    """
    pipeline = _get_pipeline()
    extra_meta = extra_meta or {}

    logger.info(
        f"[CAPTURE:telegram] chat={source_chat} "
        f"keywords={extra_meta.get('matched_keywords', [])}"
    )

    result = await pipeline.process(
        raw_text=message_text,
        source="telegram_group",
        timestamp=timestamp or datetime.now(timezone.utc),
        extra_meta=extra_meta,
    )

    return result


# ---------------------------------------------------------------------------
# Convenience: start / stop helpers for application lifecycle
# ---------------------------------------------------------------------------

_bot_instance: Optional[TelegramUserBot] = None


async def start_telegram_bot() -> TelegramUserBot:
    """Create and start the Telegram userbot singleton."""
    global _bot_instance
    _bot_instance = TelegramUserBot()
    await _bot_instance.start()
    return _bot_instance


async def stop_telegram_bot() -> None:
    """Stop the Telegram userbot singleton."""
    global _bot_instance
    if _bot_instance:
        await _bot_instance.stop()
        _bot_instance = None


def get_telegram_bot() -> Optional[TelegramUserBot]:
    """Get the running Telegram userbot instance (if any)."""
    return _bot_instance
