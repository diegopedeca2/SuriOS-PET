"""Clock-driven routines for the Larvitar PET prototype.

The scheduler owns real-time decisions but does not know anything about
Tkinter, Pillow, the ESP32 or input devices.  A renderer consumes
``current_step`` and the emitted meal events.
"""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import Enum
from typing import Iterable

from presentation import PresentationStep


class MealResponse(str, Enum):
    YES = "YES"
    NO = "NO"
    LATER = "LATER"
    TIMEOUT = "TIMEOUT"


@dataclass(frozen=True)
class RoutineEvent:
    event_type: str
    message: str = ""
    prompt: str | None = None
    response: MealResponse | None = None
    slot_hour: int | None = None


@dataclass
class RoutineConfig:
    startup_sleep_ms: int = 10_000
    startup_wake_ms: int = 1_500
    morning_portrait_ms: int = 3_000
    idle_block_ms: int = 60_000
    random_block_ms: int = 10_000
    meal_prompt_timeout_ms: int = 12_000
    meal_portrait_ms: int = 2_500
    meal_animation_ms: int = 10_000
    night_portrait_ms: int = 2_500
    repeat_after_no_minutes: int = 30
    meal_hours: tuple[int, ...] = (14, 21)
    direction_count: int = 8
    excluded_random_animations: frozenset[str] = frozenset({"Eat", "Wake", "Sleep", "EventSleep"})


class LarvitarRoutineScheduler:
    """Schedules startup, meal and sleep routines using the wall-clock time."""

    def __init__(
        self,
        available_animations: Iterable[str],
        seed: int | None = 246,
        config: RoutineConfig | None = None,
    ) -> None:
        self.available_animations = set(available_animations)
        self.config = config or RoutineConfig()
        self.random = random.Random(seed)
        self.current_step: PresentationStep | None = None
        self._steps: deque[PresentationStep] = deque()
        self._step_remaining_ms: float | None = None
        self.active_prompt_hour: int | None = None
        self.prompt_remaining_ms = 0.0
        self._meal_next_due: dict[tuple[date, int], datetime] = {}
        self._meal_completed: set[tuple[date, int]] = set()
        self._night_triggered: set[date] = set()
        self._recent_random_animations: deque[str] = deque(maxlen=4)
        self.sleeping = False
        self.mode = "STARTUP"
        self._start_steps(
            (
                PresentationStep(animation="Sleep", duration_ms=self.config.startup_sleep_ms),
                PresentationStep(animation="Wake", duration_ms=self.config.startup_wake_ms),
                PresentationStep(
                    portrait="Inspired",
                    duration_ms=self.config.morning_portrait_ms,
                    message="Buenos días, Larvitar.",
                ),
            )
        )

    @property
    def has_active_prompt(self) -> bool:
        return self.active_prompt_hour is not None

    def _start_steps(self, steps: Iterable[PresentationStep]) -> None:
        self._steps = deque(steps)
        self._advance_step()

    def _advance_step(self) -> None:
        if self._steps:
            self.current_step = self._steps.popleft()
            self._step_remaining_ms = (
                None if self.current_step.duration_ms is None else float(self.current_step.duration_ms)
            )
            return
        self.current_step = None
        self._step_remaining_ms = None

    def _finish_sequence(self) -> None:
        finished_mode = self.mode
        self._advance_step()
        if self.current_step is not None or self.sleeping or self.active_prompt_hour is not None:
            return
        if finished_mode == "IDLE":
            self._start_random_block()
        else:
            self._start_idle_after_sequence()

    def _random_animation(self) -> str:
        candidates = sorted(self.available_animations - self.config.excluded_random_animations)
        if not candidates:
            return "Idle"
        fresh = [name for name in candidates if name not in self._recent_random_animations]
        selected = self.random.choice(fresh or candidates)
        self._recent_random_animations.append(selected)
        return selected

    def _start_random_block(self) -> None:
        self.mode = "RANDOM"
        self._start_steps(
            (
                PresentationStep(
                    animation=self._random_animation(),
                    direction=self.random.randrange(self.config.direction_count),
                    duration_ms=self.config.random_block_ms,
                ),
            )
        )

    @staticmethod
    def _scheduled_time(now: datetime, hour: int) -> datetime:
        return datetime.combine(now.date(), time(hour=hour))

    def _meal_key_due(self, now: datetime) -> tuple[date, int] | None:
        for hour in self.config.meal_hours:
            key = (now.date(), hour)
            if key in self._meal_completed:
                continue
            due = self._meal_next_due.get(key, self._scheduled_time(now, hour))
            if now >= due:
                return key
        return None

    def _night_is_due(self, now: datetime) -> bool:
        return now.hour >= 23 and now.date() not in self._night_triggered

    def _start_night(self, now: datetime) -> RoutineEvent:
        self._night_triggered.add(now.date())
        self.active_prompt_hour = None
        self.prompt_remaining_ms = 0.0
        self.sleeping = True
        self.mode = "NIGHT"
        self._start_steps(
            (
                PresentationStep(
                    portrait="Sigh",
                    duration_ms=self.config.night_portrait_ms,
                    message="Tengo sueño… me voy a dormir.",
                ),
                PresentationStep(animation="EventSleep", duration_ms=None),
            )
        )
        return RoutineEvent("NIGHT_STARTED", "Tengo sueño… me voy a dormir.")

    def _start_meal_prompt(self, key: tuple[date, int], now: datetime) -> RoutineEvent:
        _, hour = key
        self.active_prompt_hour = hour
        self.prompt_remaining_ms = float(self.config.meal_prompt_timeout_ms)
        self.mode = "MEAL_PROMPT"
        self._meal_next_due[key] = now + timedelta(minutes=self.config.repeat_after_no_minutes)
        self.current_step = PresentationStep(animation="Idle", duration_ms=None)
        self._step_remaining_ms = None
        return RoutineEvent(
            "MEAL_PROMPT",
            "¿VAMOS A COMER?",
            prompt="¿VAMOS A COMER?",
            slot_hour=hour,
        )

    def _start_idle_after_sequence(self) -> None:
        self.mode = "IDLE"
        self._start_steps((PresentationStep(animation="Idle", duration_ms=self.config.idle_block_ms),))

    def resolve_meal(self, response: MealResponse, now: datetime | None = None) -> RoutineEvent:
        now = now or datetime.now()
        hour = self.active_prompt_hour
        if hour is None:
            return RoutineEvent("NO_MEAL_PROMPT", "No hay ninguna pregunta de comida pendiente.", response=response)

        key = (now.date(), hour)
        self.active_prompt_hour = None
        self.prompt_remaining_ms = 0.0
        if response == MealResponse.YES:
            self._meal_completed.add(key)
            self._meal_next_due.pop(key, None)
            self.sleeping = False
            self.mode = "MEAL_YES"
            self._start_steps(
                (
                    PresentationStep(
                        portrait="Joyous",
                        duration_ms=self.config.meal_portrait_ms,
                        message="¡Sí! Vamos a comer.",
                    ),
                    PresentationStep(animation="Eat", duration_ms=self.config.meal_animation_ms),
                )
            )
            return RoutineEvent("MEAL_RESOLVED", "¡Sí! Vamos a comer.", response=response, slot_hour=hour)

        if response in (MealResponse.NO, MealResponse.LATER):
            self.sleeping = False
            self.mode = "MEAL_NO"
            self._start_steps(
                (
                    PresentationStep(
                        portrait="Worried",
                        duration_ms=self.config.meal_portrait_ms,
                        message="Larvitar lo deja para más tarde.",
                    ),
                )
            )
            return RoutineEvent(
                "MEAL_RESOLVED",
                "Larvitar lo deja para más tarde.",
                response=response,
                slot_hour=hour,
            )

        self.sleeping = False
        self.mode = "MEAL_TIMEOUT"
        self._start_idle_after_sequence()
        return RoutineEvent(
            "MEAL_TIMEOUT",
            "Larvitar continúa con su actividad.",
            response=response,
            slot_hour=hour,
        )

    def interrupt(self) -> None:
        """Stop a routine so a manual interaction can take control."""
        self.active_prompt_hour = None
        self.prompt_remaining_ms = 0.0
        self.sleeping = False
        self._steps.clear()
        self.current_step = None
        self._step_remaining_ms = None
        self._start_idle_after_sequence()

    def update(self, elapsed_ms: float, now: datetime | None = None) -> RoutineEvent | None:
        now = now or datetime.now()
        elapsed = max(0.0, float(elapsed_ms))

        # The 23:00 sleep routine has priority over a pending 21:00 meal retry.
        if not self.sleeping and self._night_is_due(now):
            return self._start_night(now)

        if self.active_prompt_hour is not None:
            self.prompt_remaining_ms -= elapsed
            if self.prompt_remaining_ms <= 0:
                return self.resolve_meal(MealResponse.TIMEOUT, now)
            return None

        # Clock routines interrupt the ordinary one-minute/tens-second cycle.
        if self.mode in ("IDLE", "RANDOM"):
            meal_key = self._meal_key_due(now)
            if meal_key is not None:
                return self._start_meal_prompt(meal_key, now)

        if self.current_step is not None and self._step_remaining_ms is not None:
            self._step_remaining_ms -= elapsed
            if self._step_remaining_ms > 0:
                return None
            self._advance_step()
            if self.current_step is None:
                self._finish_sequence()
                if self.current_step is not None:
                    return None

        if self.sleeping:
            return None

        meal_key = self._meal_key_due(now)
        if meal_key is not None:
            return self._start_meal_prompt(meal_key, now)

        if self.current_step is None:
            self._start_idle_after_sequence()
        elif self.mode == "IDLE" and self.current_step.animation == "Idle":
            # This branch is reached only after the one-minute idle block ends.
            self._start_random_block()
        return None

    def debug_status(self) -> str:
        step = self.current_step
        current = "none" if step is None else (step.portrait or step.animation or "blank")
        remaining = "∞" if self._step_remaining_ms is None else f"{max(0, self._step_remaining_ms):.0f}ms"
        prompt = "none" if self.active_prompt_hour is None else f"meal@{self.active_prompt_hour:02d}:00"
        return f"routine={self.mode} current={current} remaining={remaining} prompt={prompt}"
