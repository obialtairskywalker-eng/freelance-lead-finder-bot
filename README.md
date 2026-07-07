# Freelance Lead Finder Bot

[Русская версия](README.ru.md)

An async Python system that monitors fresh freelance leads from Telegram channels and public freelance platforms, filters one-off projects by relevance, generates a short AI-assisted response, and sends clean Telegram notifications.

The project is built as a portfolio-ready automation case: configuration is isolated in `.env`, secrets are ignored by Git, sources are modular, and AI usage is optional.

## What It Does

- Monitors Telegram channels and chats through a Telethon userbot.
- Parses public freelance platform search pages and optional RSS/API feeds.
- Filters only fresh one-off orders, not full-time vacancies.
- Supports RU/KZ/EN keyword matching for web development, Telegram bots, automation, landing pages, layout, websites, and simple ecommerce tasks.
- Rejects obvious noise: courses, training, copywriting-only tasks, sales jobs, subscriptions, and non-tech categories.
- Detects direct reply options such as `@username`, `t.me` links, email, and phone numbers.
- Prioritizes free/direct replies and penalizes platform-gated leads that may require paid bids or premium accounts.
- Scores leads with an LLM when enabled, or falls back to a local heuristic scorer.
- Generates a short personalized reply in the customer's language.
- Sends Telegram Bot API notifications with score, platform, age, budget, reply access, task text, and generated response.
- Keeps auto-reply disabled by default and guarded by score, delay, and hourly quota.

See a sanitized notification example: [docs/demo-notification.md](docs/demo-notification.md).

## Tech Stack

- Python 3.11+
- `asyncio`
- Telethon
- aiohttp
- BeautifulSoup
- feedparser
- python-dotenv
- OpenAI or Anthropic API, optional
- Telegram Bot API

## Architecture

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

## Active Sources

The default configuration uses:

- Telegram sources from `.env`
- FL.ru
- Freelance.ru
- Weblancer
- Optional RSS/API feeds via `PLATFORM_RSS_FEEDS`

Kwork is intentionally blocked in the loader because it currently may be unsuitable for freelancers who cannot work there due to citizenship/payment restrictions.

## Safety

Never commit real credentials.

The repository is prepared for public GitHub usage:

- `.env` is ignored.
- Telethon `*.session` files are ignored.
- Runtime data and feedback logs are ignored.
- `.env.example` contains only empty placeholders and safe defaults.
- AI APIs are optional. Set `AI_ENABLED=False` or `AI_PROVIDER=disabled` to run without paid AI calls.
- `AUTO_REPLY=False` by default.

## Installation

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

Fill your own values in `.env`:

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

Telegram API credentials come from https://my.telegram.org.

`BOT_TOKEN` comes from BotFather and is used only to send notifications to your chat.

## First Userbot Login

The parser needs a normal Telegram user session, not a BotFather token.

```powershell
python login_userbot.py
```

Telethon will ask for your phone number and login code once. The resulting `.session` file is ignored by Git.

## Run

```powershell
python main.py
```

The console logs which Telegram sources were connected, which platform pages were parsed, and why each lead was accepted or rejected.

## Core Search Settings

```env
MAX_POST_AGE_HOURS=24
ORDER_ONLY=True
MIN_BUDGET_RUB=2000
PREFER_FREE_REPLY=True
DIRECT_REPLY_ONLY=False
POLL_INTERVAL_SECONDS=600
```

Use strict free/direct-only mode when you want to avoid platform-gated leads:

```env
DIRECT_REPLY_ONLY=True
```

## Checks

Send a test notification:

```powershell
python test_notification.py
```

Test Telegram parsing without AI:

```powershell
python test_telegram_parser.py --limit 5
```

Show rejected Telegram messages too:

```powershell
python test_telegram_parser.py --limit 5 --show-rejected
```

Audit configured Telegram sources:

```powershell
python source_audit.py
```

## Project Structure

- `main.py` - async entry point.
- `loader.py` - `.env` loader and typed settings.
- `telegram_userbot.py` - Telethon monitoring and optional auto-reply.
- `freelance_parser.py` - platform, RSS, and HTML parsing adapters.
- `filters.py` - multilingual keywords, stop words, one-off order detection, heuristic scoring.
- `reply_access.py` - direct/free reply detection.
- `ai_handler.py` - OpenAI/Anthropic scoring and response generation.
- `pipeline.py` - lead processing flow.
- `notifier.py` - Telegram Bot API notifications.
- `feedback.py` - inline feedback button polling.
- `storage.py` - duplicate tracking.
- `source_audit.py` - Telegram source freshness audit.
- `docs/portfolio-case.md` - copy-ready portfolio case study.
- `docs/demo-notification.md` - sanitized notification example.

## Portfolio Positioning

This project is best described as a lead monitoring assistant, not a spam tool. It is designed to help a freelancer notice relevant tasks faster, draft a response, and make a human decision before replying.

See [docs/portfolio-case.md](docs/portfolio-case.md) for a ready-to-use bilingual case description.
