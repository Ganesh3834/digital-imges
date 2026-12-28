"""Flowing liquid waves that keep the face recognisable."""
from __future__ import annotations

import numpy as np

from effects.base import Effect, FrameState


class LiquidWave(Effect):
    def apply(self, state: FrameState, p, t: float, progress: float) -> None:
        env = float(np.sin(np.pi * min(max(progress, 0.0), 1.0))) ** 0.7
        x, y = p.home[:, 0], p.home[:, 1]
        a = y / 150.0 - t * 3.2
        b = x / 190.0 + t * 2.3
        state.pos[:, 0] += (np.sin(a) * 17 + np.sin(b * 1.7 + a) * 6) * env
        state.pos[:, 1] += (np.sin(b) * 13 + np.cos(a * 1.4 - b) * 5) * env
        crest = np.clip(np.sin(a + b * 0.5), 0, 1) ** 4 * env
        state.color = np.clip(state.color + crest[:, None] * np.array([0.05, 0.16, 0.28]), 0, 1
                              ).astype(np.float32)
        state.z = state.z + np.sin(a * 0.8 + b) * 40 * env
