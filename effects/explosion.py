"""Portrait bursts apart and rebuilds itself."""
from __future__ import annotations

import numpy as np

from core import physics
from effects.base import Effect, FrameState


class Explosion(Effect):
    def apply(self, state: FrameState, p, t: float, progress: float) -> None:
        # burst 0..0.35, hang 0.35..0.45, rebuild 0.45..0.95
        if progress < 0.45:
            amount = float(physics.ease_out(progress / 0.42))
        else:
            amount = float(1 - physics.ease_in_out((progress - 0.45) / 0.5))
        direction = p.home - physics.CENTER
        direction /= np.linalg.norm(direction, axis=1, keepdims=True) + 1e-3
        angle = (p.seed[:, 0] - 0.5) * 1.6
        direction = physics.swirl(direction, angle, np.zeros(2, np.float32))
        power = 120 + p.seed[:, 1] ** 2 * 800
        offset = direction * (power * amount)[:, None]
        offset[:, 1] += amount ** 2 * 120 * p.seed[:, 2]
        state.pos = physics.swirl(state.pos + offset, (amount * (p.seed[:, 3] - 0.5) * 0.9))
        state.z = state.z + (p.seed[:, 2] - 0.4) * 900 * amount
        state.size = (state.size * (1 + amount * p.seed[:, 3] * 0.7)).astype(np.float32)
        state.glow += amount * 0.7
        state.flare = max(state.flare, float(np.exp(-((progress - 0.04) / 0.07) ** 2)))
