from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from source_catalog import DEFAULT_TELEGRAM_CHATS

logger = logging.getLogger(__name__)
BLOCKED_PLATFORM_MARKERS = ("kwork",)


@dataclass(slots=True)
class PlatformFeed:
    name: str
    url: str


@dataclass(slots=True)
class Settings:
    api_id: int | None
    api_hash: str | None
    bot_token: str | None
    my_chat_id: str | None

    ai_provider: str = "openai"
    ai_enabled: bool = True
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-3-5-haiku-latest"

    telegram_session: str = "freelance_userbot"
    telegram_chats: list[str] = field(default_factory=lambda: DEFAULT_TELEGRAM_CHATS.copy())
    startup_scan_limit: int = 10

    platform_rss_feeds: list[PlatformFeed] = field(default_factory=list)
    platform_search_urls: list[PlatformFeed] = field(default_factory=list)
    poll_interval_seconds: int = 180

    min_keyword_matches: int = 1
    min_relevance_score: float = 7.0
    min_budget_rub: float = 0.0
    max_post_age_hours: float = 24.0
    order_only: bool = True
    prefer_free_reply: bool = True
    direct_reply_only: bool = False
    direct_reply_score_bonus: float = 0.6
    platform_reply_score_penalty: float = 0.8
    source_audit_limit: int = 50
    dead_source_after_hours: float = 72.0

    auto_reply: bool = False
    auto_reply_target: str = "dm"
    auto_reply_min_score: float = 8.0
    auto_reply_delay_min_seconds: int = 20
    auto_reply_delay_max_seconds: int = 90
    auto_reply_max_per_hour: int = 3

    data_dir: Path = Path("data")
    log_level: str = "INFO"

    @property
    def seen_path(self) -> Path:
        return self.data_dir / "seen_jobs.json"

    @property
    def feedback_path(self) -> Path:
        return self.data_dir / "feedback.jsonl"

    @property
    def feedback_offset_path(self) -> Path:
        return self.data_dir / "feedback_offset.txt"

    @property
    def source_audit_path(self) -> Path:
        return self.data_dir / "source_audit.json"

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.api_id and self.api_hash)

    @property
    def notifications_enabled(self) -> bool:
        return bool(self.bot_token and self.my_chat_id)


def load_settings(env_path: str | Path = ".env") -> Settings:
    load_dotenv(env_path)

    data_dir = Path(_get("DATA_DIR", "data"))

    settings = Settings(
        api_id=_get_int("API_ID"),
        api_hash=_get_optional("API_HASH"),
        bot_token=_get_optional("BOT_TOKEN"),
        my_chat_id=_get_optional("MY_CHAT_ID"),
        ai_provider=_get("AI_PROVIDER", "openai").lower(),
        ai_enabled=_get_bool("AI_ENABLED", True),
        openai_api_key=_get_optional("OPENAI_API_KEY"),
        openai_model=_get("OPENAI_MODEL", "gpt-4o-mini"),
        anthropic_api_key=_get_optional("ANTHROPIC_API_KEY"),
        anthropic_model=_get("ANTHROPIC_MODEL", "claude-3-5-haiku-latest"),
        telegram_session=_get("TELEGRAM_SESSION", "freelance_userbot"),
        telegram_chats=_get_list("TELEGRAM_CHATS", DEFAULT_TELEGRAM_CHATS),
        startup_scan_limit=_get_int("STARTUP_SCAN_LIMIT", 10) or 0,
        platform_rss_feeds=_get_platform_feeds("PLATFORM_RSS_FEEDS"),
        platform_search_urls=_get_platform_feeds("PLATFORM_SEARCH_URLS"),
        poll_interval_seconds=_get_int("POLL_INTERVAL_SECONDS", 180) or 180,
        min_keyword_matches=_get_int("MIN_KEYWORD_MATCHES", 1) or 1,
        min_relevance_score=_get_float("MIN_RELEVANCE_SCORE", 7.0),
        min_budget_rub=_get_float("MIN_BUDGET_RUB", 0.0),
        max_post_age_hours=_get_float("MAX_POST_AGE_HOURS", 24.0),
        order_only=_get_bool("ORDER_ONLY", True),
        prefer_free_reply=_get_bool("PREFER_FREE_REPLY", True),
        direct_reply_only=_get_bool("DIRECT_REPLY_ONLY", False),
        direct_reply_score_bonus=_get_float("DIRECT_REPLY_SCORE_BONUS", 0.6),
        platform_reply_score_penalty=_get_float("PLATFORM_REPLY_SCORE_PENALTY", 0.8),
        source_audit_limit=_get_int("SOURCE_AUDIT_LIMIT", 50) or 50,
        dead_source_after_hours=_get_float("DEAD_SOURCE_AFTER_HOURS", 72.0),
        auto_reply=_get_bool("AUTO_REPLY", False),
        auto_reply_target=_get("AUTO_REPLY_TARGET", "dm").lower(),
        auto_reply_min_score=_get_float("AUTO_REPLY_MIN_SCORE", 8.0),
        auto_reply_delay_min_seconds=_get_int("AUTO_REPLY_DELAY_MIN_SECONDS", 20) or 20,
        auto_reply_delay_max_seconds=_get_int("AUTO_REPLY_DELAY_MAX_SECONDS", 90) or 90,
        auto_reply_max_per_hour=_get_int("AUTO_REPLY_MAX_PER_HOUR", 3) or 3,
        data_dir=data_dir,
        log_level=_get("LOG_LEVEL", "INFO").upper(),
    )

    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return settings


def _get(name: str, default: str = "") -> str:
    value = os.getenv(name)
    return value.strip() if value is not None else default


def _get_optional(name: str) -> str | None:
    value = _get(name)
    return value or None


def _get_int(name: str, default: int | None = None) -> int | None:
    value = _get(name)
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _get_float(name: str, default: float) -> float:
    value = _get(name)
    if not value:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _get_bool(name: str, default: bool = False) -> bool:
    value = _get(name)
    if not value:
        return default
    return value.lower() in {"1", "true", "yes", "y", "on"}


def _get_list(name: str, default: list[str]) -> list[str]:
    value = _get(name)
    if not value:
        return default.copy()
    return [item.strip() for item in value.split(",") if item.strip()]


def _get_platform_feeds(name: str) -> list[PlatformFeed]:
    value = _get(name)
    if not value or value == "[]":
        return []

    feeds: list[PlatformFeed] = []

    if value.startswith("["):
        try:
            data = json.loads(value)
            for item in data:
                feed_name = str(item.get("name", "")).strip()
                feed_url = str(item.get("url", "")).strip()
                if feed_name and feed_url:
                    feeds.append(PlatformFeed(name=feed_name, url=feed_url))
            return _filter_blocked_platforms(name, feeds)
        except (json.JSONDecodeError, AttributeError, TypeError):
            return []

    for chunk in value.split(";"):
        if "=" not in chunk:
            continue
        feed_name, feed_url = chunk.split("=", 1)
        feed_name = feed_name.strip()
        feed_url = feed_url.strip()
        if feed_name and feed_url:
            feeds.append(PlatformFeed(name=feed_name, url=feed_url))
    return _filter_blocked_platforms(name, feeds)


def _filter_blocked_platforms(env_name: str, feeds: list[PlatformFeed]) -> list[PlatformFeed]:
    allowed: list[PlatformFeed] = []
    for feed in feeds:
        haystack = f"{feed.name} {feed.url}".casefold()
        if any(marker in haystack for marker in BLOCKED_PLATFORM_MARKERS):
            logger.warning("Platform source skipped from %s because it is blocked: %s", env_name, feed.name)
            continue
        allowed.append(feed)
    return allowed
