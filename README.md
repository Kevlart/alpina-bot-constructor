# 🤖 Alpina Bot Constructor

**Конструктор GPT-ботов с REST API, сценариями диалогов и интеграцией с Telegram.**

[![Python](https://img.shields.io/badge/Python-3.14-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.2_LTS-092E20?style=flat-square&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![DRF](https://img.shields.io/badge/DRF-3.16-ff1709?style=flat-square&logo=django&logoColor=white)](https://www.django-rest-framework.org/)
[![Telegram](https://img.shields.io/badge/Telegram_Bot_API-v21+-26A5E4?style=flat-square&logo=telegram&logoColor=white)](https://python-telegram-bot.org/)
[![Gemini](https://img.shields.io/badge/Google_Gemini-OpenAI_Compatible-4285F4?style=flat-square&logo=google&logoColor=white)](https://aistudio.google.com/)
[![Tests](https://img.shields.io/badge/tests-7_passed-brightgreen?style=flat-square)](#-тестирование)

---

## 📌 О проекте

**Alpina Bot Constructor** — Django-приложение с REST API (Django REST Framework) для создания, настройки и управления GPT-ботами, многошаговыми сценариями взаимодействия и их интеграции с Telegram.

Проект поддерживает работу как с **Google Gemini** (через официальный OpenAI-совместимый эндпоинт), так и с **OpenAI API**, локальное ограничение частоты запросов (rate limiting), движок исполнения сценариев с переходами между шагами и вебхуки Telegram.

---

## ✨ Возможности

- **CRUD для ботов** (`/api/bots/`) с вложенными настройками генерации (`BotSettings`).
- **CRUD для сценариев** (`/api/scenarios/`) и **вложенный CRUD для шагов** (`/api/scenarios/{scenario_id}/steps/`).
- **Гибкий формат сценариев**: шаги, порядок, шаблоны промптов (`{user_message}`, `{history}`, `{state}`), переходы (`next_step` / `order`), JSON-конфигурация (`config`).
- **Интеграция с AI API**: Chat Completions, контроль `max_tokens` / `max_completion_tokens`, учёт расхода токенов (`usage`), обработка ошибок и фолбэк для моделей без `temperature`.
- **Управление лимитами**: локальный rate limit на бота (`rate_limit_per_minute`) на базе Django Cache.
- **Тестовый чат и запуск сценария через API**: `POST /api/bots/{id}/chat/` и `POST /api/scenarios/{id}/run/`.
- **Telegram-интеграция (со звёздочкой)**: приём `Update` через вебхук, обработка сообщений через `python-telegram-bot` v21+, связь с `DialogSession` по `chat_id`, ответы через AI.
- **Админка Django**: редактирование настроек бота и шагов сценария инлайнами (`StackedInline` / `TabularInline`).
- **Автотесты**: 7 модульных/API-тестов с моками AI и Telegram (без реальных сетевых вызовов).

---

## 🛠 Стек технологий

| Компонент | Технология |
|---|---|
| Язык | Python 3.14 |
| Веб-фреймворк | Django 5.2 LTS |
| REST API | Django REST Framework 3.16 |
| Вложенный роутинг | `drf-nested-routers` |
| Управление зависимостями | `pip-tools` (`requirements.in` → `requirements.txt`) |
| Конфигурация | `django-environ` (`.env` + разделение `base` / `development` / `production`) |
| AI-провайдеры | Google Gemini (OpenAI-compatible endpoint), OpenAI (`openai` SDK v1+) |
| Telegram | `python-telegram-bot` v21+ (Webhook + `process_update`) |
| БД (dev) | SQLite |

---

## 🗂 Структура проекта

```text
alpina-bot-constructor/
├── config/
│   ├── settings/
│   │   ├── __init__.py
│   │   ├── base.py            # Общие настройки
│   │   ├── development.py     # Локальная разработка (SQLite, DEBUG=True)
│   │   └── production.py      # Production-настройки
│   ├── urls.py                # Корневой роутинг (API + Telegram webhook)
│   ├── asgi.py
│   └── wsgi.py
├── bots/
│   ├── models.py              # Bot, BotSettings
│   ├── serializers.py         # BotSerializer, BotSettingsSerializer, ChatRequestSerializer
│   ├── views.py               # BotViewSet + @action chat
│   ├── services.py            # GPTService (Gemini / OpenAI, rate limit)
│   ├── telegram.py            # Обработчик Update через python-telegram-bot
│   ├── telegram_views.py      # Django view для вебхука Telegram
│   ├── admin.py               # BotAdmin + BotSettingsInline
│   ├── tests.py               # Тесты API, GPT и Telegram-вебхука
│   └── management/commands/
│       └── set_telegram_webhook.py
├── scenarios/
│   ├── models.py              # Scenario, ScenarioStep, DialogSession
│   ├── serializers.py         # ScenarioSerializer, ScenarioStepSerializer, ScenarioRunRequestSerializer
│   ├── views.py               # ScenarioViewSet, ScenarioStepViewSet, @action steps/run
│   ├── services.py            # ScenarioRunner (движок сценариев)
│   ├── admin.py               # ScenarioAdmin + ScenarioStepInline
│   └── tests.py               # Тесты запуска сценариев
├── manage.py
├── requirements.in
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## 🧩 Модели данных и связи

```text
User (Django) 1 ─── * Bot 1 ─── 1 BotSettings
                         │
                         └─── 1 ─── * Scenario 1 ─── * ScenarioStep
                                                          │
                                                          └── self-FK (next_step)

Bot 1 ─── * DialogSession (telegram_chat_id, current_step, state_data)
```

| Модель | Назначение | Ключевые поля |
|---|---|---|
| `Bot` | Бот | `name`, `provider` (`openai` / `telegram`), `model_name`, `system_prompt`, `telegram_token`, `owner`, `is_active` |
| `BotSettings` | Настройки генерации (1:1) | `temperature`, `max_tokens`, `top_p`, `rate_limit_per_minute` |
| `Scenario` | Сценарий бота | `bot` (FK), `name`, `description`, `is_active` |
| `ScenarioStep` | Шаг/состояние сценария | `scenario` (FK), `order`, `code`, `step_type`, `prompt_template`, `next_step` (self-FK), `config` (JSONField) |
| `DialogSession` | Сессия диалога | `bot`, `scenario`, `current_step`, `telegram_chat_id`, `state_data` (JSONField) |

> Уникальность порядка шагов внутри сценария гарантируется ограничением `UniqueConstraint(fields=["scenario", "order"])`.

---

## 🚀 Быстрый старт

### 1. Клонирование и виртуальное окружение

```bash
git clone https://github.com/Kevlart/alpina-bot-constructor.git
cd alpina-bot-constructor

python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate
```

### 2. Установка зависимостей

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

*(Для пересборки зависимостей: `pip install pip-tools`, затем `python -m piptools compile requirements.in --output-file=requirements.txt`.)*

### 3. Настройка окружения

Скопируйте шаблон и заполните значения:

```bash
copy .env.example .env   # Windows
# cp .env.example .env   # Linux/macOS
```

Пример `.env`:

```env
# Django
SECRET_KEY=change-me-to-a-random-string
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1,*

# Google Gemini (OpenAI-compatible API)
GEMINI_API_KEY=AIza-your-gemini-key-here
GEMINI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
GEMINI_DEFAULT_MODEL=gemini-3.5-flash-lite

# OpenAI (опционально)
OPENAI_API_KEY=sk-your-openai-key-here

# Telegram
TELEGRAM_WEBHOOK_SECRET=change-me-secret-string
```

| Переменная | Обязательна | Описание |
|---|---|---|
| `SECRET_KEY` | Да | Секретный ключ Django |
| `DEBUG` | Нет | `True` для локальной разработки |
| `ALLOWED_HOSTS` | Да | Список хостов через запятую (для туннеля можно `*`) |
| `GEMINI_API_KEY` | Для Gemini | API-ключ из Google AI Studio |
| `GEMINI_BASE_URL` | Нет | OpenAI-совместимый URL Gemini |
| `GEMINI_DEFAULT_MODEL` | Нет | Модель по умолчанию (например, `gemini-3.5-flash-lite`) |
| `OPENAI_API_KEY` | Для OpenAI | Ключ OpenAI (если используете OpenAI) |
| `TELEGRAM_WEBHOOK_SECRET` | Для Telegram | Секрет для проверки заголовка `X-Telegram-Bot-Api-Secret-Token` |

### 4. Миграции и суперпользователь

```bash
python manage.py migrate
python manage.py createsuperuser
```

### 5. Запуск

```bash
python manage.py runserver
```

- **API Root:** `http://127.0.0.1:8000/api/`
- **Django Admin:** `http://127.0.0.1:8000/admin/`

---

## 🔌 REST API

Базовый префикс: `/api/`

### Боты

| Метод | URL | Описание |
|---|---|---|
| `GET` | `/api/bots/` | Список ботов (с пагинацией) |
| `POST` | `/api/bots/` | Создание бота + настроек |
| `GET` | `/api/bots/{id}/` | Получение бота по ID |
| `PUT` / `PATCH` | `/api/bots/{id}/` | Обновление бота / настроек |
| `DELETE` | `/api/bots/{id}/` | Удаление бота |
| `POST` | `/api/bots/{id}/chat/` | Прямой чат с AI или запуск сценария (по `scenario_id`) |

**Пример создания бота (`POST /api/bots/`):**

```json
{
  "name": "AlpinaDigital1_bot",
  "description": "Демонстрационный Telegram-бот",
  "provider": "telegram",
  "model_name": "gemini-3.5-flash-lite",
  "system_prompt": "Ты полезный и вежливый ассистент Alpina.GPT.",
  "telegram_token": "123456789:AA...",
  "is_active": true,
  "settings": {
    "temperature": 0.7,
    "max_tokens": 512,
    "top_p": 1.0,
    "rate_limit_per_minute": 60
  }
}
```

> Поле `telegram_token` является `write_only` и не возвращается в ответах API.

**Пример запроса к чату (`POST /api/bots/{id}/chat/`):**

```json
{
  "message": "Привет! Расскажи про Петра Первого",
  "scenario_id": null
}
```

Ответ:

```json
{
  "bot_id": 2,
  "model": "gemini-3.5-flash-lite",
  "reply": "Привет! 👋 Пётр Великий — ...",
  "usage": {
    "prompt_tokens": 42,
    "completion_tokens": 310,
    "total_tokens": 352
  }
}
```

### Сценарии и шаги

| Метод | URL | Описание |
|---|---|---|
| `GET` | `/api/scenarios/` | Список сценариев |
| `POST` | `/api/scenarios/` | Создание сценария |
| `GET` | `/api/scenarios/{id}/` | Детали сценария (со вложенными шагами) |
| `PUT` / `PATCH` | `/api/scenarios/{id}/` | Обновление сценария |
| `DELETE` | `/api/scenarios/{id}/` | Удаление сценария |
| `GET` | `/api/scenarios/{id}/steps/` | Шаги сценария (доп. экшен) |
| `POST` | `/api/scenarios/{id}/run/` | Запуск сценария на сообщении |
| `GET` | `/api/scenarios/{scenario_id}/steps/` | Список шагов (вложенный роутер) |
| `POST` | `/api/scenarios/{scenario_id}/steps/` | Создание шага |
| `GET` | `/api/scenarios/{scenario_id}/steps/{id}/` | Детали шага |
| `PUT` / `PATCH` | `/api/scenarios/{scenario_id}/steps/{id}/` | Обновление шага |
| `DELETE` | `/api/scenarios/{scenario_id}/steps/{id}/` | Удаление шага |

**Пример шага сценария (JSON):**

```json
{
  "order": 1,
  "code": "greet",
  "step_type": "gpt_request",
  "prompt_template": "Поприветствуй пользователя и ответь на вопрос: {user_message}",
  "next_step": null,
  "config": {
    "temperature": 0.5,
    "max_tokens": 400
  }
}
```

**Доступные типы шагов (`step_type`):**
- `gpt_request` — запрос к AI с шаблоном промпта;
- `user_input` — ожидание ввода пользователя (пауза сценария);
- `condition` — условный/промежуточный шаг;
- `end` — завершение сценария.

**Переменные в `prompt_template`:**
- `{user_message}` — текущее сообщение пользователя;
- `{history}` — история диалога в JSON;
- `{state}` — накопленные данные `DialogSession.state_data` в JSON.

### Telegram Webhook

| Метод | URL | Описание |
|---|---|---|
| `POST` | `/telegram/webhook/{bot_id}/` | Приём `Update` от Telegram |

---

## 📲 Настройка Telegram-бота

1. **Создайте бота** у [@BotFather](https://t.me/BotFather) и сохраните токен.
2. **Добавьте бота** в админке Django (`/admin/bots/bot/`) или через `POST /api/bots/`:
   - `provider = telegram`;
   - `telegram_token = <токен от BotFather>`;
   - `model_name = gemini-3.5-flash-lite` (или другая доступная модель);
   - `is_active = True`.
3. **Поднимите публичный HTTPS-туннель** на порт `8000`:
   - Tuna.am (`Tuna Desktop`, регион `nl`);
   - Cloudflare Tunnel (`cloudflared tunnel --url http://localhost:8000 --protocol http2`);
   - ngrok (`ngrok http 8000`).
4. **Установите вебхук** management-командой (подставьте ID бота и актуальный публичный URL):

```bash
python manage.py set_telegram_webhook --bot-id 2 --base-url https://your-tunnel-domain
```

Успешный вывод:

```text
Устанавливаю вебхук: https://your-tunnel-domain/telegram/webhook/2/
Вебхук успешно установлен: {'ok': True, 'result': True, 'description': 'Webhook was set'}
```

5. **Проверьте работу:** напишите боту в Telegram — он ответит через Gemini / OpenAI (или пройдёт по активному сценарию).

> **Примечание по сети:** Если AI API или Telegram недоступны напрямую, используйте VPN с **TUN-режимом** либо явный HTTP-прокси (например, `http://127.0.0.1:10809`) в настройках клиента.

---

## 🧪 Тестирование

```bash
python manage.py test
```

Покрытие тестами:
- создание бота с вложенными `settings` и скрытием `telegram_token`;
- прямой чат с AI (OpenAI-клиент замокан);
- локальный rate limit (`GPTRateLimitExceeded`);
- запуск сценария (`POST /api/scenarios/{id}/run/`);
- Telegram-вебхук: валидный `POST`, неверный секрет (`403`), запрет `GET` (`400`).

Ожидаемый результат:

```text
Found 7 test(s).
...
Ran 7 tests in 0.0xxs

OK
```

---

## 🔒 Безопасность и рекомендации

- Файл `.env` добавлен в `.gitignore` и **не должен** попадать в репозиторий.
- `telegram_token` и API-ключи храните только в админке/`.env`.
- В production (`config.settings.production`) обязательно задайте реальный `ALLOWED_HOSTS`, отключите `DEBUG` и используйте PostgreSQL + Redis для кэша/rate limit.
- При перезапуске локальных туннелей без закреплённого поддомена публичный URL может меняться — повторно выполняйте `set_telegram_webhook`.

---

## 📄 Лицензия

Учебно-тестовый проект, разработанный в рамках кейса **Alpina Digital**.
