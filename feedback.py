from __future__ import annotations

import asyncio
import json
import logging
import ssl
from datetime import datetime, timezone

import aiohttp
import certifi

from loader import Settings

logger = logging.getLogger(__name__)


class FeedbackPoller:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._offset = self._load_offset()

    async def run(self) -> None:
        if not self.settings.notifications_enabled:
            logger.info("Feedback poller skipped: Telegram notifications are disabled.")
            return

        logger.info("Feedback poller started.")
        timeout = aiohttp.ClientTimeout(total=35)
        connector = aiohttp.TCPConnector(ssl=_ssl_context())
        async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
            while True:
                try:
                    await self._poll_once(session)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    logger.warning("Feedback polling failed: %s", exc)
                    await asyncio.sleep(5)

    async def _poll_once(self, session: aiohttp.ClientSession) -> None:
        url = f"https://api.telegram.org/bot{self.settings.bot_token}/getUpdates"
        params = {
            "timeout": 25,
            "allowed_updates": json.dumps(["callback_query"]),
        }
        if self._offset is not None:
            params["offset"] = self._offset

        async with session.get(url, params=params) as response:
            if response.status >= 400:
                logger.warning("Feedback getUpdates failed: %s %s", response.status, await response.text())
                await asyncio.sleep(5)
                return
            payload = await response.json()

        for update in payload.get("result", []):
            self._offset = int(update["update_id"]) + 1
            self._save_offset()
            callback = update.get("callback_query")
            if callback:
                await self._handle_callback(session, callback)

    async def _handle_callback(self, session: aiohttp.ClientSession, callback: dict) -> None:
        data = str(callback.get("data") or "")
        if not data.startswith("fb:"):
            return

        _, action, job_id = (data.split(":", 2) + ["", ""])[:3]
        record = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "job_id": job_id,
            "from_id": callback.get("from", {}).get("id"),
            "from_username": callback.get("from", {}).get("username"),
            "message_id": callback.get("message", {}).get("message_id"),
            "chat_id": callback.get("message", {}).get("chat", {}).get("id"),
        }
        self._append_feedback(record)

        text = {
            "good": "Сохранил: нормальный заказ.",
            "bad": "Сохранил: мусор.",
            "bad_source": "Сохранил: плохой источник.",
        }.get(action, "Сохранил feedback.")
        await self._answer_callback(session, callback.get("id"), text)
        logger.info("Feedback saved: action=%s job_id=%s", action, job_id)

    async def _answer_callback(self, session: aiohttp.ClientSession, callback_id: str | None, text: str) -> None:
        if not callback_id:
            return
        url = f"https://api.telegram.org/bot{self.settings.bot_token}/answerCallbackQuery"
        async with session.post(url, json={"callback_query_id": callback_id, "text": text}) as response:
            if response.status >= 400:
                logger.debug("answerCallbackQuery failed: %s %s", response.status, await response.text())

    def _append_feedback(self, record: dict) -> None:
        self.settings.feedback_path.parent.mkdir(parents=True, exist_ok=True)
        with self.settings.feedback_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _load_offset(self) -> int | None:
        try:
            if self.settings.feedback_offset_path.exists():
                return int(self.settings.feedback_offset_path.read_text(encoding="utf-8").strip())
        except ValueError:
            return None
        return None

    def _save_offset(self) -> None:
        if self._offset is None:
            return
        self.settings.feedback_offset_path.parent.mkdir(parents=True, exist_ok=True)
        self.settings.feedback_offset_path.write_text(str(self._offset), encoding="utf-8")


def _ssl_context() -> ssl.SSLContext:
    return ssl.create_default_context(cafile=certifi.where())

