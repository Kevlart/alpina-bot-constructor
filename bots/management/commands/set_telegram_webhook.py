"""Management-команда: установка вебхука Telegram для бота.

Пример:
    python manage.py set_telegram_webhook --bot-id 1 --base-url https://example.ngrok-free.app
"""
from __future__ import annotations

import httpx
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from bots.models import Bot


class Command(BaseCommand):
    help = "Устанавливает Telegram webhook для указанного бота."

    def add_arguments(self, parser):
        parser.add_argument("--bot-id", type=int, required=True, help="ID бота в БД")
        parser.add_argument(
            "--base-url",
            type=str,
            required=True,
            help="Публичный HTTPS-адрес приложения (например, ngrok URL)",
        )

    def handle(self, *args, **options):
        bot_id = options["bot_id"]
        base_url = options["base_url"].rstrip("/")

        bot = Bot.objects.filter(pk=bot_id).first()
        if not bot:
            raise CommandError(f"Бот с id={bot_id} не найден.")
        if not bot.telegram_token:
            raise CommandError("У бота не заполнен telegram_token.")

        webhook_url = f"{base_url}/telegram/webhook/{bot.id}/"
        payload = {"url": webhook_url, "allowed_updates": ["message"]}

        secret = getattr(settings, "TELEGRAM_WEBHOOK_SECRET", "")
        if secret:
            payload["secret_token"] = secret

        api_url = f"https://api.telegram.org/bot{bot.telegram_token}/setWebhook"

        self.stdout.write(f"Устанавливаю вебхук: {webhook_url}")
        with httpx.Client(trust_env=False, timeout=15.0) as client:
            response = client.post(api_url, json=payload)
        data = response.json()

        if not response.is_success or not data.get("ok"):
            raise CommandError(f"Telegram API вернул ошибку: {data}")

        self.stdout.write(self.style.SUCCESS(f"Вебхук успешно установлен: {data}"))