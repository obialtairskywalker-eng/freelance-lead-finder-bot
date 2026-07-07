from __future__ import annotations

import asyncio
import logging
import sys

from ai_handler import AIHandler
from feedback import FeedbackPoller
from freelance_parser import FreelancePlatformParser
from loader import Settings, load_settings
from notifier import TelegramNotifier
from pipeline import JobProcessor
from storage import SeenStore
from telegram_userbot import TelegramUserbotMonitor


def setup_logging(settings: Settings) -> None:
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


async def main() -> None:
    settings = load_settings()
    setup_logging(settings)

    logger = logging.getLogger("main")
    logger.info("Freelance lead finder is starting.")
    logger.info("Auto-reply: %s", "ON" if settings.auto_reply else "OFF")

    ai_handler = AIHandler(settings)
    notifier = TelegramNotifier(settings)
    seen_store = SeenStore(settings.seen_path)
    processor = JobProcessor(settings, ai_handler, notifier, seen_store)

    tasks: list[asyncio.Task[None]] = []

    if settings.telegram_enabled:
        telegram_monitor = TelegramUserbotMonitor(settings, processor.process)
        tasks.append(asyncio.create_task(telegram_monitor.run(), name="telegram-userbot"))
    else:
        logger.warning("Telegram userbot source is disabled. Fill API_ID and API_HASH to enable it.")

    if settings.platform_rss_feeds or settings.platform_search_urls:
        platform_parser = FreelancePlatformParser(settings, processor.process)
        tasks.append(asyncio.create_task(platform_parser.run(), name="platform-parser"))
    else:
        logger.info("Platform parser skipped: PLATFORM_RSS_FEEDS and PLATFORM_SEARCH_URLS are empty.")

    if settings.notifications_enabled:
        feedback_poller = FeedbackPoller(settings)
        tasks.append(asyncio.create_task(feedback_poller.run(), name="feedback-poller"))

    if not tasks:
        logger.warning("No active sources. Enable Telegram credentials or add PLATFORM_RSS_FEEDS.")
        return

    try:
        await asyncio.gather(*tasks)
    except asyncio.CancelledError:
        logger.info("Shutdown requested.")
        raise


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopped by user.", file=sys.stderr)
