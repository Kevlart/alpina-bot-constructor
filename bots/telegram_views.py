"""Django-вью для приёма вебхуков от Telegram."""
from __future__ import annotations

import json
import logging

from django.conf import settings
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseForbidden
from django.views.decorators.csrf import csrf_exempt

from bots.models import Bot
from bots.telegram import process_telegram_update

logger = logging.getLogger(__name__)


@csrf_exempt
def telegram_webhook(request, bot_id: int) -> HttpResponse:
    """
    POST /telegram/webhook/<bot_id>/
    Принимает Update от Telegram и передаёт в обработчик PTB.
    """
    if request.method != "POST":
        return HttpResponseBadRequest("POST only")

    # Проверка секретного заголовка, если он настроен в .env
    secret = getattr(settings, "TELEGRAM_WEBHOOK_SECRET", "") or ""
    if secret:
        header_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if header_secret != secret:
            logger.warning("Telegram webhook: неверный secret token для bot_id=%s", bot_id)
            return HttpResponseForbidden("Invalid secret token")

    bot = Bot.objects.filter(pk=bot_id, is_active=True).first()
    if not bot or not bot.telegram_token:
        return HttpResponseBadRequest("Bot not configured or inactive")

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return HttpResponseBadRequest("Invalid JSON")

    try:
        process_telegram_update(bot, payload)
    except Exception:
        logger.exception("Ошибка обработки Telegram update для bot_id=%s", bot_id)
        # Возвращаем 200, чтобы Telegram не ретраил бесконечно при логической ошибке,
        # но ошибка попадёт в лог.
        return HttpResponse("error logged", status=200)

    return HttpResponse("ok", status=200)