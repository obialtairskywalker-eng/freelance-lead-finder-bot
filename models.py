from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(slots=True)
class JobPosting:
    id: str
    source_type: str
    platform: str
    text: str
    url: str | None = None
    author_id: int | None = None
    chat: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class FilterResult:
    accepted: bool
    language: str
    matched_keywords: list[str]
    stop_words: list[str]
    keyword_score: int
    reason: str


@dataclass(slots=True)
class AIAnalysis:
    relevance_score: float
    reason: str
    language: str
    summary: str = ""


@dataclass(slots=True)
class ProcessDecision:
    accepted: bool
    relevance_score: float = 0.0
    reply_text: str | None = None
    reason: str = ""
    auto_reply_allowed: bool = False

