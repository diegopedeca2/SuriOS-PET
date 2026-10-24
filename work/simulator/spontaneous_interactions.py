"""Spontaneous interaction scheduler for Larvitar V0.1."""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass, field
from enum import Enum

from behavior_engine import BehaviorState, LarvitarBehaviorEngine


class PromptResponse(str, Enum):
    YES = "YES"
    NO = "NO"
    LATER = "LATER"


@dataclass(frozen=True)
class PromptDefinition:
    key: str
    text: str
    yes_message: str
    no_message: str
    later_message: str
    response_state: BehaviorState
    response_animations: tuple[str, ...]
    weight: float = 1.0


@dataclass(frozen=True)
class SpontaneousEvent:
    event_type: str
    message: str
    prompt: PromptDefinition | None = None
    response: PromptResponse | None = None


@dataclass
class SpontaneousConfig:
    initial_delay_ms: tuple[int, int] = (8000, 16000)
    opportunity_interval_ms: tuple[int, int] = (20000, 45000)
    prompt_timeout_ms: int = 6500
    global_cooldown_ms: int = 18000
    prompt_cooldown_ms: int = 60000
    later_cooldown_ms: int = 90000
    recent_prompt_limit: int = 3
    prompts: tuple[PromptDefinition, ...] = field(default_factory=lambda: (
        PromptDefinition(
            key="attention",
            text="¿Me haces caso?",
            yes_message="Larvitar se alegra de tener tu atención.",
            no_message="Larvitar lo entiende y vuelve a lo suyo.",
            later_message="De acuerdo, te lo recordaré más tarde.",
            response_state=BehaviorState.REACT,
            response_animations=("Nod", "Head", "LookUp", "Idle"),
            weight=1.1,
        ),
        PromptDefinition(
            key="play",
            text="¿Jugamos un rato?",
            yes_message="¡Larvitar empieza a jugar!",
            no_message="Larvitar seguirá jugando por su cuenta otro rato.",
            later_message="Vale, jugaremos más tarde.",
            response_state=BehaviorState.PLAY,
            response_animations=("Hop", "Tumble", "Trip", "Pose"),
            weight=0.9,
        ),
        PromptDefinition(
            key="curiosity",
            text="¿Qué estás haciendo?",
            yes_message="Larvitar observa con curiosidad.",
            no_message="Larvitar se queda pensando.",
            later_message="Larvitar esperará un poco.",
            response_state=BehaviorState.LOOK,
            response_animations=("LookUp", "Head", "Nod", "Rotate"),
            weight=1.0,
        ),
        PromptDefinition(
            key="greeting",
            text="¡Hola! ¿Sigues ahí?",
            yes_message="Larvitar te saluda contento.",
            no_message="Larvitar continúa tranquilamente.",
            later_message="Larvitar esperará tu saludo.",
            response_state=BehaviorState.REACT,
            response_animations=("Nod", "Head", "Wake", "Idle"),
            weight=0.8,
        ),
        PromptDefinition(
            key="activity",
            text="¿Damos una vuelta?",
            yes_message="Larvitar se pone en marcha.",
            no_message="Larvitar decide quedarse cerca.",
            later_message="Larvitar dará una vuelta después.",
            response_state=BehaviorState.WALK,
            response_animations=("Walk",),
            weight=0.7,
        ),
    ))


class SpontaneousInteractionScheduler:
    """Schedules occasional prompts without owning UI or input devices."""

    def __init__(
        self,
        behavior: LarvitarBehaviorEngine,
        seed: int | None = 246,
        config: SpontaneousConfig | None = None,
    ) -> None:
        self.behavior = behavior
        self.config = config or SpontaneousConfig()
        self.random = random.Random(seed)
        self.active_prompt: PromptDefinition | None = None
        self.prompt_remaining_ms = 0.0
        self.global_cooldown_ms = 0.0
        self.prompt_cooldowns: dict[str, float] = {}
        self.recent_prompts: deque[str] = deque(maxlen=self.config.recent_prompt_limit)
        self.next_prompt_in_ms = float(self._random_between(self.config.initial_delay_ms))

    def _random_between(self, bounds: tuple[int, int]) -> int:
        return self.random.randint(bounds[0], bounds[1])

    def _available_prompt(self) -> PromptDefinition | None:
        candidates = [
            prompt for prompt in self.config.prompts
            if self.prompt_cooldowns.get(prompt.key, 0.0) <= 0
            and prompt.key not in self.recent_prompts
        ]
        if not candidates:
            candidates = [
                prompt for prompt in self.config.prompts
                if self.prompt_cooldowns.get(prompt.key, 0.0) <= 0
            ]
        if not candidates:
            return None
        total = sum(prompt.weight for prompt in candidates)
        pick = self.random.random() * total
        cursor = 0.0
        for prompt in candidates:
            cursor += prompt.weight
            if pick <= cursor:
                return prompt
        return candidates[-1]

    def _preferred_animation(self, prompt: PromptDefinition) -> str | None:
        for animation in prompt.response_animations:
            if animation in self.behavior.available_animations:
                return animation
        return None

    def _start_prompt(self, prompt: PromptDefinition) -> SpontaneousEvent:
        self.active_prompt = prompt
        self.prompt_remaining_ms = float(self.config.prompt_timeout_ms)
        self.recent_prompts.append(prompt.key)
        self.behavior.force_state(
            BehaviorState.INTERACT,
            animation=self._preferred_animation(prompt),
            duration_ms=self.config.prompt_timeout_ms,
        )
        return SpontaneousEvent("PROMPT_STARTED", prompt.text, prompt=prompt)

    def _finish_prompt(
        self,
        response: PromptResponse | None,
        message: str,
        return_to_idle: bool = True,
    ) -> SpontaneousEvent:
        prompt = self.active_prompt
        if prompt is None:
            return SpontaneousEvent("NO_ACTIVE_PROMPT", message, response=response)
        self.active_prompt = None
        self.prompt_remaining_ms = 0.0
        self.global_cooldown_ms = float(self.config.global_cooldown_ms)
        cooldown = self.config.later_cooldown_ms if response == PromptResponse.LATER else self.config.prompt_cooldown_ms
        self.prompt_cooldowns[prompt.key] = float(cooldown)
        self.next_prompt_in_ms = float(self._random_between(self.config.opportunity_interval_ms))
        if return_to_idle:
            self.behavior.force_state(BehaviorState.IDLE)
        return SpontaneousEvent("PROMPT_RESOLVED", message, prompt=prompt, response=response)

    def update(self, elapsed_ms: float) -> SpontaneousEvent | None:
        elapsed = max(0.0, float(elapsed_ms))
        for key in list(self.prompt_cooldowns):
            self.prompt_cooldowns[key] = max(0.0, self.prompt_cooldowns[key] - elapsed)
        self.global_cooldown_ms = max(0.0, self.global_cooldown_ms - elapsed)

        if self.active_prompt is not None:
            self.prompt_remaining_ms -= elapsed
            if self.prompt_remaining_ms <= 0:
                return self._finish_prompt(None, "Larvitar sigue con su actividad.")
            return None

        self.next_prompt_in_ms -= elapsed
        if self.global_cooldown_ms > 0 or self.next_prompt_in_ms > 0:
            return None
        if self.behavior.state in (BehaviorState.SLEEP, BehaviorState.REACT, BehaviorState.INTERACT):
            self.next_prompt_in_ms = 1000.0
            return None
        prompt = self._available_prompt()
        if prompt is None:
            self.next_prompt_in_ms = float(self._random_between(self.config.opportunity_interval_ms))
            return None
        return self._start_prompt(prompt)

    def respond(self, response: PromptResponse) -> SpontaneousEvent:
        prompt = self.active_prompt
        if prompt is None:
            return SpontaneousEvent("NO_ACTIVE_PROMPT", "No hay ninguna pregunta pendiente.", response=response)
        if response == PromptResponse.YES:
            self.behavior.force_state(
                prompt.response_state,
                animation=self._preferred_animation(prompt),
                duration_ms=3200,
            )
            return self._finish_prompt(response, prompt.yes_message, return_to_idle=False)
        if response == PromptResponse.LATER:
            return self._finish_prompt(response, prompt.later_message)
        return self._finish_prompt(response, prompt.no_message)

    def dismiss(self, message: str = "Larvitar continúa con su actividad.") -> SpontaneousEvent:
        return self._finish_prompt(None, message)

    def debug_status(self) -> str:
        if self.active_prompt is not None:
            return f"prompt={self.active_prompt.key} remaining={max(0, self.prompt_remaining_ms):.0f}ms"
        return f"next_prompt={max(0, self.next_prompt_in_ms):.0f}ms cooldown={max(0, self.global_cooldown_ms):.0f}ms"
