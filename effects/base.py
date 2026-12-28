"""Shared effect interface."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from core.dot_generator import ParticleSet


@dataclass
class FrameState:
    pos: np.ndarray    # N x 2
    color: np.ndarray  # N x 3
    alpha: np.ndarray  # N
    size: np.ndarray   # N radius multiplier
    z: np.ndarray      # N, canvas units
    yaw: float = 0.0
    pitch: float = 0.0
    zoom: float = 1.0
    pan: tuple = (0.0, 0.0)
    fade: float = 1.0
    glow: float = 1.0
    rays: float = 0.0
    flare: float = 0.0
    scan_y: float | None = None
    sprites: list = field(default_factory=list)  # (positions, radii, colors, alphas, kind)

    @classmethod
    def still(cls, p: ParticleSet) -> "FrameState":
        n = len(p)
        return cls(p.home.copy(), p.color.copy(), np.ones(n, np.float32),
                   np.ones(n, np.float32), p.depth * 110.0)


class Effect:
    """t = seconds inside the effect, progress = 0..1 of its duration."""

    def apply(self, state: FrameState, p: ParticleSet, t: float, progress: float) -> None:
        raise NotImplementedError
