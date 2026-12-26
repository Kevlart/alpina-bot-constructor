"""API-представления для ботов, включая чат с GPT."""
from django.db.models import Prefetch
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Bot, BotSettings
from .serializers import BotSerializer, ChatRequestSerializer
from .services import GPTRateLimitExceeded, GPTService, GPTServiceError


class BotViewSet(viewsets.ModelViewSet):
    """
    CRUD для ботов + тестовый чат с GPT:
    - GET/POST /api/bots/
    - GET/PUT/PATCH/DELETE /api/bots/{id}/
    - POST /api/bots/{id}/chat/ — отправить сообщение боту (напрямую или через сценарий)
    """

    queryset = (
        Bot.objects.select_related("owner")
        .prefetch_related(
            Prefetch("settings", queryset=BotSettings.objects.all())
        )
        .all()
    )
    serializer_class = BotSerializer

    @action(detail=True, methods=["post"], url_path="chat")
    def chat(self, request, pk=None):
        """POST /api/bots/{id}/chat/"""
        bot = self.get_object()

        if not bot.is_active:
            return Response(
                {"detail": "Бот неактивен."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ChatRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        bot_settings, _ = BotSettings.objects.get_or_create(bot=bot)

        # 1. Локальный rate limit по BotSettings.rate_limit_per_minute
        try:
            GPTService.check_rate_limit(bot.id, bot_settings.rate_limit_per_minute)
        except GPTRateLimitExceeded as exc:
            return Response(
                {"detail": str(exc), "retry_after": exc.retry_after},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        # 2. Если передан scenario_id — запускаем сценарий
        scenario_id = data.get("scenario_id")
        if scenario_id:
            from scenarios.models import DialogSession, Scenario
            from scenarios.services import ScenarioRunner

            scenario = Scenario.objects.filter(pk=scenario_id, bot=bot, is_active=True).first()
            if not scenario:
                return Response(
                    {"detail": "Сценарий не найден или не принадлежит этому боту."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            session = DialogSession.objects.filter(
                bot=bot, scenario=scenario, telegram_chat_id__isnull=True
            ).order_by("-updated_at").first()

            try:
                runner = ScenarioRunner(
                    scenario=scenario,
                    user_message=data["message"],
                    session=session,
                )
                result = runner.run()
            except GPTServiceError as exc:
                return Response(
                    {"detail": str(exc)},
                    status=status.HTTP_502_BAD_GATEWAY,
                )

            return Response(result, status=status.HTTP_200_OK)

        # 3. Иначе — прямой запрос к GPT
        gpt = GPTService(model=bot.model_name)
        try:
            result = gpt.chat(
                user_message=data["message"],
                system_prompt=bot.system_prompt,
                history=data.get("history") or None,
                temperature=bot_settings.temperature,
                max_tokens=bot_settings.max_tokens,
                top_p=bot_settings.top_p,
            )
        except GPTServiceError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response(
            {
                "bot_id": bot.id,
                "model": result["model"],
                "reply": result["content"],
                "usage": result["usage"],
            },
            status=status.HTTP_200_OK,
        )