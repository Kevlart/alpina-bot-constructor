"""Модели приложения bots: бот, его настройки и связь с пользователем-владельцем."""
from django.conf import settings
from django.db import models


class Bot(models.Model):
    """Бот, который обрабатывает сообщения через GPT (и опционально Telegram)."""

    class Provider(models.TextChoices):
        OPENAI = "openai", "OpenAI"
        TELEGRAM = "telegram", "Telegram"

    # Владелец бота (сущность "пользователи" из ТЗ). Может быть пустым для анонимного создания.
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bots",
        verbose_name="Владелец",
    )
    name = models.CharField(max_length=255, verbose_name="Название")
    description = models.TextField(blank=True, verbose_name="Описание")
    provider = models.CharField(
        max_length=20,
        choices=Provider.choices,
        default=Provider.OPENAI,
        verbose_name="Провайдер",
    )
    model_name = models.CharField(
        max_length=100,
        default="gpt-4o-mini",
        help_text="Идентификатор модели OpenAI, например gpt-4o-mini",
        verbose_name="Модель GPT",
    )
    system_prompt = models.TextField(
        blank=True,
        help_text="Системная инструкция (роль) для бота",
        verbose_name="Системный промпт",
    )
    telegram_token = models.CharField(
        max_length=255,
        blank=True,
        help_text="Токен от @BotFather, если provider=telegram",
        verbose_name="Telegram-токен",
    )
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создан")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Обновлён")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Бот"
        verbose_name_plural = "Боты"

    def __str__(self) -> str:
        return self.name


class BotSettings(models.Model):
    """Настройки генерации GPT для конкретного бота (сущность "настройки")."""

    bot = models.OneToOneField(
        Bot,
        on_delete=models.CASCADE,
        related_name="settings",
        verbose_name="Бот",
    )
    temperature = models.FloatField(
        default=0.7,
        help_text="От 0.0 до 2.0: ниже — стабильнее, выше — креативнее",
        verbose_name="Температура",
    )
    max_tokens = models.PositiveIntegerField(
        default=512,
        help_text="Максимальное количество токенов в ответе (контроль лимитов)",
        verbose_name="Макс. токенов",
    )
    top_p = models.FloatField(
        default=1.0,
        help_text="Nucleus sampling, от 0.0 до 1.0",
        verbose_name="Top-P",
    )
    rate_limit_per_minute = models.PositiveIntegerField(
        default=60,
        help_text="Ограничение числа запросов к GPT в минуту для этого бота",
        verbose_name="Лимит запросов/мин",
    )

    class Meta:
        verbose_name = "Настройки бота"
        verbose_name_plural = "Настройки ботов"

    def __str__(self) -> str:
        return f"Настройки для {self.bot.name}"