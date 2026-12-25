"""API-представления для сценариев и шагов."""
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Scenario, ScenarioStep
from .serializers import ScenarioSerializer, ScenarioStepSerializer


class ScenarioViewSet(viewsets.ModelViewSet):
    """
    CRUD для сценариев: /api/scenarios/
    Дополнительно: GET /api/scenarios/{id}/steps/ — шаги сценария.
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


class ScenarioStepViewSet(viewsets.ModelViewSet):
    """
    CRUD для шагов сценария:
    /api/scenarios/{scenario_id}/steps/
    """

    serializer_class = ScenarioStepSerializer

    def get_queryset(self):
        return (
            ScenarioStep.objects.filter(scenario_id=self.kwargs["scenario_pk"])
            .select_related("scenario", "next_step")
            .all()
        )

    def perform_create(self, serializer):
        """При создании шага принудительно привязываем к сценарию из URL."""
        serializer.save(scenario_id=self.kwargs["scenario_pk"])