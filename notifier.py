from __future__ import annotations

import html
import logging
import ssl

import aiohttp
import certifi

from loader import Settings
from models import AIAnalysis, JobPosting

logger = logging.getLogger(__name__)


class TelegramNotifier:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def send_job(self, job: JobPosting, analysis: AIAnalysis, reply_text: str) -> bool:
        if not self.settings.notifications_enabled:
            logger.warning("Notification skipped: BOT_TOKEN or MY_CHAT_ID is empty.")
            return False

        message = self._format_message(job, analysis, reply_text)
        url = f"https://api.telegram.org/bot{self.settings.bot_token}/sendMessage"
        payload = {
            "chat_id": self.settings.my_chat_id,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
            "reply_markup": {
                "inline_keyboard": [
                    [
                        {"text": "👍 норм", "callback_data": f"fb:good:{job.id}"},
                        {"text": "👎 мусор", "callback_data": f"fb:bad:{job.id}"},
                    ],
                    [
                        {"text": "🗑 источник плохой", "callback_data": f"fb:bad_source:{job.id}"},
                    ],
                ]
            },
        }

        try:
            timeout = aiohttp.ClientTimeout(total=20)
            connector = aiohttp.TCPConnector(ssl=_ssl_context())
            async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
                async with session.post(url, json=payload) as response:
                    if response.status >= 400:
                        body = await response.text()
                        logger.error("Telegram notification failed: %s %s", response.status, body)
                        return False
            logger.info("Notification sent for %s: %s", job.platform, job.id)
            return True
        except Exception as exc:
            logger.exception("Telegram notification error: %s", exc)
            return False

    def _format_message(self, job: JobPosting, analysis: AIAnalysis, reply_text: str) -> str:
        task = _truncate(job.text, 2600)
        reply = _truncate(reply_text, 1300)
        link = job.url or "нет ссылки"
        age = _format_age(job.created_at)
        budget = _format_budget(job.raw.get("budget_rub"))
        reply_access = _format_reply_access(job.raw.get("reply_access"))

        return (
            f"🔔 <b>НАЙДЕН ПОДХОДЯЩИЙ ЗАКАЗ!</b> "
            f"(Оценка релевантности: <b>{analysis.relevance_score:.1f}/10</b>)\n\n"
            f"🌐 <b>Платформа:</b> {html.escape(job.platform)}\n"
            f"⏱ <b>Возраст заявки:</b> {html.escape(age)}\n"
            f"{budget}"
            f"{reply_access}"
            f"📝 <b>Задача:</b>\n{html.escape(task)}\n\n"
            f"🤖 <b>Сгенерированный ИИ-отклик:</b>\n"
            f"<pre>{html.escape(reply)}</pre>\n"
            f"🔗 <b>Ссылка на заказ/автора:</b> {html.escape(link)}"
        )


def _truncate(value: str, limit: int) -> str:
    value = value.strip()
    if len(value) <= limit:
        return value
    return value[: limit - 3].rstrip() + "..."


def _ssl_context() -> ssl.SSLContext:
    return ssl.create_default_context(cafile=certifi.where())


def _format_age(created_at) -> str:
    from datetime import datetime, timezone

    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    seconds = max(0, int((datetime.now(timezone.utc) - created_at.astimezone(timezone.utc)).total_seconds()))
    minutes = seconds // 60
    if minutes < 1:
        return "только что"
    if minutes < 60:
        return f"{minutes} мин назад"
    hours = minutes // 60
    return f"{hours} ч {minutes % 60} мин назад"


def _format_budget(value) -> str:
    if value is None:
        return ""
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return ""
    return f"💰 <b>Бюджет:</b> {amount:,.0f} ₽\n".replace(",", " ")


def _format_reply_access(value) -> str:
    if not isinstance(value, dict):
        return ""
    label = str(value.get("label") or "").strip()
    if not label:
        return ""
    contacts = value.get("contacts") or []
    contact_text = ""
    if isinstance(contacts, list) and contacts:
        contact_text = " · " + ", ".join(str(contact) for contact in contacts[:3])
    return f"📬 <b>Отклик:</b> {html.escape(label + contact_text)}\n"
