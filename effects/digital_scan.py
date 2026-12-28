"""Neon scan line that lights up the dots it passes."""
from __future__ import annotations

import numpy as np

from config import CANVAS_H
from effects.base import Effect, FrameState


class DigitalScan(Effect):
    def __init__(self, sweeps: float = 1.0) -> None:
        self.sweeps = sweeps

    def apply(self, state: FrameState, p, t: float, progress: float) -> None:
        phase = (progress * self.sweeps) % 1.0
        line = -80 + phase * (CANVAS_H + 160)
        dist = state.pos[:, 1] - line
        hit = np.exp(-(dist / 55.0) ** 2)
        wake = np.where(dist < 0, np.exp(dist / 260.0), 0.0) * 0.35
        boost = np.clip(hit + wake, 0, 1)[:, None]
        cyan = np.array([0.15, 0.95, 1.0], np.float32)
        state.color = np.clip(state.color * (1 - boost * 0.25) + cyan * boost * 0.3, 0, 1
                              ).astype(np.float32)
        state.size = (state.size * (1 + hit * 0.18)).astype(np.float32)
        state.scan_y = float(line)
