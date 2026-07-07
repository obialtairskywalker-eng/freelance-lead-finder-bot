from __future__ import annotations

import json
import logging
from textwrap import shorten

from filters import heuristic_relevance_score
from loader import Settings
from models import AIAnalysis, FilterResult

logger = logging.getLogger(__name__)


class AIHandler:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.provider = settings.ai_provider.lower()
        self.openai_client = None
        self.anthropic_client = None

        if not settings.ai_enabled or self.provider == "disabled":
            logger.info("AI is disabled; using heuristic scoring and fallback replies.")
            return

        if self.provider == "openai" and settings.openai_api_key:
            from openai import AsyncOpenAI

            self.openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
            logger.info("AI provider initialized: OpenAI")
        elif self.provider == "anthropic" and settings.anthropic_api_key:
            from anthropic import AsyncAnthropic

            self.anthropic_client = AsyncAnthropic(api_key=settings.anthropic_api_key)
            logger.info("AI provider initialized: Anthropic")
        else:
            logger.warning("AI credentials are missing; fallback mode is active.")

    async def score_job(self, text: str, filter_result: FilterResult) -> AIAnalysis:
        fallback_score = heuristic_relevance_score(filter_result)

        if not self._has_live_client:
            return AIAnalysis(
                relevance_score=fallback_score,
                reason="heuristic score because AI client is unavailable",
                language=filter_result.language,
                summary=shorten(text.replace("\n", " "), width=180, placeholder="..."),
            )

        system = (
            "You are an expert freelance lead evaluator. Return only strict JSON with "
            "keys: relevance_score (0-10 number), reason (short string), language "
            "(ru|kz|en), summary (short string). Score only projects related to web "
            "development, scripts, Telegram bots, web apps, backend, automation."
        )
        user = (
            "Evaluate this freelance post for a Python/web/Telegram-bot freelancer.\n\n"
            f"Detected language: {filter_result.language}\n"
            f"Keyword matches: {', '.join(filter_result.matched_keywords)}\n\n"
            f"Post:\n{text}"
        )

        try:
            content = await self._complete(system=system, user=user, temperature=0.1, max_tokens=500)
            data = _parse_json(content)
            return AIAnalysis(
                relevance_score=float(data.get("relevance_score", fallback_score)),
                reason=str(data.get("reason", "AI score")),
                language=str(data.get("language", filter_result.language)).lower(),
                summary=str(data.get("summary", "")),
            )
        except Exception as exc:
            logger.exception("AI scoring failed: %s", exc)
            return AIAnalysis(
                relevance_score=fallback_score,
                reason=f"AI failed; fallback score used: {exc}",
                language=filter_result.language,
                summary=shorten(text.replace("\n", " "), width=180, placeholder="..."),
            )

    async def generate_reply(self, text: str, analysis: AIAnalysis) -> str:
        if not self._has_live_client:
            return self._fallback_reply(analysis.language, text)

        system = (
            "Ты — профессиональный фрилансер-вайбкодер. Проанализируй ТЗ клиента. "
            "Напиши короткий, цепляющий и персонализированный отклик на языке заказчика "
            "(Русский, Казахский или Английский). Отклик должен: сразу показывать "
            "понимание боли клиента без банального 'Здравствуйте, я готов'; предложить "
            "верхнеуровневый стек или логику решения: для сайтов и лендингов можно "
            "предлагать Tilda, Webflow, WordPress, HTML/CSS, адаптив, Figma-to-HTML "
            "и AI-assisted сборку; для ботов и автоматизации — Python, FastAPI, "
            "Telethon, Aiogram; содержать CTA: предложить обсудить детали в ЛС, составить PRD "
            "или показать похожие кейсы; быть лаконичным, до 4-5 предложений, без воды."
        )
        user = f"[ТЕКСТ_ВАКАНСИИ]\n{text}\n\nDetected language: {analysis.language}"

        try:
            return (await self._complete(system=system, user=user, temperature=0.7, max_tokens=700)).strip()
        except Exception as exc:
            logger.exception("AI reply generation failed: %s", exc)
            return self._fallback_reply(analysis.language, text)

    @property
    def _has_live_client(self) -> bool:
        return bool(self.openai_client or self.anthropic_client)

    async def _complete(self, system: str, user: str, temperature: float, max_tokens: int) -> str:
        if self.openai_client:
            response = await self.openai_client.chat.completions.create(
                model=self.settings.openai_model,
                temperature=temperature,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            return response.choices[0].message.content or ""

        if self.anthropic_client:
            response = await self.anthropic_client.messages.create(
                model=self.settings.anthropic_model,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
            chunks = []
            for block in response.content:
                text = getattr(block, "text", None)
                if text:
                    chunks.append(text)
            return "\n".join(chunks)

        raise RuntimeError("No AI client is initialized.")

    def _fallback_reply(self, language: str, text: str) -> str:
        snippet = shorten(text.replace("\n", " "), width=120, placeholder="...")
        if _looks_like_simple_web_job(text):
            if language == "en":
                return (
                    "I see you need a quick, clean web result without turning it into a long development cycle. "
                    "I can assemble it with Tilda/Webflow/WordPress or lightweight HTML/CSS, adapt it for mobile, and use AI tooling to move fast. "
                    f"Based on your brief ({snippet}), I can outline the structure and first version quickly. "
                    "DM me and I will suggest the simplest implementation path, timeline, and price."
                )
            return (
                "Вижу задачу: нужен аккуратный сайт/лендинг без затяжной разработки и лишней сложности. "
                "Могу быстро собрать на Tilda/Webflow/WordPress или чистом HTML/CSS, адаптировать под мобильные и ускорить сборку через AI-инструменты. "
                f"По вашему описанию ({snippet}) предложу простую структуру и первый вариант реализации. "
                "Напишите в ЛС, уточним детали, сроки и стоимость."
            )
        if language == "kz":
            return (
                "Мәселені түсіндім: сізге тез әрі тұрақты техникалық шешім керек. "
                "Python, FastAPI және Telegram/Aiogram арқылы архитектурасын жинап, "
                "қажет болса интеграциялар мен автоматтандыруды қосамын. "
                "Маған ЛС-қа жазыңыз, қысқа PRD жасап, мерзімі мен бағасын нақтылайық."
            )
        if language == "en":
            return (
                "I see the core need: you want a reliable solution without dragging the project out. "
                "I can build it with Python, FastAPI, and Telegram/Aiogram or automation tooling where needed. "
                f"Based on your brief ({snippet}), I can outline the flow and edge cases quickly. "
                "DM me and I will turn it into a short PRD with timeline and next steps."
            )
        return (
            "Похоже, вам нужно не просто 'написать код', а быстро получить рабочий и устойчивый результат. "
            "Я бы собрал решение на Python с FastAPI/Telethon/Aiogram, отдельно продумав сценарии, хранение данных и интеграции. "
            f"По вашему описанию ({snippet}) могу сразу разложить задачу на этапы. "
            "Напишите в ЛС, подготовлю короткий PRD и оценку по срокам."
        )


def _looks_like_simple_web_job(text: str) -> bool:
    lowered = text.casefold()
    terms = [
        "landing",
        "лендинг",
        "верстка",
        "вёрстка",
        "адаптив",
        "веб-дизайн",
        "web design",
        "интернет-магазин",
        "мини-сайт",
        "сайт-визитка",
        "tilda",
        "тильда",
        "webflow",
        "wordpress",
        "figma",
        "html",
        "css",
    ]
    return any(term in lowered for term in terms)


def _parse_json(content: str) -> dict:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(content[start : end + 1])
        raise
