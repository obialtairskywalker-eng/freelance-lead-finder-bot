from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin
from typing import Awaitable, Callable

import aiohttp
import feedparser
from bs4 import BeautifulSoup

from loader import PlatformFeed, Settings
from models import JobPosting
from source_catalog import PLATFORM_PLACEHOLDERS

logger = logging.getLogger(__name__)

JobCallback = Callable[[JobPosting], Awaitable[object]]


class PlatformAdapter(ABC):
    name: str

    @abstractmethod
    async def fetch(self) -> list[JobPosting]:
        raise NotImplementedError


class RSSFeedAdapter(PlatformAdapter):
    def __init__(self, feed: PlatformFeed) -> None:
        self.name = feed.name
        self.url = feed.url

    async def fetch(self) -> list[JobPosting]:
        logger.info("Polling RSS/API feed: %s -> %s", self.name, self.url)
        timeout = aiohttp.ClientTimeout(total=30)
        headers = {"User-Agent": "FreelanceLeadFinder/1.0"}

        try:
            async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
                async with session.get(self.url) as response:
                    response.raise_for_status()
                    body = await response.text()
        except Exception as exc:
            logger.warning("Feed fetch failed for %s: %s", self.name, exc)
            return []

        parsed = feedparser.parse(body)
        jobs: list[JobPosting] = []
        for entry in parsed.entries:
            title = _entry_value(entry, "title")
            summary = _entry_value(entry, "summary") or _entry_value(entry, "description")
            link = _entry_value(entry, "link")
            text = "\n\n".join(part for part in [title, summary] if part).strip()
            if not text:
                continue

            item_id = _make_id(self.name, _entry_value(entry, "id") or link or text)
            published = _entry_date(entry) or datetime.now(timezone.utc)
            jobs.append(
                JobPosting(
                    id=item_id,
                    source_type="platform",
                    platform=self.name,
                    text=text,
                    url=link or self.url,
                    created_at=published,
                    raw={"feed_url": self.url},
                )
            )

        logger.info("Feed parsed: %s items=%s", self.name, len(jobs))
        return jobs


class SearchPageAdapter(PlatformAdapter):
    def __init__(self, feed: PlatformFeed) -> None:
        self.name = feed.name
        self.url = feed.url

    async def fetch(self) -> list[JobPosting]:
        logger.info("Polling search page: %s -> %s", self.name, self.url)
        timeout = aiohttp.ClientTimeout(total=35)
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; FreelanceLeadFinder/1.0)",
            "Accept-Language": "ru,en;q=0.9",
        }

        try:
            async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
                async with session.get(self.url) as response:
                    response.raise_for_status()
                    body = await response.text(errors="replace")
        except Exception as exc:
            logger.warning("Search page fetch failed for %s: %s", self.name, exc)
            return []

        jobs = _extract_jobs_from_html(self.name, self.url, body)
        logger.info("Search page parsed: %s items=%s", self.name, len(jobs))
        return jobs


class PlaceholderAdapter(PlatformAdapter):
    def __init__(self, name: str, note: str) -> None:
        self.name = name
        self.note = note

    async def fetch(self) -> list[JobPosting]:
        logger.debug("Platform placeholder disabled: %s. %s", self.name, self.note)
        return []


class FreelancePlatformParser:
    def __init__(self, settings: Settings, callback: JobCallback) -> None:
        self.settings = settings
        self.callback = callback
        self.adapters: list[PlatformAdapter] = []
        self._build_adapters(settings.platform_rss_feeds)

    async def run(self) -> None:
        logger.info(
            "Platform parser started: active_feeds=%s active_search_pages=%s poll_interval=%ss",
            len([adapter for adapter in self.adapters if isinstance(adapter, RSSFeedAdapter)]),
            len([adapter for adapter in self.adapters if isinstance(adapter, SearchPageAdapter)]),
            self.settings.poll_interval_seconds,
        )
        while True:
            await self.poll_once()
            await asyncio.sleep(self.settings.poll_interval_seconds)

    async def poll_once(self) -> None:
        for adapter in self.adapters:
            try:
                jobs = await adapter.fetch()
                for job in jobs:
                    await self.callback(job)
            except Exception as exc:
                logger.exception("Adapter failed: %s: %s", adapter.name, exc)

    def _build_adapters(self, feeds: list[PlatformFeed]) -> None:
        configured_names = {feed.name for feed in feeds}
        self.adapters.extend(RSSFeedAdapter(feed) for feed in feeds)
        self.adapters.extend(SearchPageAdapter(feed) for feed in self.settings.platform_search_urls)

        for name, note in PLATFORM_PLACEHOLDERS.items():
            if name not in configured_names:
                self.adapters.append(PlaceholderAdapter(name, note))


def _entry_value(entry: object, key: str) -> str:
    value = ""
    if hasattr(entry, "get"):
        value = entry.get(key, "")
    return str(value or "").strip()


def _entry_date(entry: object) -> datetime | None:
    for key in ["published", "updated", "created"]:
        value = _entry_value(entry, key)
        if not value:
            continue
        try:
            parsed = parsedate_to_datetime(value)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except (TypeError, ValueError):
            continue
    return None


def _extract_jobs_from_html(platform: str, base_url: str, body: str) -> list[JobPosting]:
    host = base_url.casefold()
    if "kwork." in host:
        return _extract_kwork_projects(platform, base_url, body)
    if "fl.ru" in host:
        return _extract_anchor_cards(platform, base_url, body, r"/projects/\d+/", ["b-post"])
    if "freelance.ru" in host:
        return _extract_anchor_cards(platform, base_url, body, r"/task/view/\d+", ["task-card"])
    if "weblancer.net" in host:
        return _extract_anchor_cards(platform, base_url, body, r"/freelance/jobs/[^/]+/", ["cols_table", "row", "job"])

    return _extract_generic_jobs(platform, base_url, body)


def _extract_kwork_projects(platform: str, base_url: str, body: str) -> list[JobPosting]:
    state = _extract_json_after_marker(body, "window.stateData=")
    if not state:
        return []

    wants = state.get("wantsListData", {}).get("wants", [])
    jobs: list[JobPosting] = []
    for want in wants:
        want_id = str(want.get("id") or "").strip()
        title = _clean_text(str(want.get("name") or ""))
        description = _clean_text(str(want.get("description") or ""))
        price = str(want.get("priceLimit") or want.get("possiblePriceLimit") or "").strip()
        if not want_id or not title:
            continue

        url = f"https://kwork.ru/projects/{want_id}"
        text = "\n".join(part for part in [title, description, f"Бюджет: {price}" if price else ""] if part)
        created_at = _parse_datetime(str(want.get("date_create") or want.get("date_active") or ""))
        jobs.append(
            JobPosting(
                id=_make_id(platform, url),
                source_type="platform",
                platform=platform,
                text=text[:2500],
                url=url,
                created_at=created_at or datetime.now(timezone.utc),
                raw={"search_url": base_url, "platform_parser": "kwork_state"},
            )
        )
    return jobs


def _extract_anchor_cards(
    platform: str,
    base_url: str,
    body: str,
    href_pattern: str,
    card_class_tokens: list[str],
) -> list[JobPosting]:
    soup = BeautifulSoup(body, "html.parser")
    candidates: dict[str, JobPosting] = {}
    pattern = re.compile(href_pattern)

    for anchor in soup.find_all("a", href=True):
        href = str(anchor.get("href") or "").strip()
        title = _clean_text(anchor.get_text(" ", strip=True))
        if not href or not title or len(title) < 12 or not pattern.search(href):
            continue

        url = urljoin(base_url, href)
        container = _best_card_container(anchor, card_class_tokens)
        text = _clean_text(container.get_text(" ", strip=True) if container else title)
        if len(text) < len(title):
            text = title
        text = text[:2500]

        item_id = _make_id(platform, url)
        candidates[item_id] = JobPosting(
            id=item_id,
            source_type="platform",
            platform=platform,
            text=text,
            url=url,
            created_at=_parse_relative_datetime(text) or datetime.now(timezone.utc),
            raw={
                "search_url": base_url,
                "platform_parser": "html_card",
            },
        )

    return list(candidates.values())[:30]


def _extract_generic_jobs(platform: str, base_url: str, body: str) -> list[JobPosting]:
    soup = BeautifulSoup(body, "html.parser")
    candidates: dict[str, JobPosting] = {}

    for anchor in soup.find_all("a", href=True):
        href = str(anchor.get("href") or "").strip()
        title = _clean_text(anchor.get_text(" ", strip=True))
        if not href or not title or len(title) < 12:
            continue

        url = urljoin(base_url, href)
        if not _looks_like_project_link(url, title):
            continue

        container = _best_container(anchor)
        text = _clean_text(container.get_text(" ", strip=True) if container else title)
        if len(text) < len(title):
            text = title

        item_id = _make_id(platform, url)
        candidates[item_id] = JobPosting(
            id=item_id,
            source_type="platform",
            platform=platform,
            text=text[:2500],
            url=url,
            created_at=_parse_relative_datetime(text) or datetime.now(timezone.utc),
            raw={"search_url": base_url, "platform_parser": "generic_html"},
        )

    return list(candidates.values())[:30]


def _looks_like_project_link(url: str, title: str) -> bool:
    lowered = f"{url} {title}".casefold()
    if any(token in lowered for token in ["/projects/", "/project/", "/tasks/", "/task/", "/jobs/"]):
        return True
    return bool(re.search(r"(заказ|проект|task|project|job)", lowered))


def _best_container(anchor) -> object:
    for parent in anchor.parents:
        name = getattr(parent, "name", "")
        classes = " ".join(parent.get("class", [])) if hasattr(parent, "get") else ""
        text = parent.get_text(" ", strip=True) if hasattr(parent, "get_text") else ""
        if name in {"article", "li"} and len(text) > 80:
            return parent
        if any(token in classes.lower() for token in ["card", "project", "task", "job", "item"]) and len(text) > 80:
            return parent
        if len(text) > 500:
            return parent
    return anchor


def _best_card_container(anchor, class_tokens: list[str]) -> object:
    wanted = [token.lower() for token in class_tokens]
    for parent in anchor.parents:
        classes = " ".join(parent.get("class", [])) if hasattr(parent, "get") else ""
        text = parent.get_text(" ", strip=True) if hasattr(parent, "get_text") else ""
        class_text = classes.lower()
        if any(token in class_text for token in wanted) and len(text) > 80:
            return parent
        if len(text) > 1200:
            break
    return _best_container(anchor)


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _extract_json_after_marker(body: str, marker: str) -> dict | None:
    start = body.find(marker)
    if start == -1:
        return None

    index = start + len(marker)
    depth = 0
    in_string = False
    escaped = False
    for pos in range(index, len(body)):
        char = body[pos]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                import json

                return json.loads(body[index : pos + 1])
    return None


def _parse_datetime(value: str) -> datetime | None:
    value = value.strip()
    if not value:
        return None
    for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S%z"]:
        try:
            parsed = datetime.strptime(value, fmt)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except ValueError:
            continue
    return None


def _parse_relative_datetime(text: str) -> datetime | None:
    now = datetime.now(timezone.utc)
    lowered = text.casefold()

    match = re.search(r"(\d+)\s*(?:час|часа|часов|hour|hours)", lowered)
    if match and "назад" in lowered:
        from datetime import timedelta

        return now - timedelta(hours=int(match.group(1)))

    match = re.search(r"(\d+)\s*(?:мин|минут|minute|minutes)", lowered)
    if match and "назад" in lowered:
        from datetime import timedelta

        return now - timedelta(minutes=int(match.group(1)))

    match = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", lowered)
    if match:
        day, month, year = map(int, match.groups())
        return datetime(year, month, day, tzinfo=timezone.utc)

    return None


def _make_id(platform: str, value: str) -> str:
    digest = hashlib.sha256(f"{platform}:{value}".encode("utf-8")).hexdigest()
    return digest[:24]
