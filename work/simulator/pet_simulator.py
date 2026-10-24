#!/usr/bin/env python3
"""Desktop simulator for the PET animation bank.

The simulator uses the same manifest and display-sized frames that will be
consumed by the ESP32 firmware. It can open an interactive preview or render
headless GIF/contact-sheet previews for automated checks.
"""

from __future__ import annotations

import argparse
import json
import time
import tkinter as tk
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFont, ImageTk

from behavior_engine import BehaviorState, LarvitarBehaviorEngine
from interaction_system import LarvitarInteractionController, UserAction
from presentation import PresentationStep
from routine_system import LarvitarRoutineScheduler, MealResponse
from spontaneous_interactions import PromptResponse, SpontaneousInteractionScheduler


PET_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = PET_ROOT / "assets" / "mascota" / "animaciones" / "exportadas" / "Larvitar" / "manifest.json"
DEFAULT_PORTRAIT_MANIFEST = PET_ROOT / "assets" / "mascota" / "retratos" / "exportadas" / "Larvitar" / "manifest.json"
DEFAULT_PREVIEW_DIR = PET_ROOT / "work" / "simulator" / "previews"


@dataclass(frozen=True)
class Frame:
    animation: str
    direction: int
    number: int
    duration_ticks: int
    x: int
    y: int
    width: int
    height: int
    image_path: Path


class PetState(str, Enum):
    IDLE = "Idle"
    WALK = "Walk"
    SLEEP = "Sleep"
    HURT = "Hurt"
    ATTACK = "Attack"
    CHARGE = "Charge"
    EMIT = "Emit"
    HOP = "Hop"
    ROTATE = "Rotate"
    SHOOT = "Shoot"
    SWING = "Swing"
    DOUBLE = "Double"


class AnimationBank:
    def __init__(self, manifest_path: Path) -> None:
        self.manifest_path = manifest_path
        self.root = manifest_path.parent
        self.data = json.loads(manifest_path.read_text(encoding="utf-8"))
        target = self.data["target_display"]
        self.width = int(target["width"])
        self.height = int(target["height"])
        self.animations = self.data["animations"]

    def names(self) -> list[str]:
        return list(self.animations.keys())

    def resolve_name(self, name: str) -> str:
        if name in self.animations:
            return name
        if name in self.data.get("aliases", {}):
            return self.data["aliases"][name]
        raise KeyError(f"Unknown animation: {name}")

    def frames(self, name: str, direction: int = 0) -> list[Frame]:
        resolved = self.resolve_name(name)
        animation = self.animations[resolved]
        frames: list[Frame] = []
        for item in animation["frames"]:
            if int(item["direction"]) != direction:
                continue
            display = item["display"]
            frames.append(
                Frame(
                    animation=resolved,
                    direction=direction,
                    number=int(item["frame"]),
                    duration_ticks=int(item["duration"]),
                    x=int(display["x"]),
                    y=int(display["y"]),
                    width=int(display["width"]),
                    height=int(display["height"]),
                    image_path=self.root / item["display_png"],
                )
            )
        return frames

    def render(
        self,
        frame: Frame,
        scale: int = 1,
        background: str = "#000000",
        position: tuple[float, float] | None = None,
        sprite_scale: float = 1.0,
        fit_sprite: bool = True,
    ) -> Image.Image:
        canvas = Image.new("RGBA", (self.width, self.height), background)
        sprite = Image.open(frame.image_path).convert("RGBA")
        try:
            requested_scale = max(0.1, float(sprite_scale))
            if fit_sprite:
                requested_scale = min(
                    requested_scale,
                    self.width / sprite.width,
                    self.height / sprite.height,
                )
            sprite_width = max(1, round(sprite.width * requested_scale))
            sprite_height = max(1, round(sprite.height * requested_scale))
            if (sprite_width, sprite_height) != sprite.size:
                resized = sprite.resize((sprite_width, sprite_height), Image.Resampling.NEAREST)
                sprite.close()
                sprite = resized
            if position is None:
                center_x = frame.x + frame.width / 2
                center_y = frame.y + frame.height / 2
            else:
                center_x, center_y = position
            x = int(round(center_x - sprite.width / 2))
            y = int(round(center_y - sprite.height / 2))
            canvas.alpha_composite(sprite, (x, y))
        finally:
            sprite.close()
        if scale != 1:
            canvas = canvas.resize((self.width * scale, self.height * scale), Image.Resampling.NEAREST)
        return canvas


class PortraitBank:
    """Loads named Larvitar portraits from the exported portrait manifest."""

    def __init__(self, manifest_path: Path) -> None:
        self.manifest_path = manifest_path
        self.root = manifest_path.parent
        self.data = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.paths: dict[str, Path] = {}
        for item in self.data.get("portraits", []):
            name = str(item["name"])
            path = self.root / str(item["png"])
            self.paths[name] = path
            prefix = f"{self.data.get('character', 'Larvitar')}_Portrait_"
            if name.startswith(prefix):
                self.paths[name.removeprefix(prefix)] = path

    def render(
        self,
        name: str,
        scale: int = 1,
        portrait_scale: int = 2,
        background: str = "#000000",
    ) -> Image.Image:
        path = self.paths.get(name)
        if path is None:
            raise KeyError(f"Retrato desconocido: {name}")
        canvas = Image.new("RGBA", (160, 80), background)
        portrait = Image.open(path).convert("RGBA")
        try:
            width = portrait.width * max(1, int(portrait_scale))
            height = portrait.height * max(1, int(portrait_scale))
            resized = portrait.resize((width, height), Image.Resampling.NEAREST)
            portrait.close()
            portrait = resized
            canvas.alpha_composite(portrait, ((160 - width) // 2, (80 - height) // 2))
        finally:
            portrait.close()
        if scale != 1:
            canvas = canvas.resize((160 * scale, 80 * scale), Image.Resampling.NEAREST)
        return canvas


class PresentationSequence:
    """Finite sequence player for manual interaction presentations."""

    def __init__(self, steps: tuple[PresentationStep, ...]) -> None:
        self.steps = steps
        self.index = 0
        self.remaining_ms = float(steps[0].duration_ms or 0) if steps else 0.0

    @property
    def current(self) -> PresentationStep | None:
        if not 0 <= self.index < len(self.steps):
            return None
        return self.steps[self.index]

    def update(self, elapsed_ms: float) -> bool:
        remaining = max(0.0, float(elapsed_ms))
        while self.current is not None and remaining >= self.remaining_ms:
            remaining -= self.remaining_ms
            self.index += 1
            if self.current is None:
                return True
            self.remaining_ms = float(self.current.duration_ms or 0)
        if self.current is not None:
            self.remaining_ms -= remaining
        return self.current is None


class AnimationPlayer:
    def __init__(self, bank: AnimationBank, tick_ms: int = 16) -> None:
        self.bank = bank
        self.tick_ms = tick_ms
        self.animation = "Idle"
        self.direction = 0
        self.loop = True
        self.frames = self.bank.frames(self.animation, self.direction)
        self.index = 0
        self.elapsed_ms = 0.0
        self.finished = False

    def set_animation(self, name: str, direction: int = 0, loop: bool = True) -> None:
        resolved = self.bank.resolve_name(name)
        available_directions = int(self.bank.animations[resolved]["directions"])
        if not 0 <= direction < available_directions:
            raise ValueError(f"Direction {direction} fuera de rango para {resolved} (0..{available_directions - 1})")
        self.animation = resolved
        self.direction = direction
        self.loop = loop
        self.frames = self.bank.frames(resolved, direction)
        if not self.frames:
            raise ValueError(f"La animación {resolved} no tiene frames para la dirección {direction}")
        self.index = 0
        self.elapsed_ms = 0.0
        self.finished = False

    @property
    def current(self) -> Frame:
        return self.frames[self.index]

    def update(self, elapsed_ms: float) -> bool:
        if self.finished:
            return True
        self.elapsed_ms += elapsed_ms
        while self.elapsed_ms >= self.current.duration_ticks * self.tick_ms:
            self.elapsed_ms -= self.current.duration_ticks * self.tick_ms
            if self.index + 1 < len(self.frames):
                self.index += 1
            elif self.loop:
                self.index = 0
            else:
                self.finished = True
                break
        return self.finished


class PetStateMachine:
    """Hardware-independent PET state machine used by the desktop preview."""

    ONE_SHOT = {PetState.HURT.value, PetState.ATTACK.value, PetState.CHARGE.value, PetState.EMIT.value,
                PetState.HOP.value, PetState.ROTATE.value, PetState.SHOOT.value, PetState.SWING.value,
                PetState.DOUBLE.value}

    def __init__(self, player: AnimationPlayer) -> None:
        self.player = player
        self.state = PetState.IDLE.value
        self.direction = 0
        self.player.set_animation(self.state, self.direction, loop=True)

    def trigger(self, state: str, direction: int | None = None) -> None:
        state = self.player.bank.resolve_name(state)
        self.state = state
        if direction is not None:
            self.direction = direction
        self.player.set_animation(state, self.direction, loop=state not in self.ONE_SHOT)

    def update(self, elapsed_ms: float) -> None:
        finished = self.player.update(elapsed_ms)
        if finished and self.state in self.ONE_SHOT:
            self.trigger(PetState.IDLE.value)


def make_contact_sheet(bank: AnimationBank, names: Iterable[str], output: Path, scale: int = 2) -> None:
    names = [bank.resolve_name(name) for name in names]
    names = list(dict.fromkeys(names))
    cell_width = bank.width * scale
    cell_height = bank.height * scale + 24
    columns = min(3, max(1, len(names)))
    rows = (len(names) + columns - 1) // columns
    sheet = Image.new("RGBA", (columns * cell_width, rows * cell_height), "#18202a")
    draw = ImageDraw.Draw(sheet)
    for index, name in enumerate(names):
        frame = bank.frames(name, 0)[0]
        image = bank.render(frame, scale=scale, background="#000000")
        x = (index % columns) * cell_width
        y = (index // columns) * cell_height
        sheet.alpha_composite(image, (x, y))
        draw.text((x + 4, y + bank.height * scale + 4), name, fill="#ffffff")
        image.close()
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, format="PNG", optimize=True)
    sheet.close()


def make_gif(bank: AnimationBank, name: str, direction: int, seconds: float, output: Path, scale: int = 4) -> None:
    frames = bank.frames(name, direction)
    if not frames:
        raise ValueError(f"No hay frames para {name} dirección {direction}")
    rendered: list[Image.Image] = []
    durations: list[int] = []
    elapsed = 0.0
    index = 0
    while elapsed < seconds * 1000:
        frame = frames[index]
        rendered.append(bank.render(frame, scale=scale, background="#000000").convert("P", palette=Image.Palette.ADAPTIVE))
        duration = max(20, frame.duration_ticks * 16)
        durations.append(duration)
        elapsed += duration
        index = (index + 1) % len(frames)
    output.parent.mkdir(parents=True, exist_ok=True)
    rendered[0].save(output, save_all=True, append_images=rendered[1:], duration=durations, loop=0, optimize=False)
    for image in rendered:
        image.close()


class InteractiveWindow:
    def __init__(
        self,
        bank: AnimationBank,
        scale: int = 5,
        autonomous: bool = False,
        seed: int = 246,
        time_scale: float = 1.0,
        debug: bool = False,
        sprite_scale: float = 3.0,
    ) -> None:
        self.bank = bank
        self.scale = scale
        self.autonomous = autonomous
        self.time_scale = max(0.1, time_scale)
        self.debug = debug
        self.sprite_scale = max(0.1, sprite_scale)
        self.behavior = LarvitarBehaviorEngine(bank.names(), seed=seed) if autonomous else None
        self.interactions = LarvitarInteractionController(self.behavior) if self.behavior is not None else None
        self.spontaneous = (
            SpontaneousInteractionScheduler(self.behavior, seed=seed + 1)
            if self.behavior is not None
            else None
        )
        self.simulated_time_ms = 0.0
        self.message_until_ms = 0.0
        self.root = tk.Tk()
        self.root.title(f"PET simulator - {bank.data.get('character', 'PET')}")
        self.label = tk.Label(self.root, bg="#000000")
        self.label.pack(padx=12, pady=12)
        help_text = (
            "G saludar | C acariciar | J jugar | R descansar | E despertar | "
            "Y/N/M responder | I/W/L/P/S estados | 0-7 dirección | +/- velocidad | D debug | Q salir"
            if autonomous
            else "I idle | W walk | S sleep | H hurt | A attack | 0-7 dirección | Q salir"
        )
        self.help = tk.Label(self.root, text=help_text)
        self.help.pack(pady=(0, 8))
        self.message = tk.Label(self.root, text="", fg="#208020")
        self.message.pack(pady=(0, 8))
        self.player = AnimationPlayer(bank)
        self.machine = PetStateMachine(self.player) if not autonomous else None
        if self.behavior is not None:
            self._sync_behavior(force=True)
        self.last_time = time.perf_counter()
        self.root.bind("<Key>", self.on_key)
        self.root.after(0, self.tick)

    def on_key(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        if key == "q" or key == "escape":
            self.root.destroy()
            return
        if self.behavior is not None:
            if self.spontaneous is not None and self.spontaneous.active_prompt is not None:
                responses = {"y": PromptResponse.YES, "n": PromptResponse.NO, "m": PromptResponse.LATER}
                if key in responses:
                    event = self.spontaneous.respond(responses[key])
                    self._show_spontaneous_event(event)
                    self._sync_behavior(force=True)
                    return
            actions = {
                "g": UserAction.GREET,
                "c": UserAction.PET,
                "j": UserAction.PLAY,
                "r": UserAction.REST,
                "e": UserAction.WAKE,
            }
            if key in actions:
                if self.spontaneous is not None and self.spontaneous.active_prompt is not None:
                    self._show_spontaneous_event(self.spontaneous.dismiss("Larvitar ha notado tu atención."))
                result = self.interactions.handle(actions[key])
                self.message.configure(text=result.message)
                self.message_until_ms = self.simulated_time_ms + 3200
                self._sync_behavior(force=True)
                return
            states = {
                "i": BehaviorState.IDLE,
                "w": BehaviorState.WALK,
                "l": BehaviorState.LOOK,
                "p": BehaviorState.PLAY,
                "s": BehaviorState.SLEEP,
                "x": BehaviorState.REACT,
                "n": BehaviorState.INTERACT,
            }
            if key in states:
                self.behavior.force_state(states[key])
                self._sync_behavior(force=True)
            elif key.isdigit() and 0 <= int(key) <= 7:
                self.behavior.set_direction(int(key))
                self._sync_behavior(force=True)
            elif key in ("plus", "equal"):
                self.time_scale = min(32.0, self.time_scale * 2.0)
            elif key in ("minus", "underscore"):
                self.time_scale = max(0.1, self.time_scale / 2.0)
            elif key == "d":
                self.debug = not self.debug
            return
        states = {"i": "Idle", "w": "Walk", "s": "Sleep", "h": "Hurt", "a": "Attack"}
        if key in states:
            self.machine.trigger(states[key])
        elif key.isdigit() and 0 <= int(key) <= 7:
            self.machine.trigger(self.machine.state, direction=int(key))

    def tick(self) -> None:
        now = time.perf_counter()
        elapsed = min(100.0, (now - self.last_time) * 1000.0)
        self.last_time = now
        position = None
        if self.behavior is not None:
            simulated_elapsed = elapsed * self.time_scale
            self.simulated_time_ms += simulated_elapsed
            self.behavior.tick(simulated_elapsed)
            if self.spontaneous is not None:
                event = self.spontaneous.update(simulated_elapsed)
                if event is not None:
                    self._show_spontaneous_event(event)
            self._sync_behavior()
            snapshot = self.behavior.snapshot()
            position = (snapshot.position_x, snapshot.position_y)
            if self.simulated_time_ms >= self.message_until_ms:
                if self.spontaneous is None or self.spontaneous.active_prompt is None:
                    self.message.configure(text="")
        else:
            self.machine.update(elapsed)
        image = self.bank.render(
            self.player.current,
            scale=self.scale,
            background="#000000",
            position=position,
            sprite_scale=self.sprite_scale,
            fit_sprite=True,
        )
        photo = ImageTk.PhotoImage(image)
        self.label.configure(image=photo)
        self.label.image = photo
        if self.behavior is not None and self.debug:
            self.help.configure(
                text=self.behavior.debug_status()
                + f" | {self.spontaneous.debug_status()}"
                + f" time_scale={self.time_scale:g}x sprite_scale={self.sprite_scale:g}x"
            )
        image.close()
        self.root.after(16, self.tick)

    def _show_spontaneous_event(self, event) -> None:
        if event.event_type == "PROMPT_STARTED" and event.prompt is not None:
            self.message.configure(text=f"{event.message}  [Y sí / M más tarde / N no]")
            self.message_until_ms = float("inf")
        else:
            self.message.configure(text=event.message)
            self.message_until_ms = self.simulated_time_ms + 3200

    def _sync_behavior(self, force: bool = False) -> None:
        if self.behavior is None:
            return
        snapshot = self.behavior.snapshot()
        safe_direction = min(snapshot.direction, int(self.bank.animations[snapshot.animation]["directions"]) - 1)
        loop = snapshot.state not in (BehaviorState.REACT, BehaviorState.INTERACT)
        if force or self.player.animation != snapshot.animation or self.player.direction != safe_direction:
            self.player.set_animation(snapshot.animation, safe_direction, loop=loop)

    def run(self) -> None:
        self.root.mainloop()


class RoutineInteractiveWindow:
    """Interactive Larvitar preview with real-clock routines and portraits."""

    def __init__(
        self,
        bank: AnimationBank,
        scale: int = 5,
        autonomous: bool = False,
        seed: int = 246,
        time_scale: float = 1.0,
        debug: bool = False,
        sprite_scale: float = 3.0,
    ) -> None:
        self.bank = bank
        self.scale = scale
        self.autonomous = autonomous
        self.time_scale = max(0.1, time_scale)
        self.debug = debug
        self.sprite_scale = max(0.1, sprite_scale)
        self.behavior = LarvitarBehaviorEngine(bank.names(), seed=seed) if autonomous else None
        self.interactions = (
            LarvitarInteractionController(self.behavior, seed=seed + 2)
            if self.behavior is not None
            else None
        )
        self.routines = (
            LarvitarRoutineScheduler(bank.names(), seed=seed + 1)
            if self.behavior is not None
            else None
        )
        self.portraits = PortraitBank(DEFAULT_PORTRAIT_MANIFEST) if self.behavior is not None else None
        self.manual_sequence: PresentationSequence | None = None
        self._routine_step: PresentationStep | None = None
        self.simulated_time_ms = 0.0
        self.message_until_ms = 0.0
        self.root = tk.Tk()
        self.root.title(f"PET simulator - {bank.data.get('character', 'PET')}")
        self.label = tk.Label(self.root, bg="#000000")
        self.label.pack(padx=12, pady=12)
        help_text = (
            "G saludar | C acariciar | J jugar | V paseo | R descansar | E despertar | "
            "Y/N/M comida | I/W/L/P/S estados | 0-7 dirección | +/- velocidad | D debug | Q salir"
            if autonomous
            else "I idle | W walk | S sleep | H hurt | A attack | 0-7 dirección | Q salir"
        )
        self.help = tk.Label(self.root, text=help_text)
        self.help.pack(pady=(0, 8))
        self.message = tk.Label(self.root, text="", fg="#7EF6D7")
        self.message.pack(pady=(0, 8))
        self.player = AnimationPlayer(bank)
        self.machine = PetStateMachine(self.player) if not autonomous else None
        if self.routines is not None:
            self._apply_routine_step(force=True)
        self.last_time = time.perf_counter()
        self.root.bind("<Key>", self.on_key)
        self.root.after(0, self.tick)

    def on_key(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        if key in ("q", "escape"):
            self.root.destroy()
            return
        if self.behavior is None:
            states = {"i": "Idle", "w": "Walk", "s": "Sleep", "h": "Hurt", "a": "Attack"}
            if key in states:
                self.machine.trigger(states[key])
            elif key.isdigit() and 0 <= int(key) <= 7:
                self.machine.trigger(self.machine.state, direction=int(key))
            return

        if self.routines is not None and self.routines.has_active_prompt:
            responses = {"y": MealResponse.YES, "n": MealResponse.NO, "m": MealResponse.LATER}
            if key in responses:
                event_result = self.routines.resolve_meal(responses[key], datetime.now())
                self._show_routine_event(event_result)
                self._routine_step = None
                self._apply_routine_step(force=True)
                return

        actions = {
            "g": UserAction.GREET,
            "c": UserAction.PET,
            "j": UserAction.PLAY,
            "v": UserAction.WALK,
            "r": UserAction.REST,
            "e": UserAction.WAKE,
        }
        if key in actions:
            result = self.interactions.handle(actions[key])
            self.message.configure(text=result.message)
            self.message_until_ms = self.simulated_time_ms + 3200
            if not result.accepted:
                return
            if self.routines is not None:
                self.routines.interrupt()
                self._routine_step = None
            self.manual_sequence = PresentationSequence(result.steps) if result.steps else None
            if self.manual_sequence is not None:
                self._apply_manual_step(force=True)
            else:
                self._sync_behavior(force=True)
            return

        states = {
            "i": BehaviorState.IDLE,
            "w": BehaviorState.WALK,
            "l": BehaviorState.LOOK,
            "p": BehaviorState.PLAY,
            "s": BehaviorState.SLEEP,
            "x": BehaviorState.REACT,
            "n": BehaviorState.INTERACT,
        }
        if key in states:
            if self.routines is not None:
                self.routines.interrupt()
                self._routine_step = None
            self.manual_sequence = None
            self.behavior.force_state(states[key])
            self._sync_behavior(force=True)
        elif key.isdigit() and 0 <= int(key) <= 7:
            self.behavior.set_direction(int(key))
            self._sync_behavior(force=True)
        elif key in ("plus", "equal"):
            self.time_scale = min(32.0, self.time_scale * 2.0)
        elif key in ("minus", "underscore"):
            self.time_scale = max(0.1, self.time_scale / 2.0)
        elif key == "d":
            self.debug = not self.debug

    def tick(self) -> None:
        now = time.perf_counter()
        elapsed = min(100.0, (now - self.last_time) * 1000.0)
        self.last_time = now
        if self.behavior is not None:
            simulated_elapsed = elapsed * self.time_scale
            self.simulated_time_ms += simulated_elapsed
            if self.manual_sequence is not None:
                finished = self.manual_sequence.update(simulated_elapsed)
                if finished:
                    self.manual_sequence = None
                    self._routine_step = None
                    self._apply_routine_step(force=True)
                else:
                    self._apply_manual_step()
            else:
                event_result = self.routines.update(simulated_elapsed, datetime.now())
                if event_result is not None:
                    self._show_routine_event(event_result)
                self._apply_routine_step()
            self.player.update(simulated_elapsed)
            if self.simulated_time_ms >= self.message_until_ms:
                if not self.routines.has_active_prompt:
                    self.message.configure(text="")
        else:
            self.machine.update(elapsed)

        current_step = self.manual_sequence.current if self.manual_sequence is not None else (
            self.routines.current_step if self.routines is not None else None
        )
        if current_step is not None and current_step.portrait and self.portraits is not None:
            image = self.portraits.render(current_step.portrait, scale=self.scale, portrait_scale=2)
        else:
            image = self.bank.render(
                self.player.current,
                scale=self.scale,
                background="#000000",
                position=None,
                sprite_scale=self.sprite_scale,
                fit_sprite=True,
            )
        photo = ImageTk.PhotoImage(image)
        self.label.configure(image=photo)
        self.label.image = photo
        if self.behavior is not None and self.debug:
            self.help.configure(
                text=self.behavior.debug_status()
                + f" | {self.routines.debug_status()}"
                + f" time_scale={self.time_scale:g}x sprite_scale={self.sprite_scale:g}x"
            )
        image.close()
        self.root.after(16, self.tick)

    def _apply_manual_step(self, force: bool = False) -> None:
        if self.manual_sequence is None or self.manual_sequence.current is None:
            return
        step = self.manual_sequence.current
        if force or step is not getattr(self, "_manual_step", None):
            self._manual_step = step
            self._apply_step(step, routine=False)

    def _apply_routine_step(self, force: bool = False) -> None:
        if self.routines is None:
            return
        step = self.routines.current_step
        if force or step is not self._routine_step:
            self._routine_step = step
            if step is not None:
                self._apply_step(step, routine=True)

    def _apply_step(self, step: PresentationStep, routine: bool) -> None:
        if step.message:
            self.message.configure(text=step.message)
            self.message_until_ms = self.simulated_time_ms + (step.duration_ms or 3200)
        if step.animation is None:
            return
        animation = self.bank.resolve_name(step.animation)
        direction_count = int(self.bank.animations[animation]["directions"])
        direction = step.direction if step.direction is not None else self.behavior.snapshot().direction
        direction = max(0, min(int(direction), direction_count - 1))
        self.player.set_animation(animation, direction, loop=True)
        if routine:
            state = BehaviorState.SLEEP if animation in {"Sleep", "EventSleep"} else BehaviorState.IDLE
            self.behavior.force_state(state, direction=direction, animation=animation, duration_ms=step.duration_ms)

    def _show_routine_event(self, event_result) -> None:
        if event_result.event_type == "MEAL_PROMPT":
            self.message.configure(text="¿VAMOS A COMER?  [Y sí / N no / M más tarde]")
            self.message_until_ms = float("inf")
        else:
            self.message.configure(text=event_result.message)
            self.message_until_ms = self.simulated_time_ms + 3200

    def _sync_behavior(self, force: bool = False) -> None:
        snapshot = self.behavior.snapshot()
        if snapshot.animation not in self.bank.animations:
            return
        safe_direction = min(snapshot.direction, int(self.bank.animations[snapshot.animation]["directions"]) - 1)
        loop = snapshot.state not in (BehaviorState.REACT, BehaviorState.INTERACT)
        if force or self.player.animation != snapshot.animation or self.player.direction != safe_direction:
            self.player.set_animation(snapshot.animation, safe_direction, loop=loop)

    def run(self) -> None:
        self.root.mainloop()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--headless", action="store_true", help="No abre ventana; genera la salida solicitada")
    parser.add_argument("--animation", default="Idle")
    parser.add_argument("--direction", type=int, default=0)
    parser.add_argument("--seconds", type=float, default=3.0)
    parser.add_argument("--scale", type=int, default=4)
    parser.add_argument("--gif", type=Path)
    parser.add_argument("--contact-sheet", type=Path)
    parser.add_argument("--states", default="Idle,Walk,Sleep,Hurt,Attack")
    parser.add_argument("--autonomous", action="store_true", help="Activa el motor autónomo de Larvitar")
    parser.add_argument("--seed", type=int, default=246, help="Semilla reproducible del comportamiento")
    parser.add_argument("--time-scale", type=float, default=1.0, help="Multiplicador del tiempo en la ventana")
    parser.add_argument("--debug", action="store_true", help="Muestra estado interno y transiciones")
    parser.add_argument("--sprite-scale", type=float, default=3.0, help="Zoom nominal del sprite dentro de 160x80")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    bank = AnimationBank(args.manifest)
    if args.headless:
        if args.gif:
            make_gif(bank, args.animation, args.direction, args.seconds, args.gif, args.scale)
            print(f"GIF: {args.gif}")
        if args.contact_sheet:
            make_contact_sheet(bank, args.states.split(","), args.contact_sheet, max(1, args.scale // 2))
            print(f"CONTACT_SHEET: {args.contact_sheet}")
        if not args.gif and not args.contact_sheet:
            raise SystemExit("--headless necesita --gif o --contact-sheet")
        return
    RoutineInteractiveWindow(
        bank,
        scale=args.scale,
        autonomous=args.autonomous,
        seed=args.seed,
        time_scale=args.time_scale,
        debug=args.debug,
        sprite_scale=args.sprite_scale,
    ).run()


if __name__ == "__main__":
    main()
