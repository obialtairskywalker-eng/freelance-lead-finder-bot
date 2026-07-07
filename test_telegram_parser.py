from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from datetime import datetime, timezone
from textwrap import shorten

from filters import heuristic_relevance_score, keyword_filter
from loader import Settings, load_settings

try:
    from telethon import TelegramClient
except ImportError:  # pragma: no cover
    TelegramClient = None


def setup_logging(settings: Settings) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


async def main() -> None:
    parser = argparse.ArgumentParser(description="Dry-run Telegram parser without AI/API replies.")
    parser.add_argument("--limit", type=int, default=5, help="Messages to scan per source.")
    parser.add_argument("--show-rejected", action="store_true", help="Print rejected messages too.")
    args = parser.parse_args()

    settings = load_settings()
    setup_logging(settings)

    if TelegramClient is None:
        raise SystemExit("Telethon is not installed. Run: pip install -r requirements.txt")
    if not settings.telegram_enabled:
        raise SystemExit("Fill API_ID and API_HASH in .env before testing Telegram parsing.")

    client = TelegramClient(settings.telegram_session, settings.api_id, settings.api_hash)

    accepted_total = 0
    scanned_total = 0

    try:
        async with client:
            me = await client.get_me()
            if getattr(me, "bot", False):
                username = getattr(me, "username", "unknown")
                raise SystemExit(
                    f"Current Telethon session is a bot (@{username}). "
                    "For parsing, set TELEGRAM_SESSION to a fresh name and log in with your phone number, not BotFather token."
                )

            print("Telegram session is ready. Scanning configured sources...\n")

            for chat_name in settings.telegram_chats:
                try:
                    entity = await client.get_entity(chat_name)
                    title = getattr(entity, "title", None) or getattr(entity, "username", chat_name)
                    username = getattr(entity, "username", None)
                    print(f"== {title} ({chat_name}) ==")

                    scanned = 0
                    accepted = 0
                    async for message in client.iter_messages(entity, limit=args.limit):
                        text = getattr(message, "raw_text", "") or ""
                        if not text.strip():
                            continue

                        scanned += 1
                        scanned_total += 1
                        message_date = getattr(message, "date", None)
                        age_hours = _age_hours(message_date)
                        if age_hours > settings.max_post_age_hours:
                            if args.show_rejected:
                                print(f"  skip #{message.id}: too old ({age_hours:.1f}h)")
                            continue

                        result = keyword_filter(
                            text,
                            settings.min_keyword_matches,
                            order_only=settings.order_only,
                        )

                        if not result.accepted:
                            if args.show_rejected:
                                print(f"  skip #{message.id}: {result.reason}")
                            continue

                        score = heuristic_relevance_score(result)
                        accepted += 1
                        accepted_total += 1
                        url = f"https://t.me/{username}/{message.id}" if username else "private/no-public-link"
                        preview = shorten(text.replace("\n", " "), width=180, placeholder="...")
                        print(
                            f"  hit #{message.id} age={age_hours:.1f}h score={score}/10 lang={result.language} "
                            f"keywords={', '.join(result.matched_keywords)}"
                        )
                        print(f"    {preview}")
                        print(f"    {url}")

                    print(f"  scanned={scanned} accepted={accepted}\n")
                except Exception as exc:
                    print(f"  ERROR {chat_name}: {exc}\n")
    except EOFError as exc:
        raise SystemExit("Interactive login is required. Run: python login_userbot.py") from exc

    print(f"Done. scanned={scanned_total} accepted={accepted_total}")


def _age_hours(value: datetime | None) -> float:
    if value is None:
        return 0.0
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - value.astimezone(timezone.utc)).total_seconds() / 3600


if __name__ == "__main__":
    asyncio.run(main())
