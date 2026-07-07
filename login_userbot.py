from __future__ import annotations

import asyncio

from loader import load_settings

try:
    from telethon import TelegramClient
except ImportError:  # pragma: no cover
    TelegramClient = None


async def main() -> None:
    settings = load_settings()
    if TelegramClient is None:
        raise SystemExit("Telethon is not installed. Run: pip install -r requirements.txt")
    if not settings.telegram_enabled:
        raise SystemExit("Fill API_ID and API_HASH in .env first.")

    try:
        async with TelegramClient(settings.telegram_session, settings.api_id, settings.api_hash) as client:
            me = await client.get_me()
            if getattr(me, "bot", False):
                username = getattr(me, "username", "unknown")
                raise SystemExit(
                    f"Logged in as bot (@{username}). "
                    "Change TELEGRAM_SESSION to a fresh name and log in with your phone number."
                )

            name = " ".join(
                part
                for part in [getattr(me, "first_name", ""), getattr(me, "last_name", "")]
                if part
            ).strip()
            username = getattr(me, "username", None)
            print(f"Logged in as user: {name or me.id} @{username or 'no_username'}")
            print(f"Session file is ready: {settings.telegram_session}.session")
    except EOFError as exc:
        raise SystemExit(
            "Interactive login is required. Run this command in your own PowerShell window "
            "and enter your phone number, Telegram code, and 2FA password if Telegram asks."
        ) from exc


if __name__ == "__main__":
    asyncio.run(main())

