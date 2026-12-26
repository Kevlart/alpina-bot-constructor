"""Движок исполнения сценариев: обход шагов, шаблоны, вызовы GPT."""
from __future__ import annotations

import json
import logging
from typing import Any

from bots.services import GPTService, GPTServiceError
from .models import DialogSession, Scenario, ScenarioStep

logger = logging.getLogger(__name__)


class ScenarioRunner:
    """Проходит по шагам сценария согласно order / next_step и вызывает GPT."""

    def __init__(
        self,
        scenario: Scenario,
        user_message: str,
        session: DialogSession | None = None,
        max_steps: int = 5,
    ) -> None:
        self.scenario = scenario
        self.bot = scenario.bot
        self.user_message = user_message
        self.session = session
        self.max_steps = max_steps

    def _get_first_step(self) -> ScenarioStep | None:
        return self.scenario.steps.order_by("order").first()

    def _get_next_by_order(self, current: ScenarioStep) -> ScenarioStep | None:
        return (
            self.scenario.steps.filter(order__gt=current.order)
            .order_by("order")
            .first()
        )

    def _render_template(self, template: str, context: dict[str, Any]) -> str:
        if not template:
            return self.user_message
        try:
            return template.format(**context)
        except (KeyError, ValueError, IndexError):
            # Если в шаблоне опечатка или лишние скобки — не падаем, шлём как есть
            logger.warning("Не удалось отрендерить prompt_template: %r", template)
            return template

    def run(self) -> dict[str, Any]:
        """Выполняет цепочку шагов и возвращает транскрипт + суммарный usage."""
        bot_settings = getattr(self.bot, "settings", None)
        temperature = bot_settings.temperature if bot_settings else 0.7
        max_tokens = bot_settings.max_tokens if bot_settings else 512
        top_p = bot_settings.top_p if bot_settings else 1.0

        gpt = GPTService(model=self.bot.model_name)

        # Берём текущий шаг из сессии или начинаем с первого
        if self.session and self.session.current_step:
            current_step = self.session.current_step
        else:
            current_step = self._get_first_step()

        if not current_step:
            raise GPTServiceError("У сценария нет шагов для выполнения.")

        state_data: dict[str, Any] = dict(self.session.state_data) if self.session else {}
        history: list[dict[str, str]] = list(state_data.get("history", []))

        # Добавляем сообщение пользователя в историю
        history.append({"role": "user", "content": self.user_message})

        executed_steps: list[dict[str, Any]] = []
        total_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

        step_count = 0
        while current_step and step_count < self.max_steps:
            step_count += 1

            if current_step.step_type == ScenarioStep.StepType.END:
                executed_steps.append({
                    "step_id": current_step.id,
                    "code": current_step.code,
                    "step_type": current_step.step_type,
                    "response": None,
                })
                current_step = None
                break

            context = {
                "user_message": self.user_message,
                "history": json.dumps(history, ensure_ascii=False),
                "state": json.dumps(state_data, ensure_ascii=False),
            }
            prompt = self._render_template(current_step.prompt_template, context)

            step_config = current_step.config or {}
            step_temp = float(step_config.get("temperature", temperature))
            step_max_tokens = int(step_config.get("max_tokens", max_tokens))
            step_top_p = float(step_config.get("top_p", top_p))

            if current_step.step_type in (
                ScenarioStep.StepType.GPT_REQUEST,
                ScenarioStep.StepType.CONDITION,
            ):
                gpt_result = gpt.chat(
                    user_message=prompt,
                    system_prompt=self.bot.system_prompt,
                    history=history[:-1],  # история без только что добавленного user_message
                    temperature=step_temp,
                    max_tokens=step_max_tokens,
                    top_p=step_top_p,
                )
                reply = gpt_result["content"]
                history.append({"role": "assistant", "content": reply})

                usage = gpt_result["usage"]
                for key in total_usage:
                    total_usage[key] += usage.get(key, 0)

                executed_steps.append({
                    "step_id": current_step.id,
                    "code": current_step.code,
                    "step_type": current_step.step_type,
                    "prompt": prompt,
                    "response": reply,
                    "usage": usage,
                })
            elif current_step.step_type == ScenarioStep.StepType.USER_INPUT:
                executed_steps.append({
                    "step_id": current_step.id,
                    "code": current_step.code,
                    "step_type": current_step.step_type,
                    "prompt": prompt,
                    "response": None,
                })
                # На шаге ожидания ввода останавливаемся и ждём следующего сообщения
                break

            # Определяем следующий шаг: явный next_step или следующий по order
            next_step = current_step.next_step or self._get_next_by_order(current_step)
            current_step = next_step

        # Сохраняем / обновляем сессию
        state_data["history"] = history
        state_data["last_user_message"] = self.user_message

        if self.session is None:
            self.session = DialogSession.objects.create(
                bot=self.bot,
                scenario=self.scenario,
                current_step=current_step,
                state_data=state_data,
            )
        else:
            self.session.scenario = self.scenario
            self.session.current_step = current_step
            self.session.state_data = state_data
            self.session.save(update_fields=["scenario", "current_step", "state_data", "updated_at"])

        return {
            "scenario_id": self.scenario.id,
            "session_id": self.session.id,
            "final_step_id": current_step.id if current_step else None,
            "steps": executed_steps,
            "usage": total_usage,
        }