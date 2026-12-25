"""API-представления для ботов."""
from django.db.models import Prefetch
from rest_framework import viewsets

from .models import Bot, BotSettings
from .serializers import BotSerializer


class BotViewSet(viewsets.ModelViewSet):
    """
    CRUD для ботов:
    - GET /api/bots/ — список
    - POST /api/bots/ — создание
    - GET /api/bots/{id}/ — получение по ID
    - PUT /api/bots/{id}/ — полное обновление
    - PATCH /api/bots/{id}/ — частичное обновление
    - DELETE /api/bots/{id}/ — удаление
    """

    queryset = (
        Bot.objects.select_related("owner")
        .prefetch_related(
            Prefetch("settings", queryset=BotSettings.objects.all())
        )
        .all()
    )
    serializer_class = BotSerializer