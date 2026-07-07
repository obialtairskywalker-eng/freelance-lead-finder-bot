from __future__ import annotations

import logging
import re
from dataclasses import replace
from datetime import datetime, timezone

from ai_handler import AIHandler
from filters import keyword_filter
from loader import Settings
from models import AIAnalysis, JobPosting, ProcessDecision
from notifier import TelegramNotifier
from reply_access import detect_reply_access
from storage import SeenStore

logger = logging.getLogger(__name__)


class JobProcessor:
    def __init__(
        self,
        settings: Settings,
        ai_handler: AIHandler,
        notifier: TelegramNotifier,
        seen_store: SeenStore,
    ) -> None:
        self.settings = settings
        self.ai_handler = ai_handler
        self.notifier = notifier
        self.seen_store = seen_store

    async def process(self, job: JobPosting) -> ProcessDecision:
        age_hours = _age_hours(job.created_at)
        if age_hours > self.settings.max_post_age_hours:
            logger.info(
                "Rejected by freshness: platform=%s id=%s age=%.1fh max=%.1fh",
                job.platform,
                job.id,
                age_hours,
                self.settings.max_post_age_hours,
            )
            return ProcessDecision(accepted=False, reason=f"too old: {age_hours:.1f}h")

        budget = _extract_budget_rub(job.text)
        if budget is not None:
            job.raw["budget_rub"] = budget
        if budget is not None and budget < self.settings.min_budget_rub:
            logger.info(
                "Rejected by budget: platform=%s id=%s budget=%.0f min=%.0f",
                job.platform,
                job.id,
                budget,
                self.settings.min_budget_rub,
            )
            return ProcessDecision(accepted=False, reason=f"budget too low: {budget:.0f} rub")

        reply_access = detect_reply_access(job)
        job.raw["reply_access"] = reply_access.to_raw()
        if self.settings.direct_reply_only and not reply_access.free_likely:
            logger.info(
                "Rejected by reply access: platform=%s id=%s access=%s",
                job.platform,
                job.id,
                reply_access.level,
            )
            return ProcessDecision(accepted=False, reason=f"reply access: {reply_access.label}")

        if await self.seen_store.contains(job.id):
            logger.debug("Duplicate skipped: %s %s", job.platform, job.id)
            return ProcessDecision(accepted=False, reason="duplicate")

        await self.seen_store.add(job.id)

        filter_result = keyword_filter(
            job.text,
            min_matches=self.settings.min_keyword_matches,
            order_only=self.settings.order_only,
        )
        if not filter_result.accepted:
            logger.info(
                "Rejected by keywords: platform=%s id=%s reason=%s",
                job.platform,
                job.id,
                filter_result.reason,
            )
            return ProcessDecision(accepted=False, reason=filter_result.reason)

        logger.info(
            "Keyword match: platform=%s id=%s lang=%s keywords=%s",
            job.platform,
            job.id,
            filter_result.language,
            ", ".join(filter_result.matched_keywords),
        )

        analysis = await self.ai_handler.score_job(job.text, filter_result)
        analysis = _adjust_score_for_reply_access(analysis, reply_access.free_likely, self.settings)
        if analysis.relevance_score < self.settings.min_relevance_score:
            logger.info(
                "Rejected by score: platform=%s id=%s score=%.1f reason=%s",
                job.platform,
                job.id,
                analysis.relevance_score,
                analysis.reason,
            )
            return ProcessDecision(
                accepted=False,
                relevance_score=analysis.relevance_score,
                reason=analysis.reason,
            )

        reply_text = await self.ai_handler.generate_reply(job.text, analysis)
        notified = await self.notifier.send_job(job, analysis, reply_text)
        auto_reply_allowed = (
            job.source_type == "telegram"
            and self.settings.auto_reply
            and analysis.relevance_score >= self.settings.auto_reply_min_score
        )

        logger.info(
            "Accepted: platform=%s id=%s score=%.1f notified=%s auto_reply_allowed=%s",
            job.platform,
            job.id,
            analysis.relevance_score,
            notified,
            auto_reply_allowed,
        )

        return ProcessDecision(
            accepted=True,
            relevance_score=analysis.relevance_score,
            reply_text=reply_text,
            reason=analysis.reason,
            auto_reply_allowed=auto_reply_allowed,
        )


def _adjust_score_for_reply_access(analysis: AIAnalysis, free_likely: bool, settings: Settings) -> AIAnalysis:
    if not settings.prefer_free_reply:
        return analysis

    delta = settings.direct_reply_score_bonus if free_likely else -settings.platform_reply_score_penalty
    if not delta:
        return analysis

    score = round(max(0.0, min(10.0, analysis.relevance_score + delta)), 1)
    if score == analysis.relevance_score:
        return analysis

    direction = "bonus for direct/free reply" if delta > 0 else "penalty for platform-gated reply"
    return replace(
        analysis,
        relevance_score=score,
        reason=f"{analysis.reason}; {direction}",
    )


def _age_hours(created_at: datetime) -> float:
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - created_at.astimezone(timezone.utc)).total_seconds() / 3600


def _extract_budget_rub(text: str) -> float | None:
    normalized = text.replace("\xa0", " ")
    patterns = [
        r"(?:бюджет|гонорар|оплата|цена|стоимость)\D{0,30}(\d[\d\s]*(?:[.,]\d{1,2})?)",
        r"(?:бюджет|гонорар|оплата|цена|стоимость)\D{0,30}(\d[\d\s]{2,})\s*(?:₽|руб|р\b)",
        r"(\d[\d\s]{2,})\s*(?:₽|руб\.?|р\b)\s*(?:за\s+проект|заказ|проект)?",
    ]
    values: list[float] = []
    for pattern in patterns:
        for match in re.finditer(pattern, normalized, flags=re.IGNORECASE):
            raw_value = match.group(1).replace(",", ".")
            raw = re.sub(r"[^\d.]", "", raw_value)
            if not raw:
                continue
            value = float(raw)
            if value >= 100:
                values.append(value)
    return max(values) if values else None
