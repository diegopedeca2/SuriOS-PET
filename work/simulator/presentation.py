"""Small renderer-neutral presentation steps used by PET routines and input."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PresentationStep:
    """One temporary visual step on the PET display."""

    animation: str | None = None
    portrait: str | None = None
    duration_ms: int | None = None
    direction: int | None = None
    message: str = ""
