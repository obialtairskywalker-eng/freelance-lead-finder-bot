from __future__ import annotations

import asyncio
import hashlib
import logging
import random
from collections import deque
from datetime import datetime, timedelta, timezone
from typing import Awaitable, Callable

from loader import Settings
from models import JobPosting, ProcessDecision

try:
    from telethon import TelegramClient, events
except ImportError:  # pragma: no cover - dependency is listed in requirements.txt
    TelegramClient = None
    events = None

logger = logging.getLogger(__name__)

TelegramJobCallback = Callable[[JobPosting], Awaitable[ProcessDecision]]


class TelegramUserbotMonitor:
    def __init__(self, settings: Settings, callback: TelegramJobCallback) -> None:
        self.settings = settings
        self.callback = callback
        self.client = None
        self._auto_reply_times: deque[datetime] = deque()

    async def run(self) -> None:
        if TelegramClient is None or events is None:
            logger.error("Telethon is not installed. Run: pip install -r requirements.txt")
            return
        if not self.settings.telegram_enabled:
            logger.warning("Telegram userbot disabled: API_ID or API_HASH is missing.")
            return

        self.client = TelegramClient(
            self.settings.telegram_session,
            self.settings.api_id,
            self.settings.api_hash,
        )

        try:
            async with self.client:
                me = await self.client.get_me()
                if getattr(me, "bot", False):
                    logger.error(
                        "Telegram session is authorized as a bot (@%s). "
                        "Userbot parsing requires logging in with a normal Telegram account phone number. "
                        "Change TELEGRAM_SESSION or delete the old .session file and log in by phone.",
                        getattr(me, "username", "unknown"),
                    )
                    return

                entities = await self._resolve_entities()
                if not entities:
                    logger.warning("No Telegram chats resolved; userbot will idle.")
                else:
                    await self._scan_history(entities)
                    self.client.add_event_handler(
                        self._handle_new_message,
                        events.NewMessage(chats=entities),
                    )
                    logger.info("Telegram userbot is listening to %s chats/channels.", len(entities))

                await self.client.run_until_disconnected()
        except EOFError:
            logger.error(
                "Interactive Telegram login is required. Run: python login_userbot.py "
                "in your own PowerShell window and enter your phone number/code."
            )

    async def _resolve_entities(self) -> list[object]:
        assert self.client is not None
        entities = []
        for chat in self.settings.telegram_chats:
            try:
                entity = await self.client.get_entity(chat)
                entities.append(entity)
                title = getattr(entity, "title", None) or getattr(entity, "username", chat)
                logger.info("Telegram source resolved: %s (%s)", title, chat)
            except Exception as exc:
                logger.error("Could not resolve Telegram source %s: %s", chat, exc)
        return entities

    async def _scan_history(self, entities: list[object]) -> None:
        if self.settings.startup_scan_limit <= 0:
            return

        assert self.client is not None
        for entity in entities:
            title = getattr(entity, "title", None) or getattr(entity, "username", str(entity))
            logger.info("Scanning Telegram history: %s limit=%s", title, self.settings.startup_scan_limit)
            try:
                async for message in self.client.iter_messages(entity, limit=self.settings.startup_scan_limit):
                    if not getattr(message, "raw_text", None):
                        continue
                    job = await self._message_to_job(message)
                    await self.callback(job)
            except Exception as exc:
                logger.exception("History scan failed for %s: %s", title, exc)

    async def _handle_new_message(self, event: object) -> None:
        try:
            text = getattr(event, "raw_text", "") or ""
            if not text.strip():
                return

            job = await self._event_to_job(event)
            decision = await self.callback(job)
            if decision.auto_reply_allowed and decision.reply_text:
                await self._maybe_auto_reply(event, decision)
        except Exception as exc:
            logger.exception("Telegram message handler failed: %s", exc)

    async def _event_to_job(self, event: object) -> JobPosting:
        chat = await event.get_chat()
        sender = await event.get_sender()
        text = getattr(event, "raw_text", "") or ""
        message_id = getattr(event, "id", None) or getattr(getattr(event, "message", None), "id", "")
        message_date = getattr(getattr(event, "message", None), "date", None)
        return self._build_job(chat=chat, sender=sender, message_id=message_id, text=text, message_date=message_date)

    async def _message_to_job(self, message: object) -> JobPosting:
        chat = await message.get_chat()
        sender = await message.get_sender()
        text = getattr(message, "raw_text", "") or ""
        message_id = getattr(message, "id", "")
        message_date = getattr(message, "date", None)
        return self._build_job(chat=chat, sender=sender, message_id=message_id, text=text, message_date=message_date)

    def _build_job(
        self,
        chat: object,
        sender: object,
        message_id: object,
        text: str,
        message_date: datetime | None,
    ) -> JobPosting:
        username = getattr(chat, "username", None)
        title = getattr(chat, "title", None) or (f"@{username}" if username else "Telegram")
        url = f"https://t.me/{username}/{message_id}" if username and message_id else None
        author_id = getattr(sender, "id", None)
        chat_id = getattr(chat, "id", None)
        item_id = _make_telegram_id(chat_id, message_id, text)

        return JobPosting(
            id=item_id,
            source_type="telegram",
            platform=f"Telegram: {title}",
            text=text,
            url=url,
            author_id=author_id,
            chat=title,
            created_at=message_date or datetime.now(timezone.utc),
            raw={
                "chat_id": chat_id,
                "message_id": message_id,
                "username": username,
                "author_id": author_id,
            },
        )

    async def _maybe_auto_reply(self, event: object, decision: ProcessDecision) -> None:
        if not self.settings.auto_reply:
            return
        if not self._auto_reply_quota_available():
            logger.warning("Auto-reply skipped: hourly quota reached.")
            return

        delay = random.uniform(
            self.settings.auto_reply_delay_min_seconds,
            self.settings.auto_reply_delay_max_seconds,
        )
        logger.info("Auto-reply scheduled in %.1f seconds.", delay)
        await asyncio.sleep(delay)

        target = self.settings.auto_reply_target
        try:
            if target == "chat":
                await event.reply(decision.reply_text)
            else:
                sender = await event.get_sender()
                if not sender or getattr(sender, "bot", False):
                    logger.info("Auto-reply skipped: sender is unavailable or is a bot.")
                    return
                await self.client.send_message(sender, decision.reply_text)

            self._auto_reply_times.append(datetime.now(timezone.utc))
            logger.info("Auto-reply sent. target=%s score=%.1f", target, decision.relevance_score)
        except Exception as exc:
            logger.exception("Auto-reply failed: %s", exc)

    def _auto_reply_quota_available(self) -> bool:
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(hours=1)
        while self._auto_reply_times and self._auto_reply_times[0] < cutoff:
            self._auto_reply_times.popleft()
        return len(self._auto_reply_times) < self.settings.auto_reply_max_per_hour


def _make_telegram_id(chat_id: object, message_id: object, text: str) -> str:
    raw = f"telegram:{chat_id}:{message_id}:{text[:120]}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
