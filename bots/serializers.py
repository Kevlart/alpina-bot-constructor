"""Сериализаторы для ботов и их настроек."""
from rest_framework import serializers

from .models import Bot, BotSettings


class BotSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = BotSettings
        fields = [
            "temperature",
            "max_tokens",
            "top_p",
            "rate_limit_per_minute",
        ]


class BotSerializer(serializers.ModelSerializer):
    # Вложенные настройки: читаются вместе с ботом и принимаются при создании/обновлении
    settings = BotSettingsSerializer(required=False)

    class Meta:
        model = Bot
        fields = [
            "id",
            "name",
            "description",
            "owner",
            "provider",
            "model_name",
            "system_prompt",
            "telegram_token",
            "is_active",
            "settings",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
        extra_kwargs = {
            # Токен не отдаём в ответах API, только принимаем при записи
            "telegram_token": {"write_only": True, "required": False},
        }

    def create(self, validated_data):
        """Создаём бота и его настройки (если переданы, иначе дефолтные)."""
        settings_data = validated_data.pop("settings", {})
        bot = Bot.objects.create(**validated_data)
        BotSettings.objects.create(bot=bot, **settings_data)
        return bot

    def update(self, instance, validated_data):
        """Обновляем бота и его настройки, если они пришли в запросе."""
        settings_data = validated_data.pop("settings", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if settings_data is not None:
            # get_or_create на случай старых ботов без настроек
            bot_settings, _ = BotSettings.objects.get_or_create(bot=instance)
            for attr, value in settings_data.items():
                setattr(bot_settings, attr, value)
            bot_settings.save()

        return instance


class ChatRequestSerializer(serializers.Serializer):
    """Входные данные для POST /api/bots/{id}/chat/."""

    message = serializers.CharField(max_length=4000)
    history = serializers.ListField(
        child=serializers.DictField(),
        required=False,
        default=list,
    )
    scenario_id = serializers.IntegerField(required=False, allow_null=True)