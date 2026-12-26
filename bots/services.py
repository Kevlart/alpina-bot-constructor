"""Сервисный слой для работы с OpenAI Chat Completions API."""
from __future__ import annotations

import logging
from typing import Any

from django.conf import settings
from django.core.cache import cache
from openai import BadRequestError, OpenAI, OpenAIError

logger = logging.getLogger(__name__)


class GPTServiceError(Exception):
    """Базовая ошибка сервиса GPT."""


class GPTRateLimitExceeded(GPTServiceError):
    """Превышен локальный лимит запросов в минуту для бота."""

    def __init__(self, retry_after: int = 60):
        self.retry_after = retry_after
        super().__init__(
            f"Превышен лимит запросов к GPT. Повторите через {retry_after} сек."
        )


class GPTService:
    """Обёртка над OpenAI Chat Completions API с контролем лимитов и токенов."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "gpt-4o-mini",
        timeout: float = 30.0,
    ) -> None:
        self.api_key = api_key or settings.OPENAI_API_KEY
        if not self.api_key:
            raise GPTServiceError("OPENAI_API_KEY не настроен в окружении.")
        self.client = OpenAI(api_key=self.api_key, timeout=timeout)
        self.model = model

    @staticmethod
    def check_rate_limit(bot_id: int, limit_per_minute: int) -> None:
        """
        Локальный rate limit на базе Django cache (окно 60 секунд).
        Для одного процесса LocMemCache достаточно; в проде лучше Redis.
        """
        if limit_per_minute is None or limit_per_minute <= 0:
            return

        cache_key = f"gpt_rate_limit_bot_{bot_id}"
        current = cache.get(cache_key, 0)
        if current >= limit_per_minute:
            raise GPTRateLimitExceeded(retry_after=60)

        if not cache.add(cache_key, 1, timeout=60):
            try:
                cache.incr(cache_key)
            except ValueError:
                cache.set(cache_key, 1, timeout=60)

    @staticmethod
    def _build_messages(
        user_message: str,
        system_prompt: str = "",
        history: list[dict[str, str]] | None = None,
    ) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if history:
            for item in history:
                role = item.get("role")
                content = item.get("content")
                if role in ("system", "user", "assistant") and content is not None:
                    messages.append({"role": role, "content": str(content)})
        messages.append({"role": "user", "content": user_message})
        return messages

    def chat(
        self,
        user_message: str,
        system_prompt: str = "",
        history: list[dict[str, str]] | None = None,
        temperature: float = 0.7,
        max_tokens: int = 512,
        top_p: float | None = None,
    ) -> dict[str, Any]:
        """Отправляет сообщение в Chat Completions и возвращает ответ + usage."""
        messages = self._build_messages(
            user_message=user_message,
            system_prompt=system_prompt,
            history=history,
        )

        params: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_completion_tokens": max_tokens,
        }
        if top_p is not None and 0.0 < top_p < 1.0:
            params["top_p"] = top_p

        try:
            completion = self.client.chat.completions.create(**params)
        except BadRequestError as exc:
            # Некоторые модели (например, reasoning) могут не поддерживать temperature/top_p
            logger.warning("OpenAI BadRequestError, retry without optional params: %s", exc)
            fallback_params = {
                "model": self.model,
                "messages": messages,
                "max_completion_tokens": max_tokens,
            }
            try:
                completion = self.client.chat.completions.create(**fallback_params)
            except OpenAIError as inner_exc:
                logger.exception("OpenAI fallback request failed")
                raise GPTServiceError(f"Ошибка GPT API: {inner_exc}") from inner_exc
        except OpenAIError as exc:
            logger.exception("OpenAI request failed")
            raise GPTServiceError(f"Ошибка GPT API: {exc}") from exc

        message = completion.choices[0].message
        usage = completion.usage
        return {
            "content": message.content or "",
            "model": completion.model,
            "usage": {
                "prompt_tokens": usage.prompt_tokens if usage else 0,
                "completion_tokens": usage.completion_tokens if usage else 0,
                "total_tokens": usage.total_tokens if usage else 0,
            },
        }