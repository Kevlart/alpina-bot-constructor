"""Тесты сценариев (с замоканным GPT)."""
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from bots.models import Bot, BotSettings
from scenarios.models import Scenario, ScenarioStep


@override_settings(OPENAI_API_KEY="sk-test-dummy-key")
class ScenarioRunnerTests(APITestCase):
    def setUp(self):
        cache.clear()

    @patch("bots.services.OpenAI")
    def test_scenario_run(self, mock_openai_cls):
        mock_client = mock_openai_cls.return_value
        mock_completion = MagicMock()
        mock_completion.model = "gpt-4o-mini"
        mock_completion.choices = [
            MagicMock(message=MagicMock(content="Ответ шага 1"))
        ]
        mock_completion.usage.prompt_tokens = 5
        mock_completion.usage.completion_tokens = 3
        mock_completion.usage.total_tokens = 8
        mock_client.chat.completions.create.return_value = mock_completion

        bot = Bot.objects.create(name="Scenario Bot", model_name="gpt-4o-mini")
        BotSettings.objects.create(bot=bot, rate_limit_per_minute=100)
        scenario = Scenario.objects.create(bot=bot, name="Приветствие")
        ScenarioStep.objects.create(
            scenario=scenario,
            order=1,
            code="greet",
            step_type="gpt_request",
            prompt_template="Поприветствуй: {user_message}",
        )

        response = self.client.post(
            f"/api/scenarios/{scenario.id}/run/",
            {"message": "Вася"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["steps"]), 1)
        self.assertEqual(response.data["steps"][0]["response"], "Ответ шага 1")