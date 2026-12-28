"""Small glowing hearts floating around the portrait."""
from __future__ import annotations

import numpy as np

from config import CANVAS_H, CANVAS_W
from effects.base import Effect, FrameState


class HeartParticles(Effect):
    COUNT = 70

    def __init__(self) -> None:
        rng = np.random.default_rng(21)
        self.seed = rng.random((self.COUNT, 4)).astype(np.float32)

    def apply(self, state: FrameState, p, t: float, progress: float) -> None:
        s = self.seed
        side = np.where(s[:, 0] < 0.5, -1.0, 1.0)
        x = CANVAS_W / 2 + side * (300 + s[:, 1] * 230) + np.sin(t * 1.4 + s[:, 2] * 9) * 45
        y = CANVAS_H - np.mod(s[:, 3] * CANVAS_H + t * (70 + 120 * s[:, 2]), CANVAS_H)
        pos = np.stack([x, y], 1).astype(np.float32)
        radius = (9 + 20 * s[:, 2] ** 2).astype(np.float32)
        colors = np.where(s[:, 1:2] < 0.6, [[1.0, 0.18, 0.45]], [[1.0, 0.55, 0.85]])
        pulse = 0.6 + 0.4 * np.sin(t * 4 + s[:, 0] * 30)
        fade = min(1.0, progress * 5, (1 - progress) * 5 + 0.2)
        alpha = (pulse * fade * 0.85).astype(np.float32)
        state.sprites.append((pos, radius, colors.astype(np.float32), alpha, "heart"))
