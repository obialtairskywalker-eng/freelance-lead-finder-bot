# Portfolio Case: Freelance Lead Finder Bot

## English

### Short Description

Built an async Python automation tool that monitors fresh freelance orders from Telegram and public freelance platforms, filters one-off projects by relevance, detects direct reply options, generates a short AI-assisted response, and sends structured Telegram notifications.

### Problem

Freelancers often waste time checking many Telegram channels and freelance platforms manually. A large part of the feed contains vacancies, sales jobs, outdated posts, low-quality tasks, or leads where replying requires a paid platform bid. The goal was to build a lightweight assistant that finds useful orders faster and keeps the final reply decision under human control.

### Solution

The system collects leads from Telegram via Telethon and from platform pages/RSS feeds via async HTTP adapters. Each lead goes through freshness, budget, keyword, stop-word, and one-off order filters. The pipeline also detects whether the customer left a direct contact such as Telegram username, `t.me` link, email, or phone number. Direct/free reply opportunities receive a relevance bonus, while platform-gated leads receive a penalty or can be disabled completely.

If AI is enabled, the lead is scored and a concise personalized reply is generated in the customer's language. If AI is disabled, the system uses local heuristic scoring and fallback response templates.

### Key Features

- Async Telegram userbot monitoring.
- Public platform parsing with modular adapters.
- RU/KZ/EN keyword and stop-word filtering.
- Freshness gate for leads from the last 24 hours.
- Budget threshold, default from 2000 RUB.
- One-off order filtering, excluding vacancies.
- Direct reply detection and free-reply prioritization.
- Optional OpenAI/Anthropic scoring and reply generation.
- Telegram Bot API notifications with inline feedback buttons.
- Safe `.env` configuration and Git-ignored secrets.
- Auto-reply disabled by default and protected by quota/delay settings.

### Tech Stack

Python, asyncio, Telethon, aiohttp, BeautifulSoup, feedparser, python-dotenv, Telegram Bot API, optional OpenAI/Anthropic API.

### Result

The project demonstrates practical automation, async Python architecture, external API integration, parsing, filtering logic, environment-based configuration, and AI-assisted workflow design.

### GitHub About Text

Async Python bot for monitoring fresh freelance leads from Telegram and public platforms, filtering one-off orders, detecting direct reply contacts, and generating AI-assisted Telegram notifications.

### Resume Bullet

Built an async Python lead-monitoring bot with Telethon, aiohttp, BeautifulSoup, Telegram Bot API, multilingual filters, direct-reply detection, and optional OpenAI/Anthropic response generation.

## Русский

### Короткое описание

Разработал асинхронный Python-инструмент для поиска свежих фриланс-заказов из Telegram и публичных фриланс-платформ. Система фильтрует разовые задачи, находит прямые контакты, генерирует AI-assisted отклик и отправляет структурированное уведомление в Telegram.

### Проблема

Фрилансеру приходится вручную проверять десятки Telegram-каналов и площадок. В ленте много вакансий, продаж, старых постов, нерелевантных задач и заявок, где отклик доступен только через платный bid или premium. Целью было сделать легкого ассистента, который быстрее находит полезные заказы, но оставляет решение об отклике человеку.

### Решение

Система собирает лиды из Telegram через Telethon и с платформ через async HTTP-адаптеры. Каждая заявка проходит фильтры свежести, бюджета, ключевых слов, стоп-слов и формата разового заказа. Отдельный модуль определяет, есть ли прямой контакт клиента: Telegram username, `t.me`, email или телефон. Заявки с прямым бесплатным откликом получают бонус к релевантности, а закрытые площадочные отклики получают штраф или полностью отключаются настройкой.

Если AI включен, система оценивает заявку и генерирует короткий персонализированный отклик на языке клиента. Если AI отключен, используются локальная эвристика и шаблонные fallback-ответы.

### Что внутри

- Асинхронный Telegram userbot.
- Модульные парсеры публичных платформ.
- RU/KZ/EN keyword и stop-word фильтрация.
- Фильтр свежести за последние 24 часа.
- Фильтр бюджета от 2000 рублей.
- Отсев вакансий и поиск разовых заказов.
- Поиск прямых контактов и приоритет бесплатного отклика.
- Опциональная оценка и генерация отклика через OpenAI/Anthropic.
- Telegram Bot API уведомления с inline-кнопками обратной связи.
- Безопасная `.env` конфигурация и защита секретов через `.gitignore`.
- Auto-reply выключен по умолчанию и ограничен квотой/задержкой.

### Стек

Python, asyncio, Telethon, aiohttp, BeautifulSoup, feedparser, python-dotenv, Telegram Bot API, опционально OpenAI/Anthropic API.

### Результат

Проект показывает практическую автоматизацию, асинхронную архитектуру на Python, интеграцию внешних API, парсинг, фильтрацию данных, безопасную конфигурацию и AI-assisted workflow.

### Текст для GitHub About

Асинхронный Python-бот для мониторинга свежих фриланс-заказов из Telegram и публичных платформ, фильтрации разовых задач, поиска прямых контактов и генерации AI-assisted уведомлений.

### Пункт для резюме

Разработал асинхронного Python-бота для поиска фриланс-лидов с Telethon, aiohttp, BeautifulSoup, Telegram Bot API, мультиязычными фильтрами, поиском прямых контактов и опциональной генерацией откликов через OpenAI/Anthropic.
