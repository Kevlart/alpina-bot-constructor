"""Обработка сообщений Telegram через python-telegram-bot (v20+)."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from asgiref.sync import sync_to_async
from telegram import Update
from telegram.ext import Application, ContextTypes, MessageHandler, filters

from bots.models import Bot, BotSettings
from bots.services import GPTService, GPTServiceError
from scenarios.models import DialogSession, Scenario
from scenarios.services import ScenarioRunner

logger = logging.getLogger(__name__)


async def _handle_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Обработчик входящего текстового сообщения от пользователя Telegram."""
    if not update.message or not update.message.text:
        return

    user_text = update.message.text
    chat_id = update.effective_chat.id if update.effective_chat else None
    bot_id: int = context.bot_data["bot_id"]

    # 1. Получаем бота из БД (синхронный ORM оборачиваем в sync_to_async)
    bot = await sync_to_async(Bot.objects.filter(pk=bot_id, is_active=True).first)()

    if not bot:
        logger.warning("Telegram webhook: бот id=%s не найден или неактивен", bot_id)
        return

    # 2. Проверяем rate limit
    bot_settings, _ = await sync_to_async(BotSettings.objects.get_or_create)(bot=bot)
    try:
        await sync_to_async(GPTService.check_rate_limit)(
            bot.id, bot_settings.rate_limit_per_minute
        )
    except Exception as exc:
        logger.warning("Rate limit exceeded for bot %s: %s", bot_id, exc)
        await update.message.reply_text(
            "Слишком много запросов. Попробуйте немного позже."
        )
        return

    # 3. Ищем активный сценарий и сессию для этого чата
    scenario = await sync_to_async(
        Scenario.objects.filter(bot=bot, is_active=True).order_by("-created_at").first
    )()
    session = None
    if scenario and chat_id is not None:
        session = await sync_to_async(
            DialogSession.objects.filter(
                bot=bot, scenario=scenario, telegram_chat_id=chat_id
            ).first
        )()
        if session is None:
            session = await sync_to_async(DialogSession.objects.create)(
                bot=bot,
                scenario=scenario,
                telegram_chat_id=chat_id,
            )

    # 4. Получаем ответ: через сценарий (если есть) или напрямую через GPT
    try:
        if scenario:
            runner = ScenarioRunner(
                scenario=scenario,
                user_message=user_text,
                session=session,
            )
            result = await sync_to_async(runner.run)()
            # Берём последний текстовый ответ из выполненных шагов
            steps = result.get("steps") or []
            reply_text = next(
                (s["response"] for s in reversed(steps) if s.get("response")),
                "Сценарий выполнен.",
            )
        else:
            gpt = GPTService(model=bot.model_name)
            gpt_result = await sync_to_async(gpt.chat)(
                user_message=user_text,
                system_prompt=bot.system_prompt,
                temperature=bot_settings.temperature,
                max_tokens=bot_settings.max_tokens,
                top_p=bot_settings.top_p,
            )
            reply_text = gpt_result["content"]
    except GPTServiceError as exc:
        logger.exception("GPT error in Telegram handler")
        await update.message.reply_text(f"Ошибка генерации ответа: {exc}")
        return
    except Exception:
        logger.exception("Unexpected error in Telegram handler")
        await update.message.reply_text("Произошла внутренняя ошибка. Попробуйте позже.")
        return

    # 5. Отправляем ответ обратно в Telegram
    await update.message.reply_text(reply_text or "…")


async def _process_update_async(bot: Bot, update_data: dict[str, Any]) -> None:
    """Инициализирует Application, прогоняет один Update и корректно завершает."""
    application = (
    Application.builder()
    .token(bot.telegram_token)
    .proxy("http://127.0.0.1:10809")  # <-- ваш HTTP-прокси из Xray
    .get_updates_proxy("http://127.0.0.1:10809")
    .build()
    )
    application.bot_data["bot_id"] = bot.id
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, _handle_message)
    )

    await application.initialize()
    try:
        update = Update.de_json(update_data, application.bot)
        await application.process_update(update)
    finally:
        await application.shutdown()


def process_telegram_update(bot: Bot, update_data: dict[str, Any]) -> None:
    """Синхронная точка входа для Django-вью."""
    asyncio.run(_process_update_async(bot, update_data))