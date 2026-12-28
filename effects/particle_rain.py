"""Particles fall from the top and build the face from the bottom up."""
from __future__ import annotations

import numpy as np

from config import CANVAS_H
from core import physics
from effects.base import Effect, FrameState


class ParticleRain(Effect):
    def apply(self, state: FrameState, p, t: float, progress: float) -> None:
        delay = np.clip((1 - p.home[:, 1] / CANVAS_H) * 0.65 + p.seed[:, 0] * 0.35, 0, 1)
        local = physics.clamp01((progress * 1.05 - delay * 0.62) / 0.34)
        fall = local ** 2
        start_y = -100 - p.seed[:, 1] * 700
        state.pos[:, 1] = start_y + (p.home[:, 1] - start_y) * fall
        state.pos[:, 0] += np.sin(p.seed[:, 2] * 30 + t * 2) * 12 * (1 - local)
        state.alpha = (state.alpha * (local > 0)).astype(np.float32)
        falling = ((local > 0) & (local < 1))[:, None]
        state.color = np.where(falling, state.color * 0.55 + np.array([0.25, 0.55, 0.95]) * 0.45,
                               state.color).astype(np.float32)
        state.z = state.z * local
