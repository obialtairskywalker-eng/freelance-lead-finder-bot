from __future__ import annotations

import asyncio

from loader import load_settings
from models import AIAnalysis, JobPosting
from notifier import TelegramNotifier
from reply_access import detect_reply_access


async def main() -> None:
    settings = load_settings()
    notifier = TelegramNotifier(settings)
    job = JobPosting(
        id="manual-test-notification",
        source_type="test",
        platform="Тест системы",
        text="Это тестовое уведомление. Если ты его видишь, BOT_TOKEN и MY_CHAT_ID настроены правильно.",
        url="https://t.me/",
    )
    job.raw["reply_access"] = detect_reply_access(job).to_raw()
    analysis = AIAnalysis(
        relevance_score=10.0,
        reason="manual test",
        language="ru",
        summary="manual test",
    )
    ok = await notifier.send_job(
        job,
        analysis,
        "Тестовый отклик: бот умеет отправлять уведомления. Теперь можно запускать парсинг Telegram.",
    )
    print("SENT" if ok else "FAILED")


if __name__ == "__main__":
    asyncio.run(main())
