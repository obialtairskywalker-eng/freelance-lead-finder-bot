# Бот для поиска фриланс-заказов

[English version](README.md)

Асинхронная Python-система для мониторинга свежих фриланс-заказов из Telegram и публичных фриланс-платформ. Бот фильтрует разовые заказы, оценивает релевантность, генерирует короткий AI-assisted отклик и присылает результат в Telegram.

Проект оформлен как портфолио-кейс: настройки вынесены в `.env`, секреты не попадают в Git, источники подключаются модульно, а ИИ можно включать или выключать.

## Что умеет

- Мониторит Telegram-каналы и чаты через Telethon userbot.
- Парсит публичные страницы фриланс-платформ и опциональные RSS/API-ленты.
- Ищет свежие разовые заказы, а не вакансии.
- Фильтрует RU/KZ/EN заявки по темам: сайты, лендинги, адаптивная верстка, Telegram-боты, Python-скрипты, автоматизация, backend, простые интернет-магазины.
- Отсекает мусор: курсы, обучение, копирайтинг, продажи, подписки, нерелевантные категории.
- Находит прямые контакты: `@username`, `t.me`, email, телефон.
- Повышает приоритет заявок, где можно откликнуться бесплатно напрямую.
- Помечает заявки, где отклик скорее идет через площадку и может требовать платный bid или premium.
- Оценивает лиды через LLM или локальную эвристику.
- Генерирует короткий персонализированный отклик на языке заказчика.
- Отправляет красивое уведомление в Telegram: оценка, платформа, возраст заявки, бюджет, доступность отклика, текст задачи и готовый ответ.
- Auto-reply выключен по умолчанию и ограничен задержкой, порогом оценки и лимитом в час.

Пример обезличенного уведомления: [docs/demo-notification.md](docs/demo-notification.md).

## Стек

- Python 3.11+
- `asyncio`
- Telethon
- aiohttp
- BeautifulSoup
- feedparser
- python-dotenv
- OpenAI или Anthropic API, опционально
- Telegram Bot API

## Архитектура

```mermaid
flowchart LR
    TG["Telegram userbot\nTelethon"] --> Pipeline["Lead pipeline"]
    Platforms["Platform parsers\nHTML/RSS/API"] --> Pipeline
    Pipeline --> Fresh["Freshness + budget gates"]
    Fresh --> Keywords["Keyword + stop-word filter"]
    Keywords --> Access["Reply access detector"]
    Access --> AI["LLM or heuristic score"]
    AI --> Reply["Reply generator"]
    Reply --> Notify["Telegram Bot API notification"]
    Notify --> Feedback["Inline feedback buttons"]
```

## Активные источники

По умолчанию используются:

- Telegram-источники из `.env`
- FL.ru
- Freelance.ru
- Weblancer
- дополнительные RSS/API-ленты через `PLATFORM_RSS_FEEDS`

Kwork намеренно заблокирован в загрузчике настроек, потому что площадка сейчас может не подходить фрилансерам, которые не могут работать там из-за требований по гражданству/выплатам.

## Безопасность

Нельзя коммитить реальные ключи и сессии.

Проект подготовлен для публичного GitHub:

- `.env` игнорируется.
- Telethon `*.session` файлы игнорируются.
- Runtime-данные и feedback-логи игнорируются.
- `.env.example` содержит только пустые поля и безопасные дефолты.
- AI API необязателен. Можно поставить `AI_ENABLED=False` или `AI_PROVIDER=disabled`.
- `AUTO_REPLY=False` по умолчанию.

## Установка

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Скопировать пример настроек:

```powershell
Copy-Item .env.example .env
```

Заполнить свои значения в `.env`:

```env
API_ID=
API_HASH=
BOT_TOKEN=
MY_CHAT_ID=

AI_PROVIDER=disabled
AI_ENABLED=False
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
```

`API_ID` и `API_HASH` берутся на https://my.telegram.org.

`BOT_TOKEN` создается через BotFather и нужен только для отправки уведомлений тебе в Telegram.

## Первый вход в userbot

Для парсинга нужен обычный Telegram-аккаунт, не BotFather-токен.

```powershell
python login_userbot.py
```

Telethon один раз попросит номер телефона и код входа. Созданный `.session` файл уже закрыт в `.gitignore`.

## Запуск

```powershell
python main.py
```

В консоли будет видно, какие Telegram-источники подключились, какие платформы опрашиваются и почему каждая заявка принята или отклонена.

## Главные настройки поиска

```env
MAX_POST_AGE_HOURS=24
ORDER_ONLY=True
MIN_BUDGET_RUB=2000
PREFER_FREE_REPLY=True
DIRECT_REPLY_ONLY=False
POLL_INTERVAL_SECONDS=600
```

Если хочешь получать только заявки, где скорее можно откликнуться бесплатно напрямую:

```env
DIRECT_REPLY_ONLY=True
```

## Проверки

Проверить отправку уведомлений:

```powershell
python test_notification.py
```

Проверить Telegram-парсинг без ИИ:

```powershell
python test_telegram_parser.py --limit 5
```

Показать также отклоненные сообщения:

```powershell
python test_telegram_parser.py --limit 5 --show-rejected
```

Проверить свежесть Telegram-источников:

```powershell
python source_audit.py
```

## Структура проекта

- `main.py` - async-точка входа.
- `loader.py` - загрузка `.env` и typed settings.
- `telegram_userbot.py` - Telethon-мониторинг и опциональный auto-reply.
- `freelance_parser.py` - адаптеры платформ, RSS и HTML-парсинг.
- `filters.py` - ключевые слова, стоп-слова, определение разового заказа, эвристическая оценка.
- `reply_access.py` - поиск прямых/бесплатных способов отклика.
- `ai_handler.py` - OpenAI/Anthropic scoring и генерация откликов.
- `pipeline.py` - единый процесс обработки лида.
- `notifier.py` - Telegram Bot API уведомления.
- `feedback.py` - обработка inline-кнопок обратной связи.
- `storage.py` - дедупликация заявок.
- `source_audit.py` - аудит свежести Telegram-источников.
- `docs/portfolio-case.md` - готовое описание кейса для портфолио.
- `docs/demo-notification.md` - обезличенный пример уведомления.

## Как позиционировать в портфолио

Это не спам-инструмент, а ассистент мониторинга лидов. Он помогает фрилансеру быстрее заметить подходящую задачу, получить черновик отклика и вручную принять решение, стоит ли отвечать клиенту.
