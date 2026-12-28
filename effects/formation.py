"""Particle formation and floating dust."""
from __future__ import annotations

import numpy as np

from core import physics
from effects.base import Effect, FrameState


class FloatingDust(Effect):
    """Only a portion of the particles is visible, drifting in the dark."""

    def apply(self, state: FrameState, p, t: float, progress: float) -> None:
        state.pos = physics.drift(p.seed, t)
        visible = p.seed[:, 2] < 0.16
        twinkle = 0.55 + 0.45 * np.sin(t * 3 + p.seed[:, 3] * 20)
        state.alpha = (visible * twinkle * physics.smooth(progress * 2.5)).astype(np.float32)
        state.size = (0.45 + p.seed[:, 1]).astype(np.float32)
        neon = np.where(p.seed[:, 0:1] < 0.5, [[1.0, 0.3, 0.75]], [[0.35, 0.75, 1.0]])
        state.color = (state.color * 0.35 + neon * 0.65).astype(np.float32)
        state.z = state.z * 0


class Formation(Effect):
    """Fly from drifting positions into the portrait along spiral paths."""

    def __init__(self, drift_time: float = 3.0) -> None:
        self.drift_time = drift_time

    def apply(self, state: FrameState, p, t: float, progress: float) -> None:
        local = physics.staggered(progress, p.seed[:, 3])
        e = physics.ease_in_out(local).astype(np.float32)[:, None]
        start = physics.drift(p.seed, self.drift_time + t * 0.3)
        pos = start + (p.home - start) * e
        angle = (1 - e[:, 0]) * e[:, 0] * 2.4
        state.pos = physics.swirl(pos, angle.astype(np.float32))
        visible = (p.seed[:, 2] < 0.16).astype(np.float32)
        appear = physics.smooth(progress * 2.2).astype(np.float32)
        state.alpha = np.maximum(visible, appear * (0.35 + 0.65 * e[:, 0])).astype(np.float32)
        state.size = (1 + (1 - e[:, 0]) * 0.25).astype(np.float32)
        state.z = state.z * e[:, 0]
