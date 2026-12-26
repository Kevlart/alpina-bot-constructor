"""Тесты API ботов и интеграции GPT (OpenAI замокан)."""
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
        # Кэш не откатывается транзакциями БД, чистим его перед каждым тестом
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
        # telegram_token не должен возвращаться в ответе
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

        # Первый запрос проходит (занимает 1 слот из лимита 1)
        GPTService.check_rate_limit(bot.id, 1)

        # Второй в течение той же минуты должен упасть с ограничением
        with self.assertRaises(GPTRateLimitExceeded):
            GPTService.check_rate_limit(bot.id, 1)