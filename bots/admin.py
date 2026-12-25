"""Админка для ботов и их настроек."""
from django.contrib import admin

from .models import Bot, BotSettings


class BotSettingsInline(admin.StackedInline):
    model = BotSettings
    can_delete = False
    extra = 1          # важно: показываем форму настроек при создании нового бота
    max_num = 1
    verbose_name_plural = "Настройки GPT"


@admin.register(Bot)
class BotAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "provider", "model_name", "is_active", "owner", "created_at")
    list_filter = ("provider", "is_active", "model_name")
    search_fields = ("name", "description", "system_prompt")
    readonly_fields = ("created_at", "updated_at")
    inlines = [BotSettingsInline]
    fieldsets = (
        ("Основное", {
            "fields": ("name", "description", "owner", "provider", "is_active")
        }),
        ("GPT", {
            "fields": ("model_name", "system_prompt")
        }),
        ("Telegram", {
            "classes": ("collapse",),
            "fields": ("telegram_token",)
        }),
        ("Служебное", {
            "classes": ("collapse",),
            "fields": ("created_at", "updated_at")
        }),
    )


@admin.register(BotSettings)
class BotSettingsAdmin(admin.ModelAdmin):
    list_display = ("bot", "temperature", "max_tokens", "top_p", "rate_limit_per_minute")
    search_fields = ("bot__name",)