"""Корневые URL-маршруты проекта."""
from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_nested import routers as nested_routers

from bots.telegram_views import telegram_webhook
from bots.views import BotViewSet
from scenarios.views import ScenarioStepViewSet, ScenarioViewSet

# Основной роутер DRF
router = DefaultRouter()
router.register(r"bots", BotViewSet, basename="bot")
router.register(r"scenarios", ScenarioViewSet, basename="scenario")

# Вложенный роутер: /api/scenarios/{scenario_pk}/steps/
scenarios_router = nested_routers.NestedDefaultRouter(
    router, r"scenarios", lookup="scenario"
)
scenarios_router.register(r"steps", ScenarioStepViewSet, basename="scenario-steps")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("telegram/webhook/<int:bot_id>/", telegram_webhook, name="telegram-webhook"),
    path("api/", include(router.urls)),
    path("api/", include(scenarios_router.urls)),
]