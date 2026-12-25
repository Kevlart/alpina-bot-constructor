"""Админка для сценариев, шагов и сессий."""
from django.contrib import admin

from .models import DialogSession, Scenario, ScenarioStep


class ScenarioStepInline(admin.TabularInline):
    """Шаги редактируются прямо на странице сценария."""
    model = ScenarioStep
    extra = 1
    fields = ("order", "code", "step_type", "prompt_template", "next_step", "config")
    ordering = ("order",)


@admin.register(Scenario)
class ScenarioAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "bot", "is_active", "created_at")
    list_filter = ("is_active", "bot")
    search_fields = ("name", "description")
    readonly_fields = ("created_at", "updated_at")
    inlines = [ScenarioStepInline]


@admin.register(ScenarioStep)
class ScenarioStepAdmin(admin.ModelAdmin):
    list_display = ("id", "scenario", "order", "code", "step_type", "next_step")
    list_filter = ("step_type", "scenario")
    search_fields = ("code", "prompt_template")
    list_select_related = ("scenario", "next_step")


@admin.register(DialogSession)
class DialogSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "bot", "scenario", "current_step", "telegram_chat_id", "updated_at")
    list_filter = ("bot", "scenario")
    readonly_fields = ("created_at", "updated_at")