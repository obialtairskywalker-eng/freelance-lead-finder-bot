from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from models import JobPosting


@dataclass(slots=True)
class ReplyAccess:
    level: str
    label: str
    free_likely: bool
    contacts: list[str]
    reason: str

    def to_raw(self) -> dict:
        return asdict(self)


TELEGRAM_USERNAME_RE = re.compile(r"(?<![\w/])@[a-zA-Z][a-zA-Z0-9_]{4,31}")
TME_RE = re.compile(r"https?://t\.me/[a-zA-Z0-9_+/.-]+", re.IGNORECASE)
EMAIL_RE = re.compile(r"(?<![\w.-])[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}(?![\w.-])")
PHONE_RE = re.compile(r"(?:(?:\+7|8|7)[\s\-()]*)?(?:\d[\s\-()]*){10,}")


def detect_reply_access(job: JobPosting) -> ReplyAccess:
    contacts = extract_contacts("\n".join(part for part in [job.text, job.url or ""] if part))
    if contacts:
        return ReplyAccess(
            level="direct",
            label="есть прямой контакт",
            free_likely=True,
            contacts=contacts,
            reason="contact found in post text or url",
        )

    if job.source_type == "telegram":
        if job.author_id:
            return ReplyAccess(
                level="telegram_author",
                label="Telegram: можно пробовать ЛС автору",
                free_likely=True,
                contacts=[],
                reason="telegram post has author id",
            )
        return ReplyAccess(
            level="telegram_post",
            label="Telegram: контакт не найден, но источник бесплатный",
            free_likely=True,
            contacts=[],
            reason="telegram source without explicit contact",
        )

    return ReplyAccess(
        level="platform_gate",
        label="через площадку, возможен платный отклик/премиум",
        free_likely=False,
        contacts=[],
        reason="platform post without direct contacts",
    )


def extract_contacts(text: str) -> list[str]:
    seen: set[str] = set()
    contacts: list[str] = []
    for pattern in [TME_RE, TELEGRAM_USERNAME_RE, EMAIL_RE, PHONE_RE]:
        for match in pattern.finditer(text):
            value = _clean_contact(match.group(0))
            if not value or value.casefold() in seen:
                continue
            seen.add(value.casefold())
            contacts.append(value)
    return contacts[:8]


def _clean_contact(value: str) -> str:
    value = value.strip().rstrip(".,;:)]}")
    if not value:
        return ""
    if "@" in value and not value.startswith("@") and "." not in value.split("@")[-1]:
        return ""
    return value
