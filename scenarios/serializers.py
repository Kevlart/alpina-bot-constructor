"""Сериализаторы для сценариев и шагов."""
from rest_framework import serializers

from .models import Scenario, ScenarioStep


class ScenarioStepSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScenarioStep
        fields = [
            "id",
            "scenario",
            "order",
            "code",
            "step_type",
            "prompt_template",
            "next_step",
            "config",
        ]
        read_only_fields = ["id"]

    def validate(self, attrs):
        """Проверяем, что next_step принадлежит тому же сценарию и не равен самому себе."""
        scenario = attrs.get("scenario") or getattr(self.instance, "scenario", None)
        next_step = attrs.get("next_step")

        if next_step and scenario and next_step.scenario_id != scenario.id:
            raise serializers.ValidationError(
                {"next_step": "Следующий шаг должен принадлежать тому же сценарию."}
            )
        if self.instance and next_step and next_step.id == self.instance.id:
            raise serializers.ValidationError(
                {"next_step": "Шаг не может ссылаться сам на себя."}
            )
        return attrs


class ScenarioSerializer(serializers.ModelSerializer):
    steps = ScenarioStepSerializer(many=True, read_only=True)

    class Meta:
        model = Scenario
        fields = [
            "id",
            "bot",
            "name",
            "description",
            "is_active",
            "steps",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

class ScenarioRunRequestSerializer(serializers.Serializer):
    """Входные данные для POST /api/scenarios/{id}/run/."""

    message = serializers.CharField(max_length=4000)
    session_id = serializers.IntegerField(required=False, allow_null=True)