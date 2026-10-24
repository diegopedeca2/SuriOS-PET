"""Manual interaction layer for Larvitar V0.1."""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum

from behavior_engine import BehaviorState, LarvitarBehaviorEngine
from presentation import PresentationStep


class UserAction(str, Enum):
    GREET = "SALUDAR"
    PET = "ACARICIAR"
    PLAY = "JUGAR"
    WALK = "PASEO"
    REST = "DESCANSAR"
    WAKE = "DESPERTAR"


@dataclass(frozen=True)
class InteractionResult:
    action: UserAction
    accepted: bool
    message: str
    state: BehaviorState
    animation: str
    steps: tuple[PresentationStep, ...] = ()


class LarvitarInteractionController:
    """Translates device-independent user actions into behavior events."""

    ANIMATION_PREFERENCES = {
        UserAction.GREET: ("Nod", "Head", "LookUp", "Idle"),
        UserAction.PET: ("Nod", "Pose", "Idle", "DeepBreath"),
        UserAction.PLAY: ("Hop", "Tumble", "Trip", "Pose", "Swing"),
        UserAction.WALK: ("Walk",),
        UserAction.REST: ("Sleep", "EventSleep", "Laying", "DeepBreath"),
        UserAction.WAKE: ("Wake", "Idle", "LookUp"),
    }

    def __init__(self, behavior: LarvitarBehaviorEngine, seed: int | None = 246) -> None:
        self.behavior = behavior
        self.random = random.Random(seed)

    def _preferred_animation(self, action: UserAction) -> str | None:
        for name in self.ANIMATION_PREFERENCES[action]:
            if name in self.behavior.available_animations:
                return name
        return None

    def _result(
        self,
        action: UserAction,
        accepted: bool,
        message: str,
        steps: tuple[PresentationStep, ...] = (),
    ) -> InteractionResult:
        snapshot = self.behavior.snapshot()
        return InteractionResult(action, accepted, message, snapshot.state, snapshot.animation, steps)

    def handle(self, action: UserAction) -> InteractionResult:
        if self.behavior.state == BehaviorState.SLEEP and action not in (UserAction.WAKE, UserAction.REST):
            return self._result(action, False, "Larvitar está dormido.")

        if action == UserAction.GREET:
            animation = self._preferred_animation(action)
            self.behavior.force_state(BehaviorState.REACT, animation=animation, duration_ms=4300)
            return self._result(
                action,
                True,
                "¡Hola! Larvitar te ha visto.",
                (
                    PresentationStep(portrait="Inspired", duration_ms=2500),
                    PresentationStep(animation=animation, duration_ms=1800),
                ),
            )

        if action == UserAction.PET:
            animation = self._preferred_animation(action)
            self.behavior.force_state(BehaviorState.REACT, animation=animation, duration_ms=10000)
            return self._result(
                action,
                True,
                "A Larvitar le gusta la caricia.",
                (PresentationStep(portrait="Joyous", duration_ms=10000),),
            )

        if action == UserAction.PLAY:
            play_animations = [
                name for name in ("Swing", "Rotate", "Hop") if name in self.behavior.available_animations
            ]
            self.random.shuffle(play_animations)
            first_animation = play_animations[0] if play_animations else self._preferred_animation(action)
            self.behavior.force_state(BehaviorState.PLAY, animation=first_animation, duration_ms=17000)
            steps = (PresentationStep(portrait="Happy", duration_ms=2000),) + tuple(
                PresentationStep(animation=name, duration_ms=5000) for name in play_animations
            )
            return self._result(action, True, "¡Larvitar quiere jugar!", steps)

        if action == UserAction.WALK:
            animation = self._preferred_animation(action)
            direction = self.random.randrange(self.behavior.config.direction_count)
            self.behavior.force_state(
                BehaviorState.WALK,
                animation=animation,
                direction=direction,
                duration_ms=3000,
            )
            return self._result(
                action,
                True,
                "Larvitar sale a dar un paseo.",
                (PresentationStep(animation="Walk", duration_ms=3000, direction=direction),),
            )

        if action == UserAction.REST:
            if self.behavior.state == BehaviorState.SLEEP:
                return self._result(action, False, "Larvitar ya está descansando.")
            animation = self._preferred_animation(action)
            self.behavior.force_state(BehaviorState.SLEEP, animation=animation, duration_ms=12500)
            return self._result(
                action,
                True,
                "Larvitar se acomoda para descansar.",
                (
                    PresentationStep(portrait="Sigh", duration_ms=2500),
                    PresentationStep(animation="Sleep", duration_ms=10000),
                ),
            )

        if action == UserAction.WAKE:
            if self.behavior.state != BehaviorState.SLEEP:
                return self._result(action, False, "Larvitar ya estaba despierto.")
            animation = self._preferred_animation(action)
            self.behavior.force_state(BehaviorState.REACT, animation=animation, duration_ms=4200)
            return self._result(
                action,
                True,
                "Larvitar se despierta.",
                (
                    PresentationStep(portrait="Inspired", duration_ms=2000),
                    PresentationStep(animation="Wake", duration_ms=2200),
                ),
            )

        return self._result(action, False, "Larvitar no sabe cómo responder todavía.")
