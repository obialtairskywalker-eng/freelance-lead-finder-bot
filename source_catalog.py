from __future__ import annotations

TELEGRAM_SOURCE_GROUPS: dict[str, list[str]] = {
    "fresh_freelance_orders": [
        "@zakazyfreelance",
        "@zakazyivakansii",
        "@zakazy_frilans011",
        "@looking4freelancer1",
        "@workk_on",
    ],
    "fresh_international_or_broad": [
        "@laborx",
        "@allgigs",
    ],
}

BROAD_OPTIONAL_TELEGRAM_SOURCES: dict[str, list[str]] = {
    "stale_habr_archives": [
        "@freelansim_ru",
        "@python_freelance_ru",
    ],
    "stale_or_low_activity": [
        "@search_techspec",
        "@tgram_jobs",
        "@workzavr",
        "@ipomogator",
        "@GetClient_TG",
        "@pabotnik_goda",
        "@teletoloka",
        "@Udalenka7",
    ],
    "tech_vacancies_optional": [
        "@FreeVacanciesIT",
        "@job_python",
        "@p_rabota",
        "@back_rabota",
        "@ai_rabota",
        "@remotejobss",
    ],
    "broad_ru_remote": [
        "@freelance_rabota",
        "@freelancetaverna",
        "@zapwork",
        "@itjobs_kz",
        "@tolokaSeek",
        "@founderjob",
        "@freelanceevsem",
        "@flyjob",
        "@frilancekomfort",
        "@remote_w0rk",
        "@hmoffice",
        "@proffreelancee",
        "@frilanser_vacansii",
        "@jobi_jobs",
    ],
    "inactive_or_unverified": [
        "@finder_vc",
        "@it_vakanzii",
        "@dev_kz",
        "@freelance_kz",
        "@vsetakiit",
        "@remote_freelance",
        "@freelance_jobs_en",
    ],
}

DEFAULT_TELEGRAM_CHATS = [
    chat
    for group in TELEGRAM_SOURCE_GROUPS.values()
    for chat in group
]

PLATFORM_PLACEHOLDERS = {
    "Kwork.ru": "Disabled: currently unsuitable if you cannot work there as a freelancer because of citizenship/payment restrictions.",
    "Profi.ru": "Use only permitted feeds/APIs or your own exported search URL.",
    "Habr Freelance": "Add an RSS/search URL if available for your query.",
    "Freelance.kz": "Add a public feed/API endpoint if the marketplace provides one.",
    "Наниматель": "Add a public feed/API endpoint if available.",
    "Upwork": "Paste your Upwork saved-search RSS URL.",
    "Fiverr": "Paste an RSS/API/source URL from your own workflow if available.",
    "Freelancehunt": "Use public skill pages or RSS/API if available.",
    "Freelancer.com": "Use public search URLs/API where allowed.",
    "LaborX": "Telegram feed is enabled via @laborx; API/RSS can be added separately.",
}
