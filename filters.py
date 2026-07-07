from __future__ import annotations

import re
from collections import Counter

from models import FilterResult


KEYWORDS_BY_LANG: dict[str, list[str]] = {
    "ru": [
        "python",
        "django",
        "fastapi",
        "flask",
        "aiogram",
        "telethon",
        "pyrogram",
        "backend",
        "fullstack",
        "api",
        "парсер",
        "парсинг",
        "скрипт",
        "бот",
        "телеграм бот",
        "telegram bot",
        "mini app",
        "web app",
        "landing page",
        "лендинг",
        "верстка",
        "вёрстка",
        "адаптивная верстка",
        "адаптивная вёрстка",
        "адаптация сайта",
        "мобильная версия",
        "мобильные устройства",
        "веб-дизайн",
        "web design",
        "интернет-магазин",
        "мини-сайт",
        "сайт-визитка",
        "создание сайтов",
        "tilda",
        "webflow",
        "wordpress",
        "figma",
        "figma to html",
        "html",
        "css",
        "cursor",
        "v0",
        "веб-приложение",
        "сайт",
        "интеграция",
        "автоматизация",
        "разработчик",
        "программист",
    ],
    "kz": [
        "python",
        "django",
        "fastapi",
        "api",
        "бот",
        "telegram bot",
        "сайт жасау",
        "әзірлеуші",
        "бағдарламашы",
        "автоматтандыру",
        "парсинг",
        "скрипт",
    ],
    "en": [
        "python",
        "django",
        "fastapi",
        "flask",
        "aiogram",
        "telethon",
        "backend",
        "fullstack",
        "api",
        "parser",
        "scraper",
        "script",
        "telegram bot",
        "bot development",
        "mini app",
        "web app",
        "landing page",
        "responsive layout",
        "responsive design",
        "web design",
        "figma to html",
        "html",
        "css",
        "wordpress",
        "webflow",
        "tilda",
        "landing",
        "ecommerce",
        "online store",
        "no-code",
        "nocode",
        "ai website",
        "automation",
        "developer",
        "programmer",
    ],
}

PROJECT_INTENT_WORDS = [
    "нужно",
    "нужен",
    "нужна",
    "требуется",
    "ищу",
    "ищем",
    "надо",
    "задача",
    "тз",
    "разработать",
    "создать",
    "сделать",
    "написать",
    "доработать",
    "исправить",
    "починить",
    "подключить",
    "интегрировать",
    "автоматизировать",
    "спарсить",
    "реализовать",
    "looking for",
    "need",
    "hiring",
    "build",
    "create",
    "develop",
    "fix",
    "integrate",
    "automate",
    "scrape",
    "implement",
    "жасау",
    "керек",
    "іздейміз",
]

TARGET_TECH_TERMS = [
    "python",
    "django",
    "fastapi",
    "flask",
    "aiogram",
    "telethon",
    "pyrogram",
    "backend",
    "fullstack",
    "api",
    "парсер",
    "парсинг",
    "скрипт",
    "телеграм бот",
    "телеграм-бот",
    "telegram bot",
    "бот для",
    "бот на",
    "бот под",
    "создать бота",
    "разработать бота",
    "написать бота",
    "доработать бота",
    "mini app",
    "web app",
    "landing page",
    "лендинг",
    "лендинга",
    "верстка",
    "вёрстка",
    "адаптивная верстка",
    "адаптивная вёрстка",
    "адаптация сайта",
    "адаптировать сайт",
    "мобильная версия",
    "мобильные устройства",
    "веб-дизайн",
    "web design",
    "интернет-магазин",
    "интернет магазина",
    "мини-сайт",
    "мини сайт",
    "сайт-визитка",
    "сайт визитка",
    "создание сайтов",
    "сделать сайт",
    "создать сайт",
    "сайт под ключ",
    "tilda",
    "тильда",
    "webflow",
    "wordpress",
    "вордпресс",
    "figma to html",
    "фигма в html",
    "html",
    "css",
    "responsive layout",
    "responsive design",
    "landing",
    "ecommerce",
    "online store",
    "no-code",
    "nocode",
    "ai website",
    "cursor",
    "v0",
    "веб-приложение",
    "автоматизация",
    "automation",
    "scraper",
    "parser",
    "script",
    "bot development",
]

SOFT_TECH_TERMS = [
    "бот",
    "сайт",
    "лендинг",
    "верстка",
    "вёрстка",
    "веб-дизайн",
    "интернет-магазин",
    "мини-сайт",
    "сайт-визитка",
    "разработчик",
    "программист",
    "developer",
    "programmer",
    "интеграция",
    "әзірлеуші",
    "бағдарламашы",
]

BROAD_TECH_TERMS = [
    "backend",
    "fullstack",
    "developer",
    "programmer",
    "разработчик",
    "программист",
    "әзірлеуші",
    "бағдарламашы",
]

HARD_STOP_WORDS = [
    "курсы",
    "обучение",
    "подпишись",
    "сабақ",
    "дизайн только",
    "копирайтер",
    "контент-менеджер",
    "чистки фильтров",
    "чистка фильтров",
    "course",
    "training",
    "subscribe",
    "резюме",
    "#резюме",
    "ищу работу",
    "for hire",
    "мы создаем",
    "мы создаём",
    "ищете разработчика",
    "ищете fullstack",
    "делаю telegram",
    "делаю телеграм",
    "мой подход",
    "портфолио",
    "закажите",
    "наши услуги",
    "not freelance",
    "не freelance",
    "не фриланс",
    "поиск клиентов",
    "писать потенциальным",
    "по готовому скрипту",
    "по скрипту",
    "скрипты продаж",
    "ассистент технического специалиста",
]

NON_TECH_CATEGORY_WORDS = [
    "отдел продаж",
    "холодные продажи",
    "активные продажи",
    "прямые продажи",
    "b2b продажи",
    "менеджер по продажам",
    "sales manager",
    "стажер в отдел продаж",
    "стажёр в отдел продаж",
    "закупщик",
    "закупки рекламы",
    "закупка рекламы",
    "площадки для размещения рекламы",
    "рекламный бюджет",
    "маркетолог",
    "smm",
    "таргетолог",
    "контент-менеджер",
    "администратор магазина",
    "оператор call",
    "оператор колл",
    "менеджмент",
    "копирайтер",
    "дизайнер",
]

EMPLOYMENT_WORDS = [
    "полная занятость",
    "full-time",
    "full time",
    "fulltime",
    "фулл тайм",
    "фуллтайм",
    "5/2",
    "оклад",
    "зарплата",
    "з/п",
    "оформление по тк",
    "трудоустройство",
    "штат",
    "вакансия",
    "#вакансия",
    "#офис",
    "офис",
    "гибрид",
    "vacancy",
    "salary",
]

PROJECT_FORMAT_WORDS = [
    "заказ",
    "проект",
    "разовый",
    "тз",
    "бюджет",
    "цена",
    "fixed",
    "one-time",
    "freelance",
    "contract",
    "contractual",
    "part-time",
    "почас",
    "оплата за",
    "гонорар",
    "срок:",
    "обсуждается индивидуально",
    "по договоренности",
    "по договорённости",
]

FREELANCE_FORMAT_WORDS = [
    "за проект",
    "руб. за проект",
    "₽ за проект",
    "бюджет",
    "цена",
    "fixed",
    "one-time",
    "freelance",
    "contract",
    "contractual",
    "part-time",
    "почас",
    "разовый",
    "площадка: fl",
    "площадка: kwork",
    "площадка: freelance",
    "гонорар",
    "срок:",
    "обсуждается индивидуально",
    "по договоренности",
    "по договорённости",
]

ONE_OFF_ORDER_INTENT_WORDS = [
    "сделать",
    "создать",
    "разработать",
    "написать",
    "доработать",
    "исправить",
    "починить",
    "подключить",
    "интегрировать",
    "автоматизировать",
    "спарсить",
    "реализовать",
    "нужен бот",
    "нужен сайт",
    "нужно сделать",
    "нужно создать",
    "нужно разработать",
    "нужно написать",
    "нужно доработать",
    "адаптировать",
    "сверстать",
    "сверстать сайт",
    "сделать лендинг",
    "создать лендинг",
    "сделать сайт",
    "создать сайт",
    "сделать интернет-магазин",
    "создать интернет-магазин",
    "сделать сайт-визитку",
    "создать сайт-визитку",
    "сделать мини-сайт",
    "создать мини-сайт",
    "перенести дизайн",
    "из figma",
    "требуется сделать",
    "требуется разработать",
    "задача:",
    "тз:",
    "build",
    "create",
    "develop",
    "fix",
    "integrate",
    "automate",
    "scrape",
    "implement",
    "need to build",
    "need to create",
    "need to develop",
    "fixed-price",
]

KZ_CHARS = set("әғқңөұүһі")
CYRILLIC_RE = re.compile(r"[а-яА-ЯёЁ]")


def keyword_filter(text: str, min_matches: int = 1, order_only: bool = True) -> FilterResult:
    normalized = _normalize(text)
    matched_by_lang = {
        lang: _find_matches(normalized, keywords)
        for lang, keywords in KEYWORDS_BY_LANG.items()
    }
    matched_keywords = sorted(
        {keyword for matches in matched_by_lang.values() for keyword in matches}
    )
    language = _detect_language(normalized, matched_by_lang)

    hard_stops = _find_matches(normalized, HARD_STOP_WORDS)
    if hard_stops:
        return _reject(language, matched_keywords, hard_stops, f"hard stop words: {', '.join(hard_stops)}")

    target_tech = _find_matches(normalized, TARGET_TECH_TERMS)
    soft_tech = _find_matches(normalized, SOFT_TECH_TERMS)
    broad_tech = _find_matches(normalized, BROAD_TECH_TERMS)
    intents = _find_matches(normalized, PROJECT_INTENT_WORDS)
    non_tech = _find_matches(normalized, NON_TECH_CATEGORY_WORDS)
    employment = _find_matches(normalized, EMPLOYMENT_WORDS)
    project_format = _find_matches(normalized, PROJECT_FORMAT_WORDS)
    freelance_format = _find_matches(normalized, FREELANCE_FORMAT_WORDS)
    one_off_intent = _find_matches(normalized, ONE_OFF_ORDER_INTENT_WORDS)

    if non_tech and not target_tech:
        return _reject(
            language,
            matched_keywords,
            non_tech,
            f"non-tech category: {', '.join(non_tech)}",
        )

    if employment and not freelance_format:
        return _reject(
            language,
            matched_keywords,
            employment,
            f"employment vacancy: {', '.join(employment)}",
        )

    if order_only and not freelance_format and not one_off_intent:
        return _reject(
            language,
            matched_keywords,
            [],
            "not a one-off order",
        )

    if not target_tech:
        return _reject(
            language,
            matched_keywords,
            [],
            "no target technical signal",
        )

    if not intents and len(target_tech) < 2:
        return _reject(
            language,
            matched_keywords,
            [],
            "no project intent",
        )

    effective_matches = sorted(set(target_tech + soft_tech + broad_tech + intents + project_format + one_off_intent))
    if len(effective_matches) < min_matches:
        return _reject(
            language,
            matched_keywords,
            [],
            "not enough effective matches",
        )

    return FilterResult(
        accepted=True,
        language=language,
        matched_keywords=effective_matches,
        stop_words=[],
        keyword_score=len(effective_matches),
        reason="technical project filter passed",
    )


def heuristic_relevance_score(filter_result: FilterResult) -> float:
    if not filter_result.accepted:
        return 0.0

    score = 4.0 + filter_result.keyword_score * 0.85
    strong_bonus_terms = {
        "python",
        "django",
        "fastapi",
        "aiogram",
        "telethon",
        "telegram bot",
        "телеграм бот",
        "бота",
        "парсер",
        "скрипт",
        "automation",
        "web app",
        "landing page",
        "лендинг",
        "верстка",
        "вёрстка",
        "адаптивная верстка",
        "адаптивная вёрстка",
        "веб-дизайн",
        "web design",
        "интернет-магазин",
        "мини-сайт",
        "сайт-визитка",
        "tilda",
        "webflow",
        "wordpress",
        "backend",
    }
    if strong_bonus_terms.intersection(filter_result.matched_keywords):
        score += 1.4
    if {"требуется", "ищу", "нужно", "looking for", "need"}.intersection(filter_result.matched_keywords):
        score += 0.5
    return round(min(score, 10.0), 1)


def _reject(
    language: str,
    matched_keywords: list[str],
    stop_words: list[str],
    reason: str,
) -> FilterResult:
    return FilterResult(
        accepted=False,
        language=language,
        matched_keywords=matched_keywords,
        stop_words=stop_words,
        keyword_score=len(matched_keywords),
        reason=reason,
    )


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.casefold()).strip()


def _find_matches(normalized_text: str, candidates: list[str]) -> list[str]:
    matches = []
    for candidate in candidates:
        needle = candidate.casefold().strip()
        if needle and _contains_candidate(normalized_text, needle):
            matches.append(candidate)
    return matches


def _contains_candidate(normalized_text: str, needle: str) -> bool:
    if _needs_ascii_boundaries(needle):
        pattern = rf"(?<![a-z0-9_]){re.escape(needle)}(?![a-z0-9_])"
        return re.search(pattern, normalized_text) is not None
    return needle in normalized_text


def _needs_ascii_boundaries(needle: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9_+#.-]+(?: [a-z0-9_+#.-]+)*", needle))


def _detect_language(normalized_text: str, matched_by_lang: dict[str, list[str]]) -> str:
    counts = Counter({lang: len(matches) for lang, matches in matched_by_lang.items()})
    if counts and counts.most_common(1)[0][1] > 0:
        return counts.most_common(1)[0][0]
    if any(char in normalized_text for char in KZ_CHARS):
        return "kz"
    if CYRILLIC_RE.search(normalized_text):
        return "ru"
    return "en"
