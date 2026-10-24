"""Pure autonomous behavior engine for Larvitar V0.1.

This module intentionally has no dependency on Tkinter, Pillow, the simulator
window, or ESP32 APIs. It decides what Larvitar does and exposes a compact
snapshot for any renderer or future embedded adapter.
"""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable


class BehaviorState(str, Enum):
    IDLE = "IDLE"
    WALK = "WALK"
    LOOK = "LOOK"
    PLAY = "PLAY"
    SLEEP = "SLEEP"
    REACT = "REACT"
    INTERACT = "INTERACT"


@dataclass(frozen=True)
class BehaviorSnapshot:
    state: BehaviorState
    animation: str
    direction: int
    position_x: float
    position_y: float
    state_elapsed_ms: float
    state_duration_ms: float
    transition_count: int


@dataclass(frozen=True)
class PersonalityConfig:
    """Tunable personality traits in the normalized range 0.0 to 1.0."""

    name: str = "Larvitar-curioso"
    curiosity: float = 0.72
    independence: float = 0.68
    playfulness: float = 0.58
    calmness: float = 0.66
    sleepiness: float = 0.48


@dataclass
class BehaviorConfig:
    screen_width: int = 160
    screen_height: int = 80
    direction_count: int = 8
    # Larvitar's exported Walk rows: 2 faces right, 6 faces left.
    left_direction: int = 6
    right_direction: int = 2
    horizontal_margin: int = 18
    walk_speed_min: float = 8.0
    walk_speed_max: float = 18.0
    personality: PersonalityConfig = field(default_factory=PersonalityConfig)
    recent_state_limit: int = 4
    recent_animation_limit: int = 6
    durations_ms: dict[BehaviorState, tuple[int, int]] = field(default_factory=lambda: {
        BehaviorState.IDLE: (4000, 12000),
        BehaviorState.WALK: (2500, 7500),
        BehaviorState.LOOK: (1000, 3000),
        BehaviorState.PLAY: (1800, 5000),
        BehaviorState.SLEEP: (8000, 18000),
        BehaviorState.REACT: (900, 2400),
        BehaviorState.INTERACT: (2500, 6000),
    })
    transitions: dict[BehaviorState, dict[BehaviorState, float]] = field(default_factory=lambda: {
        BehaviorState.IDLE: {
            BehaviorState.IDLE: 0.34,
            BehaviorState.WALK: 0.30,
            BehaviorState.LOOK: 0.20,
            BehaviorState.PLAY: 0.11,
            BehaviorState.SLEEP: 0.05,
        },
        BehaviorState.WALK: {
            BehaviorState.IDLE: 0.40,
            BehaviorState.WALK: 0.12,
            BehaviorState.LOOK: 0.23,
            BehaviorState.PLAY: 0.20,
            BehaviorState.SLEEP: 0.05,
        },
        BehaviorState.LOOK: {
            BehaviorState.IDLE: 0.45,
            BehaviorState.WALK: 0.25,
            BehaviorState.LOOK: 0.10,
            BehaviorState.PLAY: 0.15,
            BehaviorState.SLEEP: 0.05,
        },
        BehaviorState.PLAY: {
            BehaviorState.IDLE: 0.55,
            BehaviorState.WALK: 0.16,
            BehaviorState.LOOK: 0.14,
            BehaviorState.PLAY: 0.05,
            BehaviorState.SLEEP: 0.10,
        },
        BehaviorState.SLEEP: {
            BehaviorState.SLEEP: 0.70,
            BehaviorState.IDLE: 0.30,
        },
        BehaviorState.REACT: {BehaviorState.IDLE: 1.0},
        BehaviorState.INTERACT: {BehaviorState.IDLE: 1.0},
    })


ANIMATION_CANDIDATES: dict[BehaviorState, tuple[str, ...]] = {
    BehaviorState.IDLE: ("Idle", "DeepBreath"),
    BehaviorState.WALK: ("Walk",),
    BehaviorState.LOOK: ("LookUp", "Head", "Nod", "Rotate", "Idle"),
    BehaviorState.PLAY: ("Hop", "Tumble", "Trip", "Swing", "Double", "Pose"),
    BehaviorState.SLEEP: ("Sleep", "EventSleep", "Laying", "DeepBreath"),
    BehaviorState.REACT: ("Wake", "Cringe", "Pain", "Hurt", "LostBalance", "Idle"),
    BehaviorState.INTERACT: ("Nod", "Head", "Pose", "LookUp", "Idle"),
}


class LarvitarBehaviorEngine:
    """Autonomous planner and movement model for the first Larvitar stage."""

    def __init__(
        self,
        available_animations: Iterable[str],
        seed: int | None = 246,
        config: BehaviorConfig | None = None,
    ) -> None:
        self.available_animations = set(available_animations)
        self.config = config or BehaviorConfig()
        self.random = random.Random(seed)
        self.state = BehaviorState.IDLE
        self.animation = self._resolve_animation(self.state)
        self.direction = 0
        self.position_x = self.config.screen_width / 2
        self.position_y = self.config.screen_height / 2
        self.state_elapsed_ms = 0.0
        self.state_duration_ms = 0.0
        self.walk_speed = 0.0
        self.transition_count = 0
        self.recent_states: deque[BehaviorState] = deque(maxlen=self.config.recent_state_limit)
        self.recent_animations: deque[str] = deque(maxlen=self.config.recent_animation_limit)
        self._enter_state(BehaviorState.IDLE, initial=True)

    def _available_candidates(self, state: BehaviorState) -> list[str]:
        available = [candidate for candidate in ANIMATION_CANDIDATES[state] if candidate in self.available_animations]
        if available:
            return available
        if "Idle" in self.available_animations:
            return ["Idle"]
        return sorted(self.available_animations)[:1]

    def _resolve_animation(self, state: BehaviorState) -> str:
        return self._available_candidates(state)[0]

    def _choose_animation(self, state: BehaviorState) -> str:
        candidates = self._available_candidates(state)
        if len(candidates) > 1:
            not_recent = [candidate for candidate in candidates if candidate not in self.recent_animations]
            candidates = not_recent or candidates
        selected = self.random.choice(candidates)
        self.recent_animations.append(selected)
        return selected

    def _duration_for(self, state: BehaviorState) -> int:
        low, high = self.config.durations_ms[state]
        base = self.random.randint(low, high)
        personality = self.config.personality
        factors = {
            BehaviorState.IDLE: 0.80 + personality.calmness * 0.60,
            BehaviorState.WALK: 0.90 + personality.independence * 0.35,
            BehaviorState.LOOK: 0.80 + personality.curiosity * 0.55,
            BehaviorState.PLAY: 0.80 + personality.playfulness * 0.60,
            BehaviorState.SLEEP: 0.80 + personality.sleepiness * 0.80,
            BehaviorState.REACT: 1.0,
            BehaviorState.INTERACT: 1.0,
        }
        return max(250, round(base * factors[state]))

    def _personality_bias(self, state: BehaviorState) -> float:
        personality = self.config.personality
        bias = {
            BehaviorState.IDLE: 0.85 + personality.calmness * 1.10,
            BehaviorState.WALK: 0.85 + personality.independence * 0.65 - personality.calmness * 0.20,
            BehaviorState.LOOK: 0.65 + personality.curiosity * 1.65,
            BehaviorState.PLAY: 0.55 + personality.playfulness * 1.85,
            BehaviorState.SLEEP: 0.65 + personality.sleepiness * 1.85,
            BehaviorState.REACT: 1.0,
            BehaviorState.INTERACT: 1.0,
        }
        return max(0.10, bias[state])

    def _choose_direction(self, state: BehaviorState) -> int:
        if state == BehaviorState.WALK:
            if self.position_x <= self.config.horizontal_margin:
                return self.config.right_direction
            if self.position_x >= self.config.screen_width - self.config.horizontal_margin:
                return self.config.left_direction
            return self.random.choice((self.config.left_direction, self.config.right_direction))
        if state in (BehaviorState.LOOK, BehaviorState.PLAY, BehaviorState.REACT, BehaviorState.INTERACT):
            return self.random.randrange(self.config.direction_count)
        return self.direction

    def _enter_state(self, state: BehaviorState, initial: bool = False) -> None:
        if not initial:
            self.recent_states.append(self.state)
            self.transition_count += 1
        self.state = state
        self.animation = self._choose_animation(state)
        self.direction = self._choose_direction(state)
        self.state_elapsed_ms = 0.0
        self.state_duration_ms = float(self._duration_for(state))
        self.walk_speed = self.random.uniform(self.config.walk_speed_min, self.config.walk_speed_max)

    def _weighted_next_state(self) -> BehaviorState:
        base_weights = self.config.transitions[self.state]
        candidates = list(base_weights.keys())
        if self.state != BehaviorState.SLEEP and len(self.recent_states) >= 2:
            if self.recent_states[-1] == self.recent_states[-2] == self.state:
                candidates = [candidate for candidate in candidates if candidate != self.state] or candidates
        available = [candidate for candidate in candidates if self._available_candidates(candidate)]
        if not available:
            available = [BehaviorState.IDLE]
        weights = {}
        for candidate in available:
            value = base_weights[candidate] * self._personality_bias(candidate)
            if candidate in self.recent_states and candidate not in (BehaviorState.IDLE, BehaviorState.SLEEP):
                value *= 0.55
            weights[candidate] = value
        total = sum(weights.values())
        pick = self.random.random() * total
        cursor = 0.0
        for candidate in available:
            cursor += weights[candidate]
            if pick <= cursor:
                return candidate
        return available[-1]

    def _move(self, elapsed_ms: float) -> None:
        if self.state != BehaviorState.WALK:
            return
        sign = -1 if self.direction == self.config.left_direction else 1
        self.position_x += sign * self.walk_speed * elapsed_ms / 1000.0
        low = float(self.config.horizontal_margin)
        high = float(self.config.screen_width - self.config.horizontal_margin)
        if self.position_x <= low:
            self.position_x = low
            self.direction = self.config.right_direction
        elif self.position_x >= high:
            self.position_x = high
            self.direction = self.config.left_direction

    def tick(self, elapsed_ms: float) -> BehaviorSnapshot:
        remaining = max(0.0, float(elapsed_ms))
        while remaining > 0:
            until_transition = max(0.0, self.state_duration_ms - self.state_elapsed_ms)
            step = min(remaining, until_transition if until_transition > 0 else remaining)
            self._move(step)
            self.state_elapsed_ms += step
            remaining -= step
            if self.state_elapsed_ms < self.state_duration_ms:
                continue
            self._enter_state(self._weighted_next_state())
        return self.snapshot()

    def force_state(
        self,
        state: BehaviorState | str,
        direction: int | None = None,
        animation: str | None = None,
        duration_ms: int | None = None,
    ) -> BehaviorSnapshot:
        target = state if isinstance(state, BehaviorState) else BehaviorState(str(state).upper())
        self._enter_state(target)
        if direction is not None:
            self.direction = int(direction) % self.config.direction_count
        if animation is not None and animation in self.available_animations:
            self.animation = animation
            self.recent_animations.append(animation)
        if duration_ms is not None:
            self.state_duration_ms = max(250, float(duration_ms))
        return self.snapshot()

    def set_direction(self, direction: int) -> BehaviorSnapshot:
        self.direction = int(direction) % self.config.direction_count
        return self.snapshot()

    def snapshot(self) -> BehaviorSnapshot:
        return BehaviorSnapshot(
            state=self.state,
            animation=self.animation,
            direction=self.direction,
            position_x=self.position_x,
            position_y=self.position_y,
            state_elapsed_ms=self.state_elapsed_ms,
            state_duration_ms=self.state_duration_ms,
            transition_count=self.transition_count,
        )

    def debug_status(self) -> str:
        snapshot = self.snapshot()
        remaining = max(0.0, snapshot.state_duration_ms - snapshot.state_elapsed_ms)
        return (
            f"personality={self.config.personality.name} state={snapshot.state.value} animation={snapshot.animation} "
            f"direction={snapshot.direction} x={snapshot.position_x:.1f} "
            f"remaining={remaining:.0f}ms transitions={snapshot.transition_count}"
        )
