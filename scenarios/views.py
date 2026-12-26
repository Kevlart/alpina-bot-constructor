"""API-представления для сценариев и шагов."""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from bots.services import GPTRateLimitExceeded, GPTService, GPTServiceError
from .models import DialogSession, Scenario, ScenarioStep
from .serializers import (
    ScenarioRunRequestSerializer,
    ScenarioSerializer,
    ScenarioStepSerializer,
)
from .services import ScenarioRunner


class ScenarioViewSet(viewsets.ModelViewSet):
    """
    CRUD для сценариев: /api/scenarios/
    Дополнительно:
    - GET  /api/scenarios/{id}/steps/ — шаги сценария
    - POST /api/scenarios/{id}/run/   — выполнить сценарий на сообщении пользователя
    """

    queryset = (
        Scenario.objects.select_related("bot")
        .prefetch_related("steps")
        .all()
    )
    serializer_class = ScenarioSerializer

    @action(detail=True, methods=["get"], url_path="steps")
    def steps(self, request, pk=None):
        """GET /api/scenarios/{id}/steps/"""
        scenario = self.get_object()
        serializer = ScenarioStepSerializer(scenario.steps.all(), many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["post"], url_path="run")
    def run(self, request, pk=None):
        """POST /api/scenarios/{id}/run/ — запуск сценария."""
        scenario = self.get_object()
        if not scenario.is_active:
            return Response(
                {"detail": "Сценарий неактивен."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ScenarioRunRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        bot = scenario.bot
        bot_settings, _ = bot.settings and (bot.settings, False) or (None, True)
        if bot_settings is None:
            from bots.models import BotSettings
            bot_settings, _ = BotSettings.objects.get_or_create(bot=bot)

        try:
            GPTService.check_rate_limit(bot.id, bot_settings.rate_limit_per_minute)
        except GPTRateLimitExceeded as exc:
            return Response(
                {"detail": str(exc), "retry_after": exc.retry_after},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        session = None
        if data.get("session_id"):
            session = DialogSession.objects.filter(pk=data["session_id"], scenario=scenario).first()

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


class ScenarioStepViewSet(viewsets.ModelViewSet):
    """CRUD для шагов сценария: /api/scenarios/{scenario_id}/steps/"""

    serializer_class = ScenarioStepSerializer

    def get_queryset(self):
        return (
            ScenarioStep.objects.filter(scenario_id=self.kwargs["scenario_pk"])
            .select_related("scenario", "next_step")
            .all()
        )

    def perform_create(self, serializer):
        serializer.save(scenario_id=self.kwargs["scenario_pk"])