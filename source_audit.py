from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timezone

from filters import keyword_filter
from loader import load_settings

try:
    from telethon import TelegramClient
except ImportError:  # pragma: no cover
    TelegramClient = None


async def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    settings = load_settings()
    if TelegramClient is None:
        raise SystemExit("Telethon is not installed. Run: pip install -r requirements.txt")
    if not settings.telegram_enabled:
        raise SystemExit("Fill API_ID and API_HASH in .env first.")

    report = []
    now = datetime.now(timezone.utc)

    async with TelegramClient(settings.telegram_session, settings.api_id, settings.api_hash) as client:
        for chat_name in settings.telegram_chats:
            item = await audit_chat(client, chat_name, settings, now)
            report.append(item)
            print_summary(item)

    settings.source_audit_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nSaved: {settings.source_audit_path}")


async def audit_chat(client, chat_name: str, settings, now: datetime) -> dict:
    try:
        entity = await client.get_entity(chat_name)
        title = getattr(entity, "title", None) or getattr(entity, "username", chat_name)
        messages = await client.get_messages(entity, limit=settings.source_audit_limit)
    except Exception as exc:
        return {
            "chat": chat_name,
            "title": chat_name,
            "status": "error",
            "error": str(exc),
        }

    latest_at = None
    fresh_24h = 0
    fresh_72h = 0
    relevant_24h = 0
    scanned = 0

    for message in messages:
        text = getattr(message, "raw_text", "") or ""
        date = getattr(message, "date", None)
        if not text.strip() or not date:
            continue

        scanned += 1
        date = date.astimezone(timezone.utc)
        latest_at = max(latest_at, date) if latest_at else date
        age_hours = (now - date).total_seconds() / 3600

        if age_hours <= 24:
            fresh_24h += 1
            result = keyword_filter(text, order_only=settings.order_only)
            if result.accepted:
                relevant_24h += 1
        if age_hours <= 72:
            fresh_72h += 1

    latest_age_hours = None
    if latest_at:
        latest_age_hours = (now - latest_at).total_seconds() / 3600

    if latest_age_hours is None:
        status = "empty"
    elif latest_age_hours > settings.dead_source_after_hours:
        status = "dead"
    elif relevant_24h == 0:
        status = "alive_no_relevant_orders"
    else:
        status = "alive_relevant"

    return {
        "chat": chat_name,
        "title": title,
        "status": status,
        "latest_at": latest_at.isoformat() if latest_at else None,
        "latest_age_hours": round(latest_age_hours, 2) if latest_age_hours is not None else None,
        "fresh_24h": fresh_24h,
        "fresh_72h": fresh_72h,
        "relevant_24h": relevant_24h,
        "scanned": scanned,
    }


def print_summary(item: dict) -> None:
    if item["status"] == "error":
        print(f"ERR  {item['chat']}: {item['error']}")
        return

    print(
        f"{item['status']:24} {item['chat']:24} "
        f"age={item['latest_age_hours']}h fresh24={item['fresh_24h']} "
        f"relevant24={item['relevant_24h']} title={item['title']}"
    )


if __name__ == "__main__":
    asyncio.run(main())

