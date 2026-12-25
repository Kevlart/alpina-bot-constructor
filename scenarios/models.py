"""Модели сценариев: сценарий, шаги (состояния/переходы) и сессия диалога."""
from django.db import models

from bots.models import Bot


class Scenario(models.Model):
    """Сценарий взаимодействия бота с пользователем."""

    bot = models.ForeignKey(
        Bot,
        on_delete=models.CASCADE,
        related_name="scenarios",
        verbose_name="Бот",
    )
    name = models.CharField(max_length=255, verbose_name="Название сценария")
    description = models.TextField(blank=True, verbose_name="Описание")
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создан")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Обновлён")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Сценарий"
        verbose_name_plural = "Сценарии"

    def __str__(self) -> str:
        bot_name = self.bot.name if self.bot_id else "—"
        return f"{bot_name}: {self.name}"


class ScenarioStep(models.Model):
    """Шаг (состояние) сценария. Поддерживает переход на следующий шаг."""

    class StepType(models.TextChoices):
        GPT_REQUEST = "gpt_request", "Запрос к GPT"
        USER_INPUT = "user_input", "Ожидание ввода"
        CONDITION = "condition", "Условие/ветвление"
        END = "end", "Завершение"

    scenario = models.ForeignKey(
        Scenario,
        on_delete=models.CASCADE,
        related_name="steps",
        verbose_name="Сценарий",
    )
    order = models.PositiveIntegerField(default=1, verbose_name="Порядок")
    code = models.SlugField(
        max_length=100,
        blank=True,
        help_text="Уникальный код шага внутри сценария (для ссылок и условий)",
        verbose_name="Код шага",
    )
    step_type = models.CharField(
        max_length=20,
        choices=StepType.choices,
        default=StepType.GPT_REQUEST,
        verbose_name="Тип шага",
    )
    prompt_template = models.TextField(
        blank=True,
        help_text="Шаблон промпта; поддерживает {user_message} и {history}",
        verbose_name="Шаблон промпта",
    )
    next_step = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="previous_steps",
        verbose_name="Следующий шаг",
    )
    config = models.JSONField(
        default=dict,
        blank=True,
        help_text="Гибкие параметры: условия перехода, regex, temperature и т.п.",
        verbose_name="JSON-конфигурация",
    )

    class Meta:
        ordering = ["order"]
        constraints = [
            models.UniqueConstraint(
                fields=["scenario", "order"],
                name="unique_step_order_per_scenario",
            )
        ]
        verbose_name = "Шаг сценария"
        verbose_name_plural = "Шаги сценария"

    def __str__(self) -> str:
        scenario_name = self.scenario.name if self.scenario_id else "—"
        return f"{scenario_name} — шаг {self.order} ({self.get_step_type_display()})"


class DialogSession(models.Model):
    """Сессия диалога пользователя с ботом (хранит текущее состояние сценария)."""

    bot = models.ForeignKey(
        Bot,
        on_delete=models.CASCADE,
        related_name="dialog_sessions",
        verbose_name="Бот",
    )
    scenario = models.ForeignKey(
        Scenario,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sessions",
        verbose_name="Сценарий",
    )
    current_step = models.ForeignKey(
        ScenarioStep,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="active_sessions",
        verbose_name="Текущий шаг",
    )
    telegram_chat_id = models.BigIntegerField(
        null=True,
        blank=True,
        db_index=True,
        verbose_name="Telegram chat_id",
    )
    state_data = models.JSONField(
        default=dict,
        blank=True,
        help_text="Переменные контекста диалога (история, собранные ответы и т.п.)",
        verbose_name="Данные состояния",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "Сессия диалога"
        verbose_name_plural = "Сессии диалогов"

    def __str__(self) -> str:
        return f"Сессия #{self.pk} ({self.bot.name})"