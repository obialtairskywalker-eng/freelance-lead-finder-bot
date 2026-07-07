from __future__ import annotations

import argparse
import asyncio

from loader import load_settings
from source_catalog import PLATFORM_PLACEHOLDERS, TELEGRAM_SOURCE_GROUPS

try:
    from telethon import TelegramClient
except ImportError:  # pragma: no cover
    TelegramClient = None


async def main() -> None:
    parser = argparse.ArgumentParser(description="Check configured Telegram and platform sources.")
    parser.add_argument("--telegram-only", action="store_true", help="Check only Telegram sources.")
    args = parser.parse_args()

    settings = load_settings()

    print("Telegram source catalog:")
    for group_name, chats in TELEGRAM_SOURCE_GROUPS.items():
        configured = [chat for chat in chats if chat in settings.telegram_chats]
        print(f"  {group_name}: {len(configured)}/{len(chats)} configured")
        for chat in configured:
            print(f"    {chat}")

    extra_chats = [
        chat
        for chat in settings.telegram_chats
        if all(chat not in group for group in TELEGRAM_SOURCE_GROUPS.values())
    ]
    if extra_chats:
        print("  custom:")
        for chat in extra_chats:
            print(f"    {chat}")

    if TelegramClient is None:
        print("\nTelethon is not installed. Run: pip install -r requirements.txt")
    elif not settings.telegram_enabled:
        print("\nTelegram access check skipped: fill API_ID and API_HASH in .env.")
    else:
        await check_telegram_sources(settings)

    if not args.telegram_only:
        print("\nPlatform sources:")
        if settings.platform_rss_feeds:
            print("  Active RSS/API feeds:")
            for feed in settings.platform_rss_feeds:
                print(f"    OK configured: {feed.name} -> {feed.url}")
        else:
            print("  No active RSS/API feeds configured yet.")

        print("  Built-in platform slots:")
        for name, note in PLATFORM_PLACEHOLDERS.items():
            status = "configured" if any(feed.name == name for feed in settings.platform_rss_feeds) else "waiting for feed URL"
            print(f"    {name}: {status}. {note}")


async def check_telegram_sources(settings) -> None:
    client = TelegramClient(settings.telegram_session, settings.api_id, settings.api_hash)
    print("\nTelegram access check:")
    try:
        async with client:
            me = await client.get_me()
            if getattr(me, "bot", False):
                username = getattr(me, "username", "unknown")
                print(
                    f"  ERR current session is a bot (@{username}). "
                    "Use a fresh TELEGRAM_SESSION and log in with your phone number."
                )
                return

            for chat in settings.telegram_chats:
                try:
                    entity = await client.get_entity(chat)
                    title = getattr(entity, "title", None) or getattr(entity, "username", chat)
                    username = getattr(entity, "username", None)
                    print(f"  OK  {chat} -> {title} (@{username or 'no_username'})")
                except Exception as exc:
                    print(f"  ERR {chat} -> {exc}")
    except EOFError:
        print("  ERR interactive login is required. Run: python login_userbot.py")


if __name__ == "__main__":
    asyncio.run(main())
