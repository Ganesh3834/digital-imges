"""Magnetic attraction and circular / spiral rotation."""
from __future__ import annotations

import numpy as np

from config import CANVAS_H, CANVAS_W
from core import physics
from effects.base import Effect, FrameState


class Magnetic(Effect):
    """Invisible moving magnets bend the dots; a few of them orbit the portrait."""

    def apply(self, state: FrameState, p, t: float, progress: float) -> None:
        env = float(physics.smooth(progress * 4) * physics.smooth((1 - progress) * 4))
        for k in range(3):
            phase = t * (0.9 + 0.25 * k) + k * 2.1
            magnet = np.array([CANVAS_W / 2 + np.cos(phase) * 390,
                               CANVAS_H / 2 + np.sin(phase * 1.3) * 560], np.float32)
            d = magnet - state.pos
            dist2 = (d * d).sum(1, keepdims=True)
            pull = np.exp(-dist2 / (2 * 190.0 ** 2))
            tangent = np.stack([-d[:, 1], d[:, 0]], 1)
            state.pos += (d * 0.45 + tangent * 0.35) * pull * env
        orbit = p.seed[:, 1] < 0.07
        ang = t * (0.8 + p.seed[orbit, 2]) + p.seed[orbit, 3] * 6.283
        ring = np.stack([CANVAS_W / 2 + np.cos(ang) * (440 + 90 * p.seed[orbit, 0]),
                         CANVAS_H / 2 + np.sin(ang) * (690 + 130 * p.seed[orbit, 0])], 1)
        state.pos[orbit] += (ring - state.pos[orbit]) * env
        state.size[orbit] *= 1 + 0.4 * env


class Rotation(Effect):
    """Spiral twist around the centre, stronger toward the outside."""

    def apply(self, state: FrameState, p, t: float, progress: float) -> None:
        env = float(np.sin(np.pi * min(max(progress, 0.0), 1.0))) ** 2
        r = np.linalg.norm(p.home - physics.CENTER, axis=1) / 900.0
        angle = env * (np.clip(r - 0.12, 0, None) ** 1.3 * 3.4
                       + np.sin(r * 9 - t * 2.5) * 0.12)
        state.pos = physics.swirl(state.pos, angle.astype(np.float32))
