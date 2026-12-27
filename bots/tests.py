"""Тесты API ботов, GPT-интеграции и Telegram-вебхука."""
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from bots.models import Bot, BotSettings
from bots.services import GPTRateLimitExceeded, GPTService


@override_settings(OPENAI_API_KEY="sk-test-dummy-key")
class BotAPITests(APITestCase):
    def setUp(self):
        cache.clear()

    def test_create_bot_with_settings(self):
        payload = {
            "name": "Test Bot",
            "model_name": "gpt-4o-mini",
            "system_prompt": "Ты тестовый бот",
            "provider": "openai",
            "is_active": True,
            "settings": {
                "temperature": 0.5,
                "max_tokens": 256,
                "top_p": 0.9,
                "rate_limit_per_minute": 10,
            },
        }
        response = self.client.post("/api/bots/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Bot.objects.count(), 1)
        bot = Bot.objects.first()
        self.assertEqual(bot.settings.max_tokens, 256)
        self.assertNotIn("telegram_token", response.data)

    @patch("bots.services.OpenAI")
    def test_bot_chat_mocked(self, mock_openai_cls):
        mock_client = mock_openai_cls.return_value
        mock_completion = MagicMock()
        mock_completion.model = "gpt-4o-mini"
        mock_completion.choices = [
            MagicMock(message=MagicMock(content="Привет от мока!"))
        ]
        mock_completion.usage.prompt_tokens = 12
        mock_completion.usage.completion_tokens = 5
        mock_completion.usage.total_tokens = 17
        mock_client.chat.completions.create.return_value = mock_completion

        bot = Bot.objects.create(
            name="Chat Bot",
            model_name="gpt-4o-mini",
            system_prompt="Ты ассистент",
        )
        BotSettings.objects.create(bot=bot, rate_limit_per_minute=100)

        response = self.client.post(
            f"/api/bots/{bot.id}/chat/",
            {"message": "Привет"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["reply"], "Привет от мока!")
        self.assertEqual(response.data["usage"]["total_tokens"], 17)

    def test_rate_limit(self):
        bot = Bot.objects.create(name="Limited Bot", model_name="gpt-4o-mini")
        BotSettings.objects.create(bot=bot, rate_limit_per_minute=1)

        GPTService.check_rate_limit(bot.id, 1)
        with self.assertRaises(GPTRateLimitExceeded):
            GPTService.check_rate_limit(bot.id, 1)


@override_settings(TELEGRAM_WEBHOOK_SECRET="test-secret")
class TelegramWebhookTests(APITestCase):
    """Тесты эндпоинта /telegram/webhook/<bot_id>/."""

    def setUp(self):
        cache.clear()
        self.bot = Bot.objects.create(
            name="TG Bot",
            provider="telegram",
            telegram_token="123456:TEST_TOKEN",
            model_name="gpt-4o-mini",
        )

    @patch("bots.telegram_views.process_telegram_update")
    def test_webhook_accepts_post(self, mock_process):
        payload = {"update_id": 1, "message": {"text": "Привет"}}
        response = self.client.post(
            f"/telegram/webhook/{self.bot.id}/",
            data=payload,
            content_type="application/json",
            HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN="test-secret",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_process.assert_called_once()

    def test_webhook_rejects_wrong_secret(self):
        payload = {"update_id": 1}
        response = self.client.post(
            f"/telegram/webhook/{self.bot.id}/",
            data=payload,
            content_type="application/json",
            HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN="wrong",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_webhook_rejects_get(self):
        response = self.client.get(f"/telegram/webhook/{self.bot.id}/")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)